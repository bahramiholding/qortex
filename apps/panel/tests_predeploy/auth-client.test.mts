/* آزمون واحد کلاینت نشست (src/lib/api/client.ts)، CSP و ادغام پذیرش قوانین — بدون Next و npm install:
     node /opt/npm-tools/node_modules/tsx/dist/cli.mjs tests_predeploy/auth-client.test.mts
   (یا هر tsx). محیط مرورگر (window، localStorage، fetch، قفل وب) شبیه‌سازی می‌شود. */
import assert from 'node:assert/strict';

const results: { name: string; ok: boolean; err?: string }[] = [];
async function test(name: string, fn: () => Promise<void> | void) {
  try { await fn(); results.push({ name, ok: true }); } catch (e) { results.push({ name, ok: false, err: (e as Error).stack }); }
}

/* ── مرورگر ساختگی ── */
const store = new Map<string, string>();
const localStorage = {
  getItem: (k: string) => (store.has(k) ? store.get(k)! : null),
  setItem: (k: string, v: string) => { store.set(k, String(v)); },
  removeItem: (k: string) => { store.delete(k); },
};
const g = globalThis as any;
g.window = g; g.localStorage = localStorage; g.location = { origin: 'https://qortex.test', pathname: '/app', search: '' };
process.env.NEXT_PUBLIC_DATA_MODE = 'api';
process.env.NEXT_PUBLIC_API_BASE = '/api/v1';

const lockNames: string[] = [];
let lockChain = Promise.resolve();
Object.defineProperty(globalThis, 'navigator', {
  value: { locks: { request: (name: string, cb: () => Promise<unknown>) => {
    lockNames.push(name);
    const run = lockChain.then(cb); lockChain = run.then(() => undefined, () => undefined); return run;
  } } },
  configurable: true,
});

const b64 = (o: object) => Buffer.from(JSON.stringify(o)).toString('base64url');
const jwt = (expSec: number, sub = 'u1') => `${b64({ alg: 'HS512' })}.${b64({ sub, exp: expSec })}.sig`;
const now = () => Math.floor(Date.now() / 1000);

type Call = { url: string; init: RequestInit };
let calls: Call[] = [];
let refreshOk = true;
let refreshDelay = 0;
g.fetch = async (url: string, init: RequestInit = {}) => {
  calls.push({ url, init });
  const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
  if (url.endsWith('/auth/refresh')) {
    if (refreshDelay) await new Promise((r) => setTimeout(r, refreshDelay));
    return refreshOk ? json(200, { access_token: jwt(now() + 900), refresh_token: '' }) : json(401, { detail: 'نشست منقضی شده است' });
  }
  if (url.endsWith('/x/422')) return json(422, { detail: 'نام و نام خانوادگی: دست‌کم 2 نویسه لازم است.',
    errors: [{ field: 'full_name', message: 'نام و نام خانوادگی: دست‌کم 2 نویسه لازم است.', type: 'string_too_short' },
             { field: 'body → email', message: 'ایمیل: نشانی ایمیل معتبر نیست.', type: 'value_error' }] });
  if (url.includes('/x/422-fastapi')) return json(422, { detail: [{ loc: ['body', 'code'], msg: 'Field required' }] });
  if (url.includes('/x/502-html')) return new Response('<html><body>502 Bad Gateway</body></html>', { status: 502, headers: { 'Content-Type': 'text/html' } });
  if (url.includes('/x/502-text')) return new Response('Bad Gateway', { status: 502 });
  if (url.includes('/x/200-html')) return new Response('<!DOCTYPE html><html><body>Qortex</body></html>', { status: 200, headers: { 'Content-Type': 'text/html' } });
  const auth = new Headers(init.headers).get('Authorization');
  return auth ? json(200, { ok: true, auth }) : json(401, { detail: 'unauthenticated' });
};

const client = await import('../src/lib/api/client');
const { buildCsp, newNonce } = await import('../src/lib/security/csp');
const { mergeAcceptances, hasAcceptedCurrentTerms } = await import('../src/lib/selectors');
const { api, tokens, ensureAccessToken, setSessionLostHandler, broadcastLogout } = client;

