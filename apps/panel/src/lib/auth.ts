import { demoPasswordMatches } from './sha256';
/* احراز هویت — منطق خالص و تست‌پذیر، بدون DOM.
   در حالت mock همین‌جا اجرا می‌شود؛ در حالت api همین امضاها به
   POST /auth/login و … نگاشت می‌شوند (src/lib/api/index.ts). */
import type { Role } from '@/lib/generated/features';
import { COMMON_PASSWORD_MESSAGE, isCommonPassword } from './common-passwords';

export interface AuthUser {
  id: string; name: string; email: string; mobile?: string; password?: string; passwordHash?: string;
  role: Role; orgId: string | null; active?: boolean; twoFactorEnabled?: boolean; displayId?: string;
}
export interface Membership { id: string; userId: string; orgId: string; orgRole: Role; status: string }

export type LoginResult =
  | { ok: true; kind: 'session'; user: AuthUser }
  | { ok: true; kind: '2fa'; user: AuthUser; code: string }
  | { ok: false; error: string; lockedUntilMs?: number };

export const SESSION_MINUTES_DEFAULT = 60;
export const MAX_ATTEMPTS = 5;
export const LOCK_MINUTES = 10;

/** شمارهٔ موبایل ایران → «09xxxxxxxxx» یا '' اگر معتبر نیست — همان قاعدهٔ سرور (apps/api/app/core/phone.py).
    ارقام فارسی و عربی (صفحه‌کلید گوشی)، +98، 0098، 98 و فاصله پذیرفته می‌شوند. v8.3: پیش‌تر «۰۹۱۲…» رد می‌شد. */
export function normalizeIranMobile(raw: string): string {
  let s = String(raw ?? '')
    .replace(/[۰-۹]/g, (d) => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d)))
    .replace(/[٠-٩]/g, (d) => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)))
    .replace(/[^0-9+]/g, '');
  if (s.startsWith('+98')) s = '0' + s.slice(3);
  else if (s.startsWith('0098')) s = '0' + s.slice(4);
  else if (s.startsWith('98') && s.length === 12) s = '0' + s.slice(2);
  else if (s.startsWith('9') && s.length === 10) s = '0' + s;
  return /^09[0-9]{9}$/.test(s) ? s : '';
}
export const isValidIranMobile = (m: string) => normalizeIranMobile(m) !== '';
/** کد شش‌رقمی پیامک — ارقام فارسی/عربی و فاصله پذیرفته؛ '' اگر شش رقم نیست */
export function normalizeOtp(raw: string): string {
  const s = String(raw ?? '')
    .replace(/[۰-۹]/g, (d) => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d)))
    .replace(/[٠-٩]/g, (d) => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d)))
    .replace(/\s+/g, '');
  return /^[0-9]{6}$/.test(s) ? s : '';
}
export const isValidEmail = (e: string) => /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(String(e).trim());

/** قواعد رمز — فهرست ایرادها برمی‌گرداند تا UI همه را یک‌جا نشان دهد */
export function passwordIssues(pw: string): string[] {
  const out: string[] = [];
  if ((pw ?? '').length < 8) out.push('حداقل ۸ کاراکتر');
  // v8.3.12: همان سقف سرور (apps/api/app/core/password_policy.py) — bcrypt فقط ۷۲ بایت اول را می‌سنجد
  if (new TextEncoder().encode(pw ?? '').length > 72) out.push('حداکثر ۷۲ نویسه');
  if (!/[A-Z]/.test(pw)) out.push('حداقل یک حرف بزرگ انگلیسی');
  if (!/[a-z]/.test(pw)) out.push('حداقل یک حرف کوچک انگلیسی');
  if (!/\d/.test(pw)) out.push('حداقل یک رقم');
  if (!/[^A-Za-z0-9]/.test(pw)) out.push('حداقل یک نماد (@ # $ …)');
  // v8.3.9: همان بررسی سرور (apps/api/app/core/password_policy.py) — فقط وقتی بقیهٔ قاعده‌ها برقرار است
  if (!out.length && isCommonPassword(pw)) out.push(COMMON_PASSWORD_MESSAGE);
  return out;
}
export function passwordStrength(pw: string): { score: 0 | 1 | 2 | 3 | 4; label: string } {
  const list = passwordIssues(pw);
  // v8.3.9: رمز رایج (Password@123) همهٔ قاعده‌ها را دارد ولی پذیرفته نمی‌شود؛ نشانگر نباید «قوی» بگوید
  if (list.includes(COMMON_PASSWORD_MESSAGE)) return { score: 1, label: 'ضعیف' };
  const issues = list.length;
  const long = (pw ?? '').length >= 12;
  const score = Math.max(0, Math.min(4, 4 - issues + (long ? 1 : 0))) as 0 | 1 | 2 | 3 | 4;
  return { score, label: ['خیلی ضعیف', 'ضعیف', 'متوسط', 'خوب', 'قوی'][score] };
}

export const genOtp = () => String(Math.floor(10000 + Math.random() * 90000));
/** کد ۲FA در دمو قطعی است تا تست و نمایش تکرارپذیر بماند */
export const twoFactorCodeFor = (userId: string) => String(100000 + (hash(userId) % 900000));
function hash(s: string) { let h = 0; for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0; return h; }

export interface Attempts { [email: string]: { count: number; lockedUntilMs?: number } }

