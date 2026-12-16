'use client';
/* کلاینت HTTP سامانه — تنها جایی که fetch به بک‌اند زده می‌شود.

   چرا یک‌جا: تا امروز کنسول اصلاً با بک‌اند حرف نمی‌زد و همه‌چیز روی
   localStorage بود، در حالی که بک‌اند ۲۲۹ عملیات آماده دارد. اگر هر
   صفحه fetch خودش را بزند، همان واگراییِ بی‌صدایی تکرار می‌شود که
   CLAUDE.md دربارهٔ موتور مالی هشدار داده. تفسیر خطا، توکن، و تازه‌سازی
   نشست همه اینجا می‌مانند.

   قرارداد بک‌اند (از openapi.json):
     • احراز هویت: HTTPBearer روی هدر Authorization
     • ورود: POST /auth/login → { access_token, refresh_token, token_type }
     • تازه‌سازی: POST /auth/refresh
     • خطا: بدنهٔ { detail: string | [{ msg, loc }] }
*/
import { formatLang } from '@/lib/format';

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ?? 'http://127.0.0.1:8000/api/v1';

/* ── نگه‌داری توکن ─────────────────────────────────────
   v1.6: توکن دسترسی فقط در حافظهٔ همین تب است، نه localStorage؛ refresh token فقط در کوکیِ
   HttpOnly (مسیر /api/v1/auth، SameSite=Strict) که جاوااسکریپت اصلاً به آن دسترسی ندارد.
   پیش از این هر دو در localStorage بودند و هر اسکریپتِ تزریق‌شده (XSS، افزونهٔ مرورگر آلوده)
   می‌توانست نشست را بدزدد؛ حالا چیزی برای خواندن نیست و اجرای خودِ اسکریپت تزریقی هم با CSP
   مبتنی بر nonce (src/middleware.ts) بسته است.

   پس از بارگذاری دوبارهٔ صفحه حافظه خالی است: ensureAccessToken یک بار /auth/refresh را با کوکی
   صدا می‌زند. چند تبِ هم‌زمان با قفل وب (navigator.locks) نوبتی تازه‌سازی می‌کنند — سرور refresh
   token را در هر تازه‌سازی می‌چرخاند و دو تازه‌سازیِ هم‌زمان با کوکیِ قدیمی، یکی را بیرون می‌انداخت. */
const LEGACY_ACCESS_KEY = 'qortex_access_token_v1';
const LEGACY_REFRESH_KEY = 'qortex_refresh_token_v1';
let memAccess: string | null = null;

const hasStorage = (): boolean => typeof window !== 'undefined' && !!window.localStorage;
function legacyRefresh(): string | null {
  if (!hasStorage()) return null;
  try { return window.localStorage.getItem(LEGACY_REFRESH_KEY); } catch { return null; }
}
function clearLegacy(): void {
  if (!hasStorage()) return;
  try {
    window.localStorage.removeItem(LEGACY_ACCESS_KEY);
    window.localStorage.removeItem(LEGACY_REFRESH_KEY);
  } catch { /* حالت خصوصی */ }
}

export const tokens = {
  access(): string | null { return memAccess; },
  /** فقط برای مهاجرت از نسخهٔ قبل: refresh قدیمیِ localStorage یک بار به کوکی منتقل و پاک می‌شود */
  refresh(): string | null { return legacyRefresh(); },
  /** refresh در بدنه (حالت bearer) عمداً نگه داشته نمی‌شود؛ نشست مرورگر فقط با کوکی است */
  set(access: string, _refresh?: string): void { memAccess = access || null; clearLegacy(); },
  clear(): void { memAccess = null; clearLegacy(); },
};

/** exp توکن JWT (ثانیه) — بدون اعتبارسنجی امضا؛ فقط برای تازه‌سازیِ به‌موقع */
function expiresSoon(token: string, skewSeconds = 30): boolean {
  try {
    const part = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
    const payload = JSON.parse(atob(part + '='.repeat((4 - (part.length % 4)) % 4)));
    return typeof payload.exp === 'number' && payload.exp * 1000 - Date.now() < skewSeconds * 1000;
  } catch { return false; }
}

