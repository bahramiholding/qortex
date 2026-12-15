/* آزمون بار کورتکس پلاس با k6 — v8.3.8 (گزارش ممیزی، بخش ظرفیت)
 *
 * ⚠ فقط روی محیط آزمایشی (staging). روی سرور واقعی اجرا نکنید: دادهٔ آزمون می‌سازد و سرویس را زیر بار می‌برد.
 *
 *   k6 run -e BASE_URL=https://staging.example.ir -e USERS='[{"email":"t1@x.ir","password":"…"}]' \
 *          -e PROFILE=load tools/loadtest/k6-qortex.js
 *
 * PROFILE: smoke (۱ کاربر، ۱ دقیقه) · load (تا ۱۰۰ کاربر هم‌زمان) · stress (تا ۴۰۰) · spike (پرش ناگهانی به ۳۰۰)
 * سقف سراسری درخواست برای هر کاربر ۳۰۰ خواندن و ۶۰ نوشتن در دقیقه است (GlobalThrottle)؛ برای بار واقعی
 * چند کاربر آزمایشی بسازید یا THROTTLE_* را در staging بالا ببرید، وگرنه ۴۲۹ می‌گیرید و نتیجه گمراه‌کننده است.
 */
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Trend } from 'k6/metrics';

const BASE = (__ENV.BASE_URL || '').replace(/\/$/, '');
if (!BASE) throw new Error('BASE_URL لازم است');
if (!/staging|test|localhost|127\.0\.0\.1/.test(BASE) && __ENV.I_KNOW_THIS_IS_NOT_PROD !== '1') {
  throw new Error('BASE_URL شبیه محیط آزمایشی نیست؛ اگر مطمئنید I_KNOW_THIS_IS_NOT_PROD=1 بگذارید');
}
const USERS = JSON.parse(__ENV.USERS || '[]');
if (!USERS.length) throw new Error('USERS (فهرست JSON کاربران آزمایشی) لازم است');

const PROFILES = {
  smoke:  { browse: { executor: 'constant-vus', vus: 1, duration: '1m' } },
  load:   { browse: { executor: 'ramping-vus', stages: [{ duration: '2m', target: 50 }, { duration: '5m', target: 100 }, { duration: '2m', target: 0 }] },
            export: { executor: 'constant-arrival-rate', rate: 6, timeUnit: '1m', duration: '9m', preAllocatedVUs: 4, exec: 'exportPdf' } },
  stress: { browse: { executor: 'ramping-vus', stages: [{ duration: '3m', target: 200 }, { duration: '5m', target: 400 }, { duration: '2m', target: 0 }] } },
  spike:  { browse: { executor: 'ramping-vus', stages: [{ duration: '1m', target: 20 }, { duration: '20s', target: 300 }, { duration: '2m', target: 300 }, { duration: '1m', target: 0 }] } },
};
export const options = {
  scenarios: PROFILES[__ENV.PROFILE || 'smoke'],
  thresholds: {
    http_req_failed: ['rate<0.01'],                    // کمتر از ۱٪ خطا
    'http_req_duration{kind:read}': ['p(95)<800'],     // خواندن‌ها: ۹۵٪ زیر ۸۰۰ میلی‌ثانیه
    'http_req_duration{kind:health}': ['p(99)<500'],   // health حتی زیر بارِ خروجی PDF باید سریع بماند (QX-PERF-01)
    throttled: ['rate<0.02'],
  },
};
const throttled = new Rate('throttled');
const loginTime = new Trend('login_ms');

function login(u) {
  const r = http.post(`${BASE}/api/v1/auth/login`, JSON.stringify({ email: u.email, password: u.password }),
    { headers: { 'Content-Type': 'application/json' }, tags: { kind: 'login' } });
  loginTime.add(r.timings.duration);
  check(r, { 'login 200': (x) => x.status === 200 });
  return r.json('access_token');
}

let token = null;
function auth() {
  if (!token) token = login(USERS[(__VU - 1) % USERS.length]);
  return { headers: { Authorization: `Bearer ${token}` } };
}

function get(path, kind) {
  const r = http.get(`${BASE}${path}`, Object.assign(auth(), { tags: { kind } }));
  throttled.add(r.status === 429);
  if (r.status === 401) token = null;
  return r;
}

export default function () {
  check(http.get(`${BASE}/api/v1/health`, { tags: { kind: 'health' } }), { 'health 200': (r) => r.status === 200 });
  check(get('/api/v1/auth/me', 'read'), { 'me 200': (r) => r.status === 200 });
  check(get('/api/v1/proposals/?page=1&page_size=20', 'read'), { 'proposals 200': (r) => r.status === 200 });
  get('/api/v1/budget/budgets', 'read');          // ۴۰۲/۴۰۳ اگر ماژول بودجه برای این کاربر نیست
  http.get(`${BASE}/api/v1/public/plans`, { tags: { kind: 'read' } });
  sleep(1 + Math.random() * 3);                   // رفتار کاربر واقعی: چند ثانیه بین کارها
}

export function exportPdf() {
  const r = http.post(`${BASE}/api/v1/reporting/export`,
    JSON.stringify({ subject: 'proposals', fmt: 'pdf', title: 'k6', columns: [] }),
    Object.assign(auth(), { headers: Object.assign(auth().headers, { 'Content-Type': 'application/json' }), tags: { kind: 'export' }, timeout: '120s' }));
  throttled.add(r.status === 429);
  check(r, { 'export ok': (x) => x.status === 200 || x.status === 403 || x.status === 422 });
}
