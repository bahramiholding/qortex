'use client';
/* سرویس ورود — یک امضا، دو پیاده‌سازی.

   حالت mock: منطق خالصِ lib/auth روی دادهٔ محلی. برای دمو و تست بدون
   بک‌اند لازم است و تست‌های منطقی به آن تکیه دارند.

   حالت api: POST /auth/login روی بک‌اند واقعی.

   چرا یک امضا: صفحهٔ ورود نباید بداند کدام حالت فعال است. تا امروز
   صفحه مستقیم login() محلی را صدا می‌زد، یعنی «ورود» هرگز به بک‌اند
   نمی‌رسید — ریشهٔ گزارشِ «لاگین سوپرادمین کار نمی‌کند».

   قرارداد ۲FA فرق دارد و این تفاوت واقعی است، نه جزئیات پیاده‌سازی:
     • mock کد را خودش می‌سازد و برمی‌گرداند تا در دمو نمایش داده شود.
     • api کد را نمی‌دهد؛ کاربر آن را از اپ authenticator می‌خواند و
       همان درخواست ورود دوباره با totp_code فرستاده می‌شود.
*/
import type { Role } from '@/lib/generated/features';
import { login as mockLogin, twoFactorCodeFor, type AuthUser, type Attempts } from '@/lib/auth';
import { ApiError, DATA_MODE, api, tokens, ensureAccessToken, broadcastLogout } from './client';
import { authApi, type MeResponse } from './endpoints';

export type AuthMode = 'api' | 'mock';
export const authMode: AuthMode = DATA_MODE;

export type SignInResult =
  | { ok: true; kind: 'session'; user: AuthUser }
  /** کد را باید کاربر وارد کند. demoCode فقط در mock مقدار دارد. */
  | { ok: true; kind: '2fa'; user: AuthUser; demoCode?: string }
  /** useRecovery: سرور راز ۲FA را نمی‌خواند (SECRET_KEY عوض شده) — فرم باید «کد بازیابی» بخواهد */
  | { ok: false; error: string; lockedUntilMs?: number; captchaRequired?: boolean; useRecovery?: boolean };

/** پاسخ /auth/me → شکل کاربرِ داخلی سامانه */
function toAuthUser(me: MeResponse): AuthUser {
  return {
    id: me.user_id,
    name: me.full_name || me.email,
    email: me.email,
    role: me.role as Role,
    orgId: me.org_id,
    active: true,
    twoFactorEnabled: me.is_2fa_enabled,
  };
}

/** آیا سرور کد ورود دومرحله‌ای می‌خواهد؟

    v8.3: سرور سرآیند ماشینی X-2FA-Required می‌فرستد و تصمیم با آن است. پیش‌تر فقط متن پیام خوانده
    می‌شد و چون سرور پیام را به زبان کاربر ترجمه می‌کند، در رابط انگلیسی («A two-factor authentication
    code is required») تشخیص نمی‌داد و کاربرِ دارای ۲FA هرگز فرم کد را نمی‌دید. متن فقط پشتیبانِ سرور قدیمی است. */
export const TWO_FA_HEADER = 'X-2FA-Required';
export function needsTotp(err: ApiError): boolean {
  if (typeof err.header === 'function' && err.header(TWO_FA_HEADER) === '1') return true;
  const text = String(err.detail ?? err.message);
  return /totp|دومرحله|دو مرحله|2fa|two-factor|کد ورود|authenticator/i.test(text);
}

export interface SignInOptions {
  /** فقط mock — برای قفل تدریجیِ محلی */
  users?: AuthUser[];
  attempts?: Attempts;
  /** کد ۲FA، اگر کاربر قبلاً خواسته شده باشد */
  totpCode?: string;
  /** کد بازیابی یک‌بارمصرف به‌جای کد اپ (فقط حالت api) — وقتی گوشی گم شده یا راز روی سرور خوانده نمی‌شود */
  recoveryCode?: string;
  /** پاسخ سؤال امنیتی — سرور پس از چند تلاش ناموفق آن را می‌خواهد (۴۲۸) */
  captcha?: { token: string; answer: string } | null;
}