/* خروج در یک تب، بقیهٔ تب‌ها را هم بیرون می‌برد (قبلاً localStorage مشترک این کار را می‌کرد) */
let channel: BroadcastChannel | null = null;
function authChannel(): BroadcastChannel | null {
  if (typeof window === 'undefined' || typeof BroadcastChannel === 'undefined') return null;
  if (!channel) {
    channel = new BroadcastChannel('qortex-auth');
    channel.onmessage = (e) => {
      if (e.data === 'logout') { memAccess = null; onSessionLost?.(); }
    };
  }
  return channel;
}
if (typeof window !== 'undefined') authChannel();
export function broadcastLogout(): void {
  try { authChannel()?.postMessage('logout'); } catch { /* بی‌اهمیت */ }
}

/** خطای API با کد وضعیت و پیام فارسیِ قابل نمایش */
export class ApiError extends Error {
  readonly status: number;
  readonly detail: unknown;
  /** خطاهای اعتبارسنجی به تفکیک فیلد — برای نشان‌دادن زیر همان ورودی */
  readonly fieldErrors: Record<string, string>;
  /** سرآیندهای پاسخ خطا — نشانه‌های ماشینیِ مستقل از زبان پیام (مثل X-2FA-Required، v8.3) */
  readonly headers: Headers | null;

  constructor(status: number, detail: unknown, fieldErrors: Record<string, string> = {}, headers: Headers | null = null) {
    super(humanMessage(status, detail));
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
    this.fieldErrors = fieldErrors;
    this.headers = headers;
  }

  /** مقدار یک سرآیند پاسخ (بی‌حساسیت به حروف) */
  header(name: string): string | null {
    try { return this.headers?.get(name) ?? null; } catch { return null; }
  }

  /** خطای شبکه‌ای است، نه پاسخِ سرور */
  get isOffline(): boolean { return this.status === 0; }
}

/* FastAPI برای ۴۲۲ آرایه‌ای از {loc, msg} می‌دهد و برای بقیه رشته.
   هر دو را به یک پیام قابل خواندن تبدیل می‌کنیم. */
function humanMessage(status: number, detail: unknown): string {
  if (status === 0) return 'ارتباط با سرور برقرار نشد. اتصال شبکه را بررسی کنید.';
  if (typeof detail === 'string' && detail.trim()) return detail;
  if (Array.isArray(detail) && detail.length) {
    const first = detail[0] as { msg?: string };
    if (first?.msg) return first.msg;
  }
  const byStatus: Record<number, string> = {
    400: 'درخواست نامعتبر بود.',
    401: 'نشست شما منقضی شده است. دوباره وارد شوید.',
    403: 'برای این کار دسترسی ندارید.',
    404: 'موردی که خواستید پیدا نشد.',
    409: 'این مورد از قبل وجود دارد یا با وضعیت فعلی سازگار نیست.',
    422: 'داده‌های ورودی نامعتبر هستند',
    413: 'حجم فایل بیش از حد مجاز است.',
    429: 'تعداد درخواست‌ها زیاد بود. کمی صبر کنید.',
    500: 'خطای داخلی سرور. اگر تکرار شد به پشتیبانی اطلاع دهید.',
    502: 'سرور در دسترس نیست؛ چند لحظه بعد دوباره تلاش کنید.',
    503: 'سرویس موقتاً در دسترس نیست.',
    504: 'سرور در دسترس نیست؛ چند لحظه بعد دوباره تلاش کنید.',
  };
  return byStatus[status] ?? `خطای غیرمنتظره (${status})`;
}

/* خطای فیلدها در دو قالب:
   - قالب سرور ما (apps/api/app/main.py › validation_handler): { detail, errors: [{ field: 'a → b', message }] }
   - قالب پیش‌فرض FastAPI: { detail: [{ loc: ['body', 'x'], msg }] }
   v8.3.2: پیش‌تر فقط قالب دوم خوانده می‌شد و خطای فیلدها هرگز به صفحه نمی‌رسید. */
function fieldErrorsOf(body: unknown): Record<string, string> {
  const out: Record<string, string> = {};
  const errs = (body as { errors?: unknown })?.errors;
  if (Array.isArray(errs)) {
    for (const e of errs as { field?: string; message?: string }[]) {
      const name = String(e?.field ?? '').split('→').pop()?.trim() ?? '';
      if (name && e.message && !out[name]) out[name] = e.message;
    }
  }
  const detail = (body as { detail?: unknown })?.detail ?? body;
  if (Array.isArray(detail)) {
    for (const e of detail as { loc?: unknown[]; msg?: string }[]) {
      // loc معمولاً ['body', 'fieldName'] است؛ آخرین جزء نام فیلد است
      const name = Array.isArray(e.loc) ? String(e.loc[e.loc.length - 1]) : '';
      if (name && e.msg && !out[name]) out[name] = e.msg;
    }
  }
  return out;
}