export function login(users: AuthUser[], email: string, password: string, attempts: Attempts, now = Date.now()): LoginResult {
  const key = email.trim().toLowerCase();
  const a = attempts[key];
  if (a?.lockedUntilMs && a.lockedUntilMs > now) {
    return { ok: false, error: 'به‌دلیل تلاش‌های ناموفق، ورود موقتاً قفل است.', lockedUntilMs: a.lockedUntilMs };
  }
  const user = users.find((u) => u.email.toLowerCase() === key);
  if (!user || !demoPasswordMatches(user, password)) return { ok: false, error: 'ایمیل یا رمز عبور درست نیست.' };
  if (user.active === false) return { ok: false, error: 'این حساب غیرفعال شده است. با پشتیبانی تماس بگیرید.' };
  if (user.twoFactorEnabled) return { ok: true, kind: '2fa', user, code: twoFactorCodeFor(user.id) };
  return { ok: true, kind: 'session', user };
}

export function registerFailure(attempts: Attempts, email: string, now = Date.now()): Attempts {
  const key = email.trim().toLowerCase();
  const cur = attempts[key] ?? { count: 0 };
  const count = cur.count + 1;
  return { ...attempts, [key]: count >= MAX_ATTEMPTS ? { count: 0, lockedUntilMs: now + LOCK_MINUTES * 60000 } : { count } };
}

/* ── پل هویت: نشستِ سرور ↔ دادهٔ محلی ───────────────────────
   ورود از بک‌اند می‌آید ولی بیشتر صفحه‌ها هنوز روی دادهٔ محلی کار
   می‌کنند. شناسهٔ سرور یک UUID است و سازمانش هم ممکن است اصلاً
   برنگردد؛ در دادهٔ محلی اما کاربر «u1» و سازمان «o1» است. نتیجه:
   هر صفحه‌ای که `orgId` نشست را با دادهٔ محلی می‌سنجید خالی می‌ماند —
   بدون خطا، بدون لاگ، فقط «کار نمی‌کند» (همان تلهٔ «جدول خالی =
   قابلیت بی‌اثر»).

   ایمیل تنها کلیدی است که هر دو سو دارند، پس تطبیق با آن انجام
   می‌شود. شناسه‌های سرور در `userId`/`orgId` دست‌نخورده می‌مانند (آواتار
   و پیوست و تیکت با همان‌ها به API می‌روند) و قرینهٔ محلی جدا در
   `localUserId`/`localOrgId` می‌نشیند. قاطی‌کردن این دو فضای شناسه
   بدترین حالت است: نه خطا می‌دهد نه کار می‌کند. */
export function localTwin(email: string, localUsers: Pick<AuthUser, 'id' | 'email' | 'orgId'>[]): Pick<AuthUser, 'id' | 'email' | 'orgId'> | undefined {
  const key = String(email ?? '').trim().toLowerCase();
  if (!key) return undefined;
  return localUsers.find((u) => String(u.email ?? '').trim().toLowerCase() === key);
}

export function buildSession(
  user: AuthUser,
  memberships: Membership[],
  sessionMinutes = SESSION_MINUTES_DEFAULT,
  now = Date.now(),
  localUsers: Pick<AuthUser, 'id' | 'email' | 'orgId'>[] = [],
) {
  const twin = localTwin(user.email, localUsers);
  // نقش از عضویتِ سازمانِ جاری می‌آید، نه از حساب (تصمیم ۳.۵)
  const mine = memberships.filter((m) => m.userId === user.id && m.status === 'active');
  const primary = mine.find((m) => m.orgId === user.orgId) ?? mine[0];
  return {
    userId: user.id,
    localUserId: twin?.id ?? user.id,
    role: (primary?.orgRole ?? user.role) as Role,
    // `?? null` لازم است: سرور ممکن است اصلاً org_id ندهد و undefined
    // در JSON نشست ناپدید می‌شود.
    orgId: primary?.orgId ?? user.orgId ?? null,
    localOrgId: twin?.orgId ?? primary?.orgId ?? user.orgId ?? null,
    name: user.name,
    email: user.email,
    expiresAtMs: now + sessionMinutes * 60000,
    token: `demo.${btoaSafe(user.id)}.${now}`,
  };
}
function btoaSafe(s: string) {
  try { return typeof btoa === 'function' ? btoa(s) : Buffer.from(s).toString('base64'); }
  catch { return s; }
}

/** v8.4.1 — مقصدِ پس از ورود (‎?next=‎) فقط مسیرِ درونِ همین سایت.

    پیش‌تر هر مقداری پذیرفته می‌شد و router.replace نشانیِ کامل را هم باز می‌کند: لینکی مثل
    ‎/login?next=https://نشانی-دیگر‎ کاربر را پس از ورودِ واقعی به سایتی جعلی می‌برد («نشست منقضی شد، دوباره وارد شوید»).
    فقط «/…» پذیرفته می‌شود؛ «//…» و «/\…» (که مرورگر نشانیِ دامنهٔ دیگر می‌خواند) و هر طرح (https:، javascript:) نه. */
export function safeNextPath(raw: string | null | undefined, fallback = '/app/dashboard'): string {
  const v = (raw ?? '').trim();
  if (!v.startsWith('/') || v.startsWith('//') || v.startsWith('/\\')) return fallback;
  if (/[\u0000-\u001f\u007f]/.test(v) || v.includes('\\')) return fallback;
  return v;
}