await test('مهاجرت: refresh قدیمیِ localStorage یک بار به کوکی می‌رود و پاک می‌شود', async () => {
  store.set('qortex_access_token_v1', jwt(now() - 10)); store.set('qortex_refresh_token_v1', 'legacy-rt');
  calls = [];
  const at = await ensureAccessToken();
  assert.ok(at);
  const r = calls.find((c) => c.url.endsWith('/auth/refresh'))!;
  assert.equal(new Headers(r.init.headers).get('X-Session-Mode'), 'cookie');
  assert.deepEqual(JSON.parse(String(r.init.body)), { refresh_token: 'legacy-rt' });
  assert.equal(store.has('qortex_access_token_v1') || store.has('qortex_refresh_token_v1'), false);
});

await test('توکن هرگز در localStorage نوشته نمی‌شود', () => {
  tokens.set(jwt(now() + 900), 'body-refresh-should-be-dropped');
  assert.equal([...store.keys()].filter((k) => k.startsWith('qortex_')).length, 0);
  assert.equal(tokens.refresh(), null);
});

await test('پس از بارگذاری دوباره: درخواست‌های هم‌زمان با یک تازه‌سازی (کوکی) و Bearer تازه', async () => {
  tokens.clear(); calls = []; refreshDelay = 30;
  const rs = await Promise.all([api.get('/a'), api.get('/b'), api.get('/c')]) as { auth: string }[];
  refreshDelay = 0;
  assert.equal(calls.filter((c) => c.url.endsWith('/auth/refresh')).length, 1);
  assert.ok(rs.every((r) => r.auth.startsWith('Bearer ')));
  assert.equal(calls.filter((c) => !c.url.endsWith('/auth/refresh')).length, 3, 'بدون ۴۰۱ و تلاش دوباره');
  assert.ok(lockNames.includes('qortex-auth-refresh'), 'تازه‌سازی در قفل وبِ بین‌تبی');
});

await test('توکنِ رو به انقضا پیش از درخواست تازه می‌شود', async () => {
  tokens.set(jwt(now() + 5)); calls = [];
  await api.get('/d');
  assert.equal(calls[0].url.endsWith('/auth/refresh'), true);
});

await test('تازه‌سازی ناموفق → ۴۰۱ و اعلام «نشست از دست رفت»', async () => {
  tokens.clear(); refreshOk = false; let lost = 0;
  setSessionLostHandler(() => { lost++; });
  await assert.rejects(api.get('/e'), (e: any) => e.status === 401);
  assert.equal(lost, 1);
  assert.equal(await ensureAccessToken(), null);
  refreshOk = true; setSessionLostHandler(null);
});

await test('۴۰۱ِ درخواستی که با توکن قدیمی رفته، پس از تازه‌سازیِ دیگری با توکن تازه تکرار می‌شود (بدون تازه‌سازی دوم)', async () => {
  const old = jwt(now() + 900, 'old');
  tokens.set(old); calls = [];
  const realFetch = g.fetch;
  g.fetch = async (url: string, init: RequestInit = {}) => {
    const auth = new Headers(init.headers).get('Authorization');
    if (auth === `Bearer ${old}`) {                 // سرور توکن قدیمی را نمی‌پذیرد و هم‌زمان تب دیگری تازه کرده
      tokens.set(jwt(now() + 900, 'new'));
      calls.push({ url, init });
      return new Response('{"detail":"expired"}', { status: 401 });
    }
    return realFetch(url, init);
  };
  const r = await api.get('/f') as { auth: string };
  g.fetch = realFetch;
  assert.ok(r.auth.includes(jwt(now() + 900, 'new').split('.')[1]));
  assert.equal(calls.filter((c) => c.url.endsWith('/auth/refresh')).length, 0);
});