/* ── تازه‌سازی نشست ─────────────────────────────────────
   اگر چند درخواست همزمان ۴۰۱ بگیرند، نباید هرکدام جدا refresh بزنند —
   وگرنه توکن تازه بلافاصله با توکن تازه‌تر باطل می‌شود. همه به یک
   Promise مشترک وصل می‌شوند. */
let refreshing: Promise<boolean> | null = null;

async function refreshOnce(): Promise<boolean> {
  // refresh token در کوکی HttpOnly است (credentials: same-origin)؛ refresh قدیمیِ localStorage فقط برای مهاجرت
  const rt = tokens.refresh();
  try {
    const res = await fetch(`${API_BASE}/auth/refresh`, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-Session-Mode': 'cookie' },
      body: JSON.stringify(rt ? { refresh_token: rt } : {}),
    });
    if (!res.ok) return false;
    const data = await res.json();
    if (!data?.access_token) return false;
    tokens.set(data.access_token, data.refresh_token);
    return true;
  } catch {
    return false;
  }
}

async function refreshSession(): Promise<boolean> {
  if (refreshing) return refreshing;
  const locks = typeof navigator !== 'undefined'
    ? (navigator as Navigator & { locks?: { request: <T>(name: string, cb: () => Promise<T>) => Promise<T> } }).locks
    : undefined;
  const p = locks?.request ? locks.request('qortex-auth-refresh', refreshOnce) : refreshOnce();
  /* همه‌ی درخواست‌هایی که هم‌زمان ۴۰۱ گرفته‌اند به همین یک Promise وصل‌اند؛ به‌محض پایان پاک می‌شود.
     قبلاً با setTimeout(0) پاک می‌شد: درخواستی که در همان دور ۴۰۱ می‌گرفت «موفقِ» کهنه را می‌دید و
     بی‌توکن دوباره می‌فرستاد. ۴۰۱ِ درخواستی که با توکنِ قبلی رفته بود در rawRequest جدا حل می‌شود. */
  refreshing = p.finally(() => { refreshing = null; });
  return refreshing;
}

/** توکن دسترسیِ معتبر برای fetchهای خام (دانلود فایل، آپلود…)؛ در صورت نیاز یک بار با کوکی تازه می‌کند. */
export async function ensureAccessToken(): Promise<string | null> {
  if (memAccess && !expiresSoon(memAccess)) return memAccess;
  if (DATA_MODE !== 'api') return memAccess;
  return (await refreshSession()) ? memAccess : null;
}

/** وقتی نشست به‌کل از دست رفت — پوسته با این کاربر را به صفحهٔ ورود می‌برد */
type SessionLostHandler = () => void;
let onSessionLost: SessionLostHandler | null = null;
export function setSessionLostHandler(fn: SessionLostHandler | null): void {
  onSessionLost = fn;
}

/** v8.3.9: مدیر پلتفرمِ بی ورود دومرحله‌ای — سرور ۴۰۳ با «X-Qortex-Mfa: setup-required» می‌دهد و پوسته
    او را به «پروفایل ← امنیت» می‌برد (apps/api/app/services/admin_guard.py › mfa_blocked) */