export async function signIn(
  email: string,
  password: string,
  opts: SignInOptions = {},
): Promise<SignInResult> {
  if (authMode === 'mock') {
    const res = mockLogin(opts.users ?? [], email, password, opts.attempts ?? {});
    if (!res.ok) return res;
    if (res.kind === '2fa') {
      // اگر کد را همین حالا داریم، همین‌جا بسنج
      if (opts.totpCode) {
        return opts.totpCode.trim() === twoFactorCodeFor(res.user.id)
          ? { ok: true, kind: 'session', user: res.user }
          : { ok: false, error: 'کد واردشده درست نیست.' };
      }
      return { ok: true, kind: '2fa', user: res.user, demoCode: res.code };
    }
    return { ok: true, kind: 'session', user: res.user };
  }

  try {
    const tok = await authApi.login(email.trim(), password, opts.totpCode, opts.captcha ?? undefined, opts.recoveryCode);
    tokens.set(tok.access_token, tok.refresh_token);
    const me = await authApi.me();
    return { ok: true, kind: 'session', user: toAuthUser(me) };
  } catch (e) {
    return signInError(e as ApiError, email, opts);
  }
}

/** نگاشت خطای ورود — مشترک بین ورود با ایمیل و ورود با پیامک */
function signInError(err: ApiError, who: string, opts: SignInOptions): SignInResult {
  if (err.status === 428) {
    return { ok: false, error: err.message, captchaRequired: true };
  }
  /* ۴۰۹ در ورود فقط یعنی «راز ۲FA روی سرور تأیید نمی‌شود» — فرم به کد بازیابی می‌رود (مستقل از زبان پیام) */
  if (err.status === 409) {
    return { ok: false, error: err.message, useRecovery: true };
  }
  /* سرور برای «کد ۲FA لازم است» ۴۰۰ با سرآیند X-2FA-Required می‌دهد (apps/api/app/routers/auth.py). */
  if ((err.status === 400 || err.status === 401) && needsTotp(err) && !opts.totpCode && !opts.recoveryCode) {
    /* هویت کاربر را هنوز نداریم — تا وقتی کد درست نیامده، توکنی صادر نشده. نگهدارنده فقط ایمیل
       یا شماره دارد؛ مرحلهٔ دوم همان درخواست را با کد اپ دوباره می‌فرستد. */
    return {
      ok: true,
      kind: '2fa',
      user: { id: '', name: who, email: who.includes('@') ? who : '', role: 'viewer' as Role, orgId: null },
    };
  }
  if (err.status === 429) {
    // پیام سرور مدت قفل یا «کد تازه بگیرید» را می‌گوید
    return { ok: false, error: typeof err.detail === 'string' && err.detail ? err.detail : 'تلاش‌های ناموفق زیاد بود. چند دقیقه صبر کنید.' };
  }
  if (err.isOffline) {
    return { ok: false, error: 'ارتباط با سرور برقرار نشد. اتصال شبکه را بررسی کنید.' };
  }
  return { ok: false, error: err.message || 'ایمیل یا رمز عبور درست نیست.' };
}

/* ── پیامک (v8.3) ─────────────────────────────────────────
   سرور کد شش‌رقمی را فقط پیامک می‌کند و هرگز در پاسخ نمی‌دهد. */

export interface AuthMethods {
  /** بازیابی رمز با ایمیل */
  email: boolean;
  /** بازیابی رمز با پیامک */
  sms: boolean;
  /** ورود با کد پیامکی */
  smsLogin: boolean;
  /** ثبت‌نام کد پیامکی می‌خواهد */
  registerOtp: boolean;
}

export async function authMethods(): Promise<AuthMethods> {
  if (authMode === 'mock') return { email: false, sms: false, smsLogin: true, registerOtp: false };
  try {
    const m = await api.get<Record<string, unknown>>('/auth/reset-methods', undefined, { anonymous: true });
    return { email: m.email === true, sms: m.sms === true, smsLogin: m.sms_login === true, registerOtp: m.register_otp === true };
  } catch {
    return { email: false, sms: false, smsLogin: false, registerOtp: false };
  }
}