await test('درخواست بی‌نام (ورود/ثبت‌نام) توکن نمی‌فرستد و تازه‌سازی نمی‌کند', async () => {
  tokens.clear(); calls = [];
  await assert.rejects(api.post('/auth/login', {}, { anonymous: true }));
  assert.equal(calls.length, 1);
  assert.equal(new Headers(calls[0].init.headers).get('Authorization'), null);
});

await test('خروج در یک تب، تب‌های دیگر را هم بیرون می‌برد (BroadcastChannel)', async () => {
  tokens.set(jwt(now() + 900)); let lost = 0;
  setSessionLostHandler(() => { lost++; });
  const other = new BroadcastChannel('qortex-auth');
  other.postMessage('logout');                      // پیام «تب دیگر»
  await new Promise((r) => setTimeout(r, 50));
  assert.equal(lost, 1); assert.equal(tokens.access(), null);
  const got: unknown[] = [];
  other.onmessage = (e) => got.push(e.data);
  broadcastLogout();
  await new Promise((r) => setTimeout(r, 50));
  assert.deepEqual(got, ['logout']);
  other.close(); setSessionLostHandler(null);
});

await test('CSP: nonce، strict-dynamic و بدون unsafe-inline در script-src', () => {
  const n1 = newNonce(), n2 = newNonce();
  assert.notEqual(n1, n2); assert.equal(Buffer.from(n1, 'base64').length, 16);
  const csp = buildCsp(n1);
  const script = csp.split('; ').find((d) => d.startsWith('script-src'))!;
  assert.equal(script, `script-src 'self' 'nonce-${n1}' 'strict-dynamic'`);
  assert.ok(!script.includes('unsafe-inline') && !script.includes('unsafe-eval'));
  for (const d of ["object-src 'none'", "base-uri 'self'", "frame-ancestors 'self'", "connect-src 'self'"]) assert.ok(csp.includes(d), d);
});

await test('پذیرش قوانین از سرور در فهرست محلی ادغام می‌شود (بدون تکرار)', () => {
  const terms = [{ id: 'tm2', version: '2.0', isCurrent: true, requiresReaccept: true }];
  const local = [{ userId: 'u1', version: '1.0' }];
  assert.equal(hasAcceptedCurrentTerms(terms, local, 'u1'), false);
  const merged = mergeAcceptances(local, 'u1', [{ version: '2.0', terms_id: 'tm2', accepted_at: '2026-11-17T10:00:00Z' },
                                               { version: '1.0', terms_id: 'tm1', accepted_at: '2026-01-15T10:00:00Z' }]);
  assert.equal(merged.length, 2);
  assert.equal(hasAcceptedCurrentTerms(terms, merged, 'u1'), true);
  assert.equal(hasAcceptedCurrentTerms(terms, merged, 'u2'), false);
});

/* v8.3.2 — قالب ۴۲۲ سرور ({detail, errors:[{field, message}]}) و خطای غیرJSONِ پروکسی */
await test('۴۲۲ سرور: پیامِ مشخصِ فیلد نمایش داده و خطای هر فیلد خوانده می‌شود', async () => {
  const e = await client.api.post('/x/422', {}, { anonymous: true }).catch((x: unknown) => x) as InstanceType<typeof client.ApiError>;
  assert.equal(e.status, 422);
  assert.equal(e.message, 'نام و نام خانوادگی: دست‌کم 2 نویسه لازم است.');
  assert.deepEqual(e.fieldErrors, { full_name: 'نام و نام خانوادگی: دست‌کم 2 نویسه لازم است.', email: 'ایمیل: نشانی ایمیل معتبر نیست.' });
});
await test('۴۲۲ با قالب پیش‌فرض FastAPI هم هنوز خوانده می‌شود', async () => {
  const e = await client.api.post('/x/422-fastapi', {}, { anonymous: true }).catch((x: unknown) => x) as InstanceType<typeof client.ApiError>;
  assert.deepEqual(e.fieldErrors, { code: 'Field required' });
});
await test('۵۰۲ با HTML یا متن خام پروکسی: پیام کاربرپسند، نه «Bad Gateway»', async () => {
  for (const u of ['/x/502-html', '/x/502-text']) {
    const e = await client.api.get(u, undefined, { anonymous: true }).catch((x: unknown) => x) as InstanceType<typeof client.ApiError>;
    assert.equal(e.status, 502);
    assert.equal(e.message, 'سرور در دسترس نیست؛ چند لحظه بعد دوباره تلاش کنید.');
  }
});