/** v8.3.10: «org-setup-required» — مدیرِ سازمانی که ۲FA را برای مدیرانش الزامی کرده (app/services/org_security.py) */
export type MfaReason = 'platform' | 'org';
type MfaRequiredHandler = (reason: MfaReason) => void;
let onMfaRequired: MfaRequiredHandler | null = null;
export function setMfaRequiredHandler(fn: MfaRequiredHandler | null): void {
  onMfaRequired = fn;
}
export const MFA_HEADER = 'X-Qortex-Mfa';
const MFA_VALUES: Record<string, MfaReason> = { 'setup-required': 'platform', 'org-setup-required': 'org' };
function mfaReasonOf(status: number, headers: Headers | null | undefined): MfaReason | null {
  if (status !== 403) return null;
  return MFA_VALUES[headers?.get?.(MFA_HEADER) ?? ''] ?? null;
}
/** همان ۴۰۳ «اول ورود دومرحله‌ای» — پوسته خودش راهنمایی می‌کند، پس پیام خطای جدا لازم نیست */
export function isMfaRequiredError(e: unknown): boolean {
  return e instanceof ApiError && mfaReasonOf(e.status, e.headers) !== null;
}
/** پس از روشن شدن ورود دومرحله‌ای: پوسته داده‌هایی را که با ۴۰۳ نیامده بودند دوباره می‌خواند و صفحهٔ
    پروفایل راهنمای «الزامی است» را برمی‌دارد. خروجی: تابع لغو. */
const mfaSatisfiedListeners = new Set<() => void>();
export function onMfaSatisfied(fn: () => void): () => void {
  mfaSatisfiedListeners.add(fn);
  return () => { mfaSatisfiedListeners.delete(fn); };
}
export function notifyMfaSatisfied(): void {
  mfaSatisfiedListeners.forEach((fn) => fn());
}

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
  /** پارامترهای کوئری — مقدارهای undefined/null حذف می‌شوند */
  query?: Record<string, string | number | boolean | undefined | null>;
  /** بدون توکن بفرست (ورود، ثبت‌نام، مسیرهای عمومی) */
  anonymous?: boolean;
  signal?: AbortSignal;
  /** برای آپلود — بدنه FormData است و Content-Type را مرورگر می‌گذارد */
  formData?: FormData;
  timeoutMs?: number;
  /** سرآیندهای اضافه — مثل If-Match سرویس بودجه */
  headers?: Record<string, string>;
  /** دسترسی به پاسخ خام پس از موفقیت — مثلاً برای خواندن ETag */
  onResponse?: (res: Response) => void;
}

function buildUrl(path: string, query?: RequestOptions['query']): string {
  /* API_BASE در استقرار نسبی است ('/api/v1' — infra/compose/docker-compose.prod.yml)؛ new URL بدون مبدأ
     برای نشانی نسبی TypeError می‌دهد و هر درخواست «ارتباط برقرار نشد» می‌شد. */
  const origin = typeof window !== 'undefined' ? window.location.origin : 'http://localhost';
  const url = new URL(
    path.startsWith('http') ? path : `${API_BASE}${path.startsWith('/') ? '' : '/'}${path}`,
    origin,
  );
  for (const [k, v] of Object.entries(query ?? {})) {
    if (v === undefined || v === null || v === '') continue;
    url.searchParams.set(k, String(v));
  }
  return url.toString();
}