/** phone_change: تأیید شمارهٔ تازه در پروفایل — کاربر باید وارد شده باشد (v8.3.1) */
export type SmsPurpose = 'register' | 'login' | 'password_reset' | 'phone_change';
export type SmsResult = { ok: true; message: string } | { ok: false; error: string; captchaRequired?: boolean };

/** درخواست کد پیامکی. ثبت‌نام: ایمیل هم فرستاده می‌شود تا سرور تکراری‌بودنش را پیش از خرج‌کردن پیامک بسنجد. */
export async function requestSmsCode(
  phone: string, purpose: SmsPurpose, captcha: { token: string; answer: string } | null, email?: string,
): Promise<SmsResult> {
  try {
    const r = await api.post<{ message?: string }>('/licensing/auth/sms/request-otp', {
      phone, purpose, ...(email ? { email: email.trim().toLowerCase() } : {}),
      captcha_token: captcha?.token ?? null, captcha_answer: captcha?.answer ?? null,
    }, { anonymous: purpose !== 'phone_change' });
    return { ok: true, message: r?.message || 'کد تأیید پیامک شد.' };
  } catch (e) {
    const err = e as ApiError;
    if (err.status === 428) return { ok: false, error: err.message, captchaRequired: true };
    if (err.status === 429) return { ok: false, error: err.message || 'درخواست زیاد بود؛ چند دقیقه بعد دوباره تلاش کنید.' };
    if (err.isOffline) return { ok: false, error: 'ارتباط با سرور برقرار نشد. اتصال شبکه را بررسی کنید.' };
    return { ok: false, error: err.message };
  }
}

/** تأیید کد ثبت‌نام/بازیابی → تیکت یک‌بارمصرف (۱۵ دقیقه) */
export async function verifySmsCode(
  phone: string, purpose: Exclude<SmsPurpose, 'login'>, code: string,
): Promise<{ ok: true; ticket: string } | { ok: false; error: string }> {
  try {
    const r = await api.post<{ verification_ticket: string }>('/licensing/auth/sms/verify-otp',
      { phone, purpose, code }, { anonymous: true });
    return { ok: true, ticket: r.verification_ticket };
  } catch (e) {
    const err = e as ApiError;
    return { ok: false, error: err.isOffline ? 'ارتباط با سرور برقرار نشد. اتصال شبکه را بررسی کنید.' : err.message };
  }
}

/** ورود با کد پیامکی. اگر حساب ۲FA دارد، نتیجه kind='2fa' است و همین تابع با totpCode/recoveryCode دوباره صدا زده می‌شود. */
export async function signInWithSms(
  phone: string, code: string, opts: Pick<SignInOptions, 'totpCode' | 'recoveryCode'> = {},
): Promise<SignInResult> {
  try {
    const tok = await api.post<{ access_token: string; refresh_token: string }>('/licensing/auth/sms/login', {
      phone, code, totp_code: opts.totpCode || null, recovery_code: opts.recoveryCode || null,
    }, { anonymous: true });
    tokens.set(tok.access_token, tok.refresh_token);
    return { ok: true, kind: 'session', user: toAuthUser(await authApi.me()) };
  } catch (e) {
    return signInError(e as ApiError, phone, opts);
  }
}

/** کاربر جاری را دوباره از سرور می‌خواند (مثلاً پس از ساخت سازمان که نقش و سازمان عوض می‌شود). */
export async function refreshCurrentUser(): Promise<AuthUser | null> {
  if (authMode === 'mock') return null;
  try { return toAuthUser(await authApi.me()); } catch { return null; }
}

/** خروج — در حالت api توکن‌ها هم باید پاک شوند، وگرنه نشستِ بعدی
    با توکن کاربر قبلی بالا می‌آید. */
export async function signOut(): Promise<void> {
  if (authMode === 'api') {
    try { await authApi.logout(); } finally {
      tokens.clear();
      broadcastLogout();   // تب‌های دیگر هم بیرون بروند (توکن در حافظهٔ هر تب است، نه localStorage مشترک)
    }
  }
}

/** آیا نشست ذخیره‌شده هنوز روی سرور معتبر است؟

    در حالت api، نشستِ localStorage به‌تنهایی معنا ندارد: ممکن است
    توکن منقضی شده یا کاربر روی سرور غیرفعال شده باشد. */
