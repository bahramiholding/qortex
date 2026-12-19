'use client';
/* ورود — ماشین حالت: login → (twofa) → داشبورد، و مسیرهای otp/reset.
   همان جریان دمو، ولی با مسیر واقعی و بدون رفرش کامل صفحه.

   v8.3 — «ورود با پیامک» در سامانهٔ واقعی (حالت api):
     شماره + سؤال امنیتی → سرور کد شش‌رقمی را پیامک می‌کند (/licensing/auth/sms/request-otp, purpose=login)
     → کد → /licensing/auth/sms/login. اگر حساب ورود دومرحله‌ای دارد، همان فرم کد اپ می‌آید و درخواست با
     همان شماره و کد پیامکی دوباره می‌رود. پیش‌تر این دکمه فقط در دمو بود و کد را روی صفحه نشان می‌داد. */
import { T } from '@/components/ui/T';
import { Suspense, useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { Button, Card, Field, Input, Note } from '@/components/ui';
/* کورتکس پلاس — در حالت api دامنه شناسهٔ سرور است، نه «قرینهٔ محلی» دادهٔ نمونه (workspace-sync.ts) */
import { syncIsLive } from '@/lib/api/workspace-sync';
import { useAppStore } from '@/lib/store/app-store';
import { buildSession, genOtp, normalizeIranMobile, normalizeOtp, registerFailure, safeNextPath, type AuthUser } from '@/lib/auth';
import {
  authMethods, authMode, requestSmsCode, signIn, signInWithSms, type AuthMethods, type SignInResult,
} from '@/lib/api/auth-service';
import { toFaDigits } from '@/lib/format';
import { Captcha, type CaptchaValue } from '@/components/auth/Captcha';

type View = 'login' | 'twofa' | 'otp';

/* میانبرهای «ورود سریع دمو» برداشته شدند: رمز پنج حساب را روی صفحهٔ
   ورود چاپ می‌کردند. هر نقش با ایمیل و رمز خودش وارد می‌شود، مثل
   سامانهٔ واقعی. حساب‌ها با apps/api/app/tools/seed_dev.py ساخته
   می‌شوند و در README ثبت‌اند، نه در رابط کاربری. */

const MOBILE_ERROR = 'شمارهٔ موبایل معتبر نیست (نمونه: ۰۹۱۲۱۲۳۴۵۶۷).';

function LoginInner() {
  const router = useRouter();
  const params = useSearchParams();
  // v8.4.1: فقط مسیرِ درونِ همین سایت (پیش‌تر ‎?next=https://…‎ پس از ورود کاربر را به سایت دیگری می‌برد)
  const next = safeNextPath(params.get('next'));

  const hydrated = useAppStore((s) => s.hydrated);
  const db = useAppStore((s) => s.db);
  const session = useAppStore((s) => s.session);
  const setSession = useAppStore((s) => s.setSession);
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);

  const [view, setView] = useState<View>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [code, setCode] = useState('');
  /* ورود با کد بازیابی به‌جای کد اپ — اگر گوشی گم شده یا سرور راز ۲FA را نمی‌خواند (حالت api) */
  const [useRecovery, setUseRecovery] = useState(false);
  const [mobile, setMobile] = useState('');
  const [otp, setOtp] = useState('');
  const [pending, setPending] = useState<AuthUser | null>(null);
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');
  const [busy, setBusy] = useState(false);
  /* سرور پس از ۳ ورود ناموفق برای یک حساب، سؤال امنیتی می‌خواهد (۴۲۸) */
  const [needCaptcha, setNeedCaptcha] = useState(false);
  const [captcha, setCaptcha] = useState<CaptchaValue | null>(null);
  const [captchaNonce, setCaptchaNonce] = useState(0);

  /* ورود با پیامک در حالت api */
  const [methods, setMethods] = useState<AuthMethods | null>(null);
  const [smsCaptcha, setSmsCaptcha] = useState<CaptchaValue | null>(null);
  const [smsNonce, setSmsNonce] = useState(0);
  const [smsSent, setSmsSent] = useState(false);
  /** شماره و کد پیامکیِ تأییدشده، تا مرحلهٔ ۲FA همان را دوباره بفرستد */
  const [smsPending, setSmsPending] = useState<{ phone: string; code: string } | null>(null);

  useEffect(() => { if (hydrated && session) router.replace(next); }, [hydrated, session, router, next]);
  useEffect(() => { void authMethods().then(setMethods); }, []);

  const smsLoginAvailable = authMode === 'mock' || methods?.smsLogin === true;

  const finish = (user: AuthUser) => {
    const s = buildSession(user, syncIsLive ? [] : db.memberships ?? [], db.sessionMinutes ?? 60, Date.now(), syncIsLive ? [] : db.users ?? []);
    setSession(s);
    commit((d) => { d.loginAttempts = { ...(d.loginAttempts ?? {}) , [user.email.toLowerCase()]: { count: 0 } }; });
    toast(`خوش آمدید، ${user.name}`, 'success');
    router.replace(next);
  };

  const goView = (v: View) => {
    setView(v); setError(''); setInfo(''); setCode(''); setUseRecovery(false);
    if (v !== 'twofa') { setSmsPending(null); setPending(null); }
  };

  /* ورود از سرویس مشترک می‌آید، نه منطق محلی.

     قبلاً همین‌جا مستقیم login() محلی صدا زده می‌شد — یعنی «ورود» هرگز
     به بک‌اند نمی‌رسید، حتی وقتی NEXT_PUBLIC_DATA_MODE=api بود. ریشهٔ
     گزارشِ «لاگین سوپرادمین کار نمی‌کند» همین بود. */
  const submitLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(''); setBusy(true);
    try {
      const res = await signIn(email, password, {
        users: db.users ?? [],
        attempts: db.loginAttempts ?? {},
        captcha: needCaptcha ? captcha : null,
      });
      if (!res.ok) {
        setError(res.error);
        // هر توکن کپچا یک‌بارمصرف است؛ پس از هر شکست سؤال تازه
        if (res.captchaRequired || needCaptcha) { setNeedCaptcha(true); setCaptchaNonce((n) => n + 1); }
        // شمارندهٔ محلی فقط در حالت mock معنا دارد؛ در api خودِ سرور
        // قفل تدریجی را اعمال می‌کند و ۴۲۹ می‌دهد.
        if (authMode === 'mock') {
          commit((d) => { d.loginAttempts = registerFailure(d.loginAttempts ?? {}, email); });
        }
        return;
      }
      if (res.kind === '2fa') {
        setPending(res.user); setSmsPending(null); setView('twofa');
        toast(
          res.demoCode
            ? `کد ورود دومرحله‌ای: ${toFaDigits(res.demoCode)}`
            : 'کد دومرحله‌ای را از اپ authenticator وارد کنید.',
          'info',
        );
        return;
      }
      finish(res.user);
    } finally {
      setBusy(false);
    }
  };

  const submitTwoFa = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pending) return;
    setError(''); setBusy(true);
    try {
      /* مرحلهٔ دوم همان ورود است با کد. در حالت api توکنی هنوز صادر
         نشده، پس ایمیل و رمز (یا شماره و کد پیامکی) دوباره فرستاده
         می‌شوند — بک‌اند این را یک درخواست کامل می‌بیند. */
      // v8.3.12: کد اپ با ارقام فارسی (صفحه‌کلید گوشی) هم پذیرفته می‌شود
      const second = useRecovery ? { recoveryCode: code.trim() } : { totpCode: normalizeOtp(code) || code.trim() };
      const res: SignInResult = smsPending
        ? await signInWithSms(smsPending.phone, smsPending.code, second)
        : await signIn(pending.email || email, password, {
          users: db.users ?? [],
          attempts: db.loginAttempts ?? {},
          ...second,
        });
      if (!res.ok) {
        setError(res.error);
        if (res.useRecovery) { setUseRecovery(true); setCode(''); }
        return;
      }
      if (res.kind === '2fa') { setError('کد واردشده درست نیست.'); return; }
      finish(res.user);
    } finally {
      setBusy(false);
    }
  };

  /* ── ورود با پیامک ─────────────────────────────────────── */
  const sendOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(''); setInfo('');
    const phone = normalizeIranMobile(mobile);
    if (!phone) { setError(MOBILE_ERROR); return; }

    if (authMode === 'mock') {   // دمو: کد روی صفحه (این حالت در تصویر تولید ساخته نمی‌شود — apps/panel/Dockerfile)
      const user = (db.users ?? []).find((u: AuthUser) => normalizeIranMobile(u.mobile ?? '') === phone);
      if (!user) { setError('کاربری با این شماره ثبت نشده است.'); return; }
      const c = genOtp();
      commit((d) => { d.otpChallenges = { ...(d.otpChallenges ?? {}), [phone]: { code: c, expiresAtMs: Date.now() + 120000 } }; });
      setPending(user); setSmsSent(true);
      toast(`کد یک‌بارمصرف: ${toFaDigits(c)}`, 'info');
      return;
    }

    if (!smsCaptcha) { setError('پاسخ سؤال امنیتی را وارد کنید.'); return; }
    setBusy(true);
    try {
      const r = await requestSmsCode(phone, 'login', smsCaptcha);
      setSmsNonce((n) => n + 1);   // توکن کپچا یک‌بارمصرف است
      if (!r.ok) { setError(r.error); return; }
      setMobile(phone); setOtp(''); setSmsSent(true); setInfo(r.message);
    } finally {
      setBusy(false);
    }
  };

  const verifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    const phone = normalizeIranMobile(mobile);

    if (authMode === 'mock') {
      const ch = db.otpChallenges?.[phone];
      if (!ch || ch.expiresAtMs < Date.now()) { setError('کد منقضی شده — دوباره درخواست بدهید.'); return; }
      if (ch.code !== otp.trim()) { setError('کد واردشده درست نیست.'); return; }
      if (pending) finish(pending);
      return;
    }

    const c = normalizeOtp(otp);
    if (!c) { setError('کد شش‌رقمیِ پیامک را وارد کنید.'); return; }
    setBusy(true);
    try {
      const res = await signInWithSms(phone, c);
      if (!res.ok) { setError(res.error); return; }
      if (res.kind === '2fa') {
        setSmsPending({ phone, code: c }); setPending(res.user); setCode(''); setView('twofa');
        toast('کد دومرحله‌ای را از اپ authenticator وارد کنید.', 'info');
        return;
      }
      finish(res.user);
    } finally {
      setBusy(false);
    }
  };

  const resendOtp = () => { setSmsSent(false); setOtp(''); setError(''); setInfo(''); setSmsNonce((n) => n + 1); };

  if (!hydrated) return <Card className="w-full max-w-md"><div className="skeleton" style={{ height: 220 }} /></Card>;

  return (
    <Card className="w-full max-w-md animate-in">
      <div className="text-center mb-4">
        {/* لوگوی واقعی — قبلاً آیکون sparkles در کادر گرادیانی بود،
            یعنی صفحهٔ ورود هیچ نشانی از برند نداشت. */}
        <img src="/icons/icon-256.png" alt="Qortex" width={56} height={56}
          className="mb-2" style={{ width: 56, height: 56, objectFit: 'contain', display: 'inline-block' }} />
        <h1 className="text-xl font-extrabold">
          {view === 'login' ? 'ورود به کورتکس پلاس' : view === 'twofa' ? 'تأیید دومرحله‌ای' : 'ورود با پیامک'}
        </h1>
        <p className="text-sm text-muted">
          {view === 'login' ? 'طرح تجاری و بودجهٔ سالانه در یک کنسول'
            : view === 'twofa' ? (authMode === 'mock' ? `کد ۶ رقمی برای ${pending?.email} فرستاده شد` : 'کد ۶ رقمی اپ Authenticator را وارد کنید')
            : 'کد یک‌بارمصرف به شمارهٔ شما پیامک می‌شود'}
        </p>
      </div>

      {error && <div className="mb-3"><Note tone="danger"><span data-testid="login-error">{error}</span></Note></div>}
      {info && !error && <div className="mb-3"><Note tone="success"><span data-testid="login-info">{info}</span></Note></div>}

      {view === 'login' && (
        <form onSubmit={submitLogin} className="grid gap-2">
          <Field label="ایمیل">
            <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" autoComplete="username" required ltr />
          </Field>
          <Field label="رمز عبور">
            <Input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required ltr />
          </Field>
          {needCaptcha && <Captcha nonce={captchaNonce} onChange={setCaptcha} />}
          <Button type="submit" variant="primary" icon="check" loading={busy} className="w-full mt-1"><T>ورود</T></Button>
          <div className="flex items-center justify-between text-sm mt-1">
            {/* v8.3: در سامانهٔ واقعی هم هست، وقتی سرویس پیامکِ فعال روی سرور تنظیم شده باشد */}
            {smsLoginAvailable
              ? <button type="button" className="btn btn-ghost btn-sm" data-testid="sms-login"
                  onClick={() => { goView('otp'); setSmsSent(false); }}><T>ورود با پیامک</T></button>
              : <span />}
            <Link href="/reset" className="btn btn-ghost btn-sm"><T>رمز را فراموش کردم</T></Link>
          </div>
          <p className="text-xs text-muted text-center mt-1">
            حساب ندارید؟ <Link href="/register" className="text-accent font-semibold"><T>ثبت‌نام</T></Link>
          </p>
        </form>
      )}

      {view === 'twofa' && (
        <form onSubmit={submitTwoFa} className="grid gap-2">
          {useRecovery ? (
            <Field label="کد بازیابی" hint="یکی از ده کدی که هنگام فعال‌سازی ورود دومرحله‌ای ذخیره کردید (مثل ABCDE-FGH23). هر کد فقط یک بار کار می‌کند.">
              <Input value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} maxLength={11} required ltr autoFocus
                data-testid="recovery-code-input" autoComplete="one-time-code" />
            </Field>
          ) : (
            <Field label="کد ۶ رقمی" hint={authMode === 'mock' ? 'در دمو کد در پیام بالا نشان داده شد' : 'کد را از اپ Authenticator بخوانید'}>
              <Input value={code} onChange={(e) => setCode(e.target.value)} inputMode="numeric" maxLength={6} required ltr autoFocus
                data-testid="totp-input" />
            </Field>
          )}
          <Button type="submit" variant="primary" icon="check" loading={busy} className="w-full"><T>تأیید و ورود</T></Button>
          {authMode !== 'mock' && (
            <button type="button" className="btn btn-ghost btn-sm" data-testid="toggle-recovery"
              onClick={() => { setUseRecovery((v) => !v); setCode(''); setError(''); }}>
              <T>{useRecovery ? 'ورود با کد اپ Authenticator' : 'به گوشی دسترسی ندارم — ورود با کد بازیابی'}</T>
            </button>
          )}
          <Button type="button" variant="ghost" onClick={() => goView('login')}><T>بازگشت</T></Button>
        </form>
      )}

      {view === 'otp' && (
        <form onSubmit={smsSent ? verifyOtp : sendOtp} className="grid gap-2">
          <Field label="شمارهٔ موبایل" hint="مثال: ۰۹۱۲۱۲۳۴۵۶۷">
            <Input value={mobile} onChange={(e) => { setMobile(e.target.value); if (smsSent) resendOtp(); setPending(null); }}
              inputMode="tel" maxLength={14} required ltr autoComplete="tel" data-testid="sms-phone" />
          </Field>
          {!smsSent && authMode === 'api' && <Captcha nonce={smsNonce} onChange={setSmsCaptcha} />}
          {smsSent && (
            <Field label="کد پیامک‌شده">
              <Input value={otp} onChange={(e) => setOtp(e.target.value)} inputMode="numeric"
                maxLength={authMode === 'mock' ? 5 : 6} required ltr autoFocus autoComplete="one-time-code" data-testid="sms-code" />
            </Field>
          )}
          <Button type="submit" variant="primary" icon={smsSent ? 'check' : 'send'} loading={busy} className="w-full" data-testid="sms-submit">
            {smsSent ? 'تأیید و ورود' : 'ارسال کد'}
          </Button>
          {smsSent && authMode === 'api' && (
            <button type="button" className="btn btn-ghost btn-sm" onClick={resendOtp} data-testid="sms-resend"><T>کد نرسید؟ ارسال دوباره</T></button>
          )}
          <Button type="button" variant="ghost" onClick={() => goView('login')}><T>ورود با ایمیل</T></Button>
        </form>
      )}
    </Card>
  );
}

export default function LoginPage() {
  return <Suspense fallback={<Card className="w-full max-w-md"><div className="skeleton" style={{ height: 220 }} /></Card>}><LoginInner /></Suspense>;
}