await test('سؤال امنیتی: فقط پاسخ درستِ سرور پذیرفته می‌شود؛ HTML یا بدنهٔ خالی جعبهٔ «—» بی‌صدا نمی‌سازد (v8.3.4)', async () => {
  // درون آزمون بار می‌شود تا همین فایل روی نسخه‌های قدیمی (بی‌این ماژول) هم اجرا شود و فقط این آزمون رد شود
  const { isCaptchaPayload } = await import('../src/lib/api/captcha');
  assert.equal(isCaptchaPayload({ token: 'abc', question: '۱۲ × ۴ = ؟', expires_in: 300 }), true);
  assert.equal(isCaptchaPayload({ token: 'abc', question: '7 + 3 = ?' }), true);
  for (const bad of [[], {}, null, '', '<!DOCTYPE html>', { token: '', question: '۷ + ۳ = ؟' }, { token: 'abc', question: '—' },
                     { token: 'abc' }, { question: '۷ + ۳ = ؟' }]) {
    assert.equal(isCaptchaPayload(bad), false, JSON.stringify(bad));
  }
  // پروکسی درخواست را به وب‌اپ داده: ۲۰۰ با HTML — کلاینت متن برمی‌گرداند و کپچا آن را رد می‌کند
  const html = await api.get('/x/200-html', undefined, { anonymous: true });
  assert.equal(typeof html, 'string');
  assert.equal(isCaptchaPayload(html), false);
});

await test('v8.4.1: مقصد پس از ورود (?next=) فقط مسیرِ همین سایت — نه نشانیِ سایت دیگر', async () => {
  const auth = await import('../src/lib/auth');
  const safeNextPath = (auth as any).safeNextPath as ((v: string | null | undefined) => string) | undefined;
  assert.equal(typeof safeNextPath, 'function', 'safeNextPath نیست');
  for (const ok of ['/app/dashboard', '/app/proposals?tab=2', '/register?ref=Ab12Cd34']) assert.equal(safeNextPath!(ok), ok);
  for (const bad of ['https://evil.example/login', '//evil.example', '/\\evil.example', 'javascript:alert(1)', ' https://x',
                     'evil.example', '', null, undefined, '/app\\..\\x', '/a\nb']) {
    assert.equal(safeNextPath!(bad as any), '/app/dashboard', String(bad));
  }
});

await test('v8.4.1: کد دعوت از خودِ کد یا از نشانیِ کامل لینک خوانده می‌شود', async () => {
  const team = await import('../src/lib/api/team-service');
  const inviteCodeFrom = (team as any).inviteCodeFrom as ((v: string) => string) | undefined;
  assert.equal(typeof inviteCodeFrom, 'function', 'inviteCodeFrom نیست');
  assert.equal(inviteCodeFrom!('Ab12Cd34'), 'Ab12Cd34');
  assert.equal(inviteCodeFrom!(' https://qortexai.ir/register?ref=Ab12Cd34 '), 'Ab12Cd34');
  assert.equal(inviteCodeFrom!('https://qortexai.ir/register?x=1&ref=Zz99'), 'Zz99');
  for (const bad of ['', '   ', 'ab', '<script>', 'https://qortexai.ir/register', 'a-b_c']) assert.equal(inviteCodeFrom!(bad), '', bad);
});

const failed = results.filter((r) => !r.ok);
for (const r of results) console.log(`${r.ok ? '✓' : '✗'} ${r.name}${r.ok ? '' : '\n' + r.err}`);
console.log(`\n${results.length - failed.length}/${results.length} passed`);
process.exit(failed.length ? 1 : 0);