export async function verifySession(): Promise<AuthUser | null> {
  if (authMode === 'mock') return null;   // در mock نشست محلی مرجع است
  // توکن در حافظه است و پس از بارگذاری دوباره خالی؛ یک بار با کوکی HttpOnly تازه می‌شود
  if (!(await ensureAccessToken())) return null;
  try {
    return toAuthUser(await authApi.me());
  } catch {
    return null;
  }
}

/* ── ثبت‌نام ─────────────────────────────────────────────
   همان تلهٔ ورود، یک قدم عقب‌تر: صفحهٔ ثبت‌نام کاربر را در
   localStorage می‌ساخت، ولی ورود از بک‌اند می‌پرسید. کاربر ثبت‌نام
   می‌کرد، پیام موفقیت می‌دید، و بعد ورودش «ایمیل یا رمز درست نیست»
   می‌گرفت — چون آن کاربر هرگز در دیتابیس ساخته نشده بود. */

export interface SignUpInput {
  fullName: string;
  email: string;
  password: string;
  mobile?: string;
  refCode?: string;
  /** پذیرش «قوانین و مقررات». بک‌اند بدون این ثبت‌نام را ۴۲۲ می‌کند. */
  acceptedTerms: boolean;
  /** سؤال امنیتی — ثبت‌نام بدون آن ۴۲۸ می‌گیرد */
  captcha?: { token: string; answer: string } | null;
  /** نسخهٔ قوانینی که کاربر دید — سرور همان را به‌عنوان پذیرش ثبت می‌کند */
  termsVersion?: string | null;
  /** v8.3: تیکت تأیید موبایل (کد پیامکی) — با سرویس پیامکِ فعال، سرور بدون آن ثبت‌نام نمی‌کند */
  verificationTicket?: string | null;
}

export type SignUpResult =
  /** بک‌اند مستقیم توکن می‌دهد، پس کاربر بدون ورود دوباره داخل است */
  | { ok: true; user: AuthUser }
  | { ok: false; error: string; fieldErrors?: Record<string, string>; captchaRequired?: boolean; phoneOtpRequired?: boolean };

export async function signUp(input: SignUpInput): Promise<SignUpResult> {
  const email = input.email.trim().toLowerCase();

  if (authMode === 'mock') {
    // در حالت mock صفحه خودش در دادهٔ محلی می‌نویسد؛ اینجا فقط تأیید می‌کنیم
    return { ok: true, user: {
      id: '', name: input.fullName, email, role: 'org_admin' as Role, orgId: null,
    } };
  }

  try {
    const res = await api.post<{ access_token: string; refresh_token: string }>(
      '/user-mgmt/register',
      {
        email,
        password: input.password,
        full_name: input.fullName.trim(),
        mobile_number: input.mobile?.trim() || null,
        ref_code: input.refCode || null,
        accepted_terms: input.acceptedTerms === true,
        terms_version: input.termsVersion || null,
        captcha_token: input.captcha?.token ?? null,
        captcha_answer: input.captcha?.answer ?? null,
        verification_ticket: input.verificationTicket || null,
      },
      { anonymous: true },
    );
    // بک‌اند توکن می‌دهد — کاربر همین‌جا وارد است
    tokens.set(res.access_token, res.refresh_token);
    const me = await authApi.me();
    return { ok: true, user: toAuthUser(me) };
  } catch (e) {
    const err = e as ApiError;
    if (err.status === 409) {
      return { ok: false, error: typeof err.detail === 'string' && err.detail ? err.detail : 'این ایمیل قبلاً ثبت شده است.' };
    }
    if (err.status === 428) {
      return { ok: false, error: err.message, captchaRequired: true };
    }
    if (err.header('X-Phone-OTP-Required') === '1') {
      return { ok: false, error: err.message, phoneOtpRequired: true };
    }
    if (err.isOffline) {
      return { ok: false, error: 'ارتباط با سرور برقرار نشد. اتصال شبکه را بررسی کنید.' };
    }
    return { ok: false, error: err.message, fieldErrors: err.fieldErrors };
  }
}