async function rawRequest<T>(path: string, opts: RequestOptions, retry: boolean): Promise<T> {
  const { method = 'GET', body, query, anonymous, signal, formData, timeoutMs = 30_000 } = opts;

  // X-Lang: سرور پیام خطا و خروجی‌های اکسل/PDF را به زبان کاربر می‌سازد (apps/api/app/core/i18n.py)
  // X-Session-Mode: نشست مرورگر — refresh token فقط در کوکی HttpOnly (apps/api/app/routers/auth.py › _issue)
  const headers: Record<string, string> = { 'X-Lang': formatLang(), 'X-Session-Mode': 'cookie', ...(opts.headers ?? {}) };
  if (!formData) headers['Content-Type'] = 'application/json';
  let sentToken: string | null = null;
  if (!anonymous) {
    // پس از بارگذاری دوباره، حافظه خالی است — به‌جای یک ۴۰۱ حتمی، اول با کوکی توکن تازه گرفته می‌شود
    sentToken = memAccess && !expiresSoon(memAccess) ? memAccess : await ensureAccessToken();
    if (sentToken) headers.Authorization = `Bearer ${sentToken}`;
  }

  /* مهلت زمانی خودمان: fetch به‌تنهایی هرگز timeout نمی‌شود و یک درخواستِ
     معلق، اسپینر را برای همیشه می‌چرخاند. */
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  if (signal) signal.addEventListener('abort', () => ctrl.abort(), { once: true });

  let res: Response;
  try {
    res = await fetch(buildUrl(path, query), {
      method,
      headers,
      body: formData ?? (body === undefined ? undefined : JSON.stringify(body)),
      signal: ctrl.signal,
    });
  } catch (e) {
    clearTimeout(timer);
    if ((e as Error)?.name === 'AbortError' && signal?.aborted) throw e;
    // شبکه قطع، سرور خاموش، یا مهلت تمام شد
    throw new ApiError(0, null);
  }
  clearTimeout(timer);

  if (res.status === 401 && !anonymous && retry) {
    // درخواست دیگری در این فاصله توکن را تازه کرده — همان را به کار ببر، تازه‌سازیِ دوم نه
    if (memAccess && memAccess !== sentToken && !expiresSoon(memAccess)) return rawRequest<T>(path, opts, false);
    // یک بار تازه‌سازی و یک بار تلاش دوباره — نه بیشتر، تا حلقه نشود
    if (await refreshSession()) return rawRequest<T>(path, opts, false);
    tokens.clear();
    onSessionLost?.();
    throw new ApiError(401, 'نشست شما منقضی شده است. دوباره وارد شوید.');
  }

  if (res.ok) opts.onResponse?.(res);
  if (res.status === 204) return undefined as T;

  const text = await res.text();
  let data: unknown = null;
  if (text) {
    try { data = JSON.parse(text); } catch { data = text; }
  }

  if (!res.ok) {
    /* فقط بدنهٔ JSON سرور پیام است. متن/HTML خطای پروکسی (مثلاً «Bad Gateway» یا صفحهٔ ۵۰۲) پیام نیست؛
       پیش‌تر همان متن انگلیسی خام به کاربر فارسی‌زبان نشان داده می‌شد (v8.3.2). */
    const isJson = typeof data === 'object' && data !== null;
    const detail = isJson ? ((data as { detail?: unknown }).detail ?? data) : null;
    const err = new ApiError(res.status, detail, isJson ? fieldErrorsOf(data) : {}, res.headers ?? null);
    const mfaReason = mfaReasonOf(res.status, res.headers);
    if (mfaReason) onMfaRequired?.(mfaReason);
    /* سرویس بودجه بدنهٔ ساخت‌یافته می‌دهد ({detail, code, current_version, errors…})
       — کامل نگه داشته می‌شود تا صفحه بتواند ۴۰۹ و فهرست خطا را نشان دهد. */
    (err as ApiError & { body?: unknown }).body = data;
    throw err;
  }
  return data as T;
}

/** درخواست به API. خطا را به‌صورت ApiError پرتاب می‌کند. */
export function request<T = unknown>(path: string, opts: RequestOptions = {}): Promise<T> {
  return rawRequest<T>(path, opts, true);
}

export const api = {
  get:  <T = unknown>(path: string, query?: RequestOptions['query'], o: RequestOptions = {}) =>
    request<T>(path, { ...o, method: 'GET', query }),
  post: <T = unknown>(path: string, body?: unknown, o: RequestOptions = {}) =>
    request<T>(path, { ...o, method: 'POST', body }),
  put:  <T = unknown>(path: string, body?: unknown, o: RequestOptions = {}) =>
    request<T>(path, { ...o, method: 'PUT', body }),
  patch:<T = unknown>(path: string, body?: unknown, o: RequestOptions = {}) =>
    request<T>(path, { ...o, method: 'PATCH', body }),
  del:  <T = unknown>(path: string, o: RequestOptions = {}) =>
    request<T>(path, { ...o, method: 'DELETE' }),
  upload: <T = unknown>(path: string, form: FormData, o: RequestOptions = {}) =>
    request<T>(path, { ...o, method: 'POST', formData: form, timeoutMs: o.timeoutMs ?? 120_000 }),
};

/** آیا فرانت باید با بک‌اند واقعی کار کند یا با دادهٔ محلی؟ */
export const DATA_MODE: 'api' | 'mock' =
  process.env.NEXT_PUBLIC_DATA_MODE === 'api' ? 'api' : 'mock';

/** آیا بک‌اند بالاست؟ برای نمایش وضعیت اتصال در پوسته. */
export async function ping(timeoutMs = 4000): Promise<boolean> {
  try {
    const base = API_BASE.replace(/\/api\/v1\/?$/, '');
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    const res = await fetch(`${base}/health`, { signal: ctrl.signal });
    clearTimeout(timer);
    return res.ok;
  } catch {
    return false;
  }
}
