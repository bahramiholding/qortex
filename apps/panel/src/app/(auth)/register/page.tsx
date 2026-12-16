'use client';
import { localEntitlement } from '@/lib/api/local-entitlement';
import { sha256Hex } from '@/lib/sha256';
import { T } from '@/components/ui/T';
import { Suspense, useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { Button, Card, Field, Input, Note } from '@/components/ui';
/* کورتکس پلاس — در حالت api دامنه شناسهٔ سرور است، نه «قرینهٔ محلی» دادهٔ نمونه (workspace-sync.ts) */
import { syncIsLive } from '@/lib/api/workspace-sync';
import { useAppStore } from '@/lib/store/app-store';
import { buildSession, isValidEmail, normalizeIranMobile, normalizeOtp, passwordIssues, passwordStrength } from '@/lib/auth';
import { authMethods, authMode, requestSmsCode, signUp, verifySmsCode } from '@/lib/api/auth-service';
import { toFaDigits } from '@/lib/format';
import { Captcha, type CaptchaValue } from '@/components/auth/Captcha';
import { fetchCurrentTerms } from '@/lib/api/terms-service';
import { JoinInviteCard } from '@/components/org/JoinInviteCard';

function RegisterInner() {
  const router = useRouter();
  /* بند ۱۶٫۲ — کد لینک دعوت از نشانی می‌آید.

     بدون این، لینک دعوتی که مدیر سازمان می‌سازد به هیچ‌جا وصل نبود:
     کاربر ثبت‌نام می‌کرد و *بدون سازمان* وارد می‌شد. سرور از قبل
     `ref_code` را می‌پذیرفت و عضویت و دپارتمان را می‌ساخت؛ فقط این
     صفحه هرگز نمی‌فرستادش. */
  const params = useSearchParams();
  const refCode = (params.get('ref') ?? '').trim();
  const commit = useAppStore((s) => s.commit);
  const setSession = useAppStore((s) => s.setSession);
  const db = useAppStore((s) => s.db);
  const toast = useAppStore((s) => s.toast);
  const session = useAppStore((s) => s.session);
  const [f, setF] = useState({ name: '', email: '', mobile: '', password: '' });
  /* پذیرش قوانین — عمداً حالتی جدا از فیلدهای متنی.
     بک‌اند هم بدون آن ثبت‌نام را ۴۲۲ می‌کند؛ این تیک راحتیِ کاربر است،
     نه دروازهٔ امنیتی. دروازه سمت سرور است. */
  const [terms, setTerms] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [captcha, setCaptcha] = useState<CaptchaValue | null>(null);
  const [captchaNonce, setCaptchaNonce] = useState(0);
  /* v8.3 — تأیید موبایل با کد پیامکی. سرور وقتی سرویس پیامکِ فعال دارد ثبت‌نام بی‌کد را رد می‌کند
     (register_otp در /auth/reset-methods). مرحلهٔ «form» → کد پیامک می‌شود → مرحلهٔ «code» → ساخت حساب. */
  const [otpRequired, setOtpRequired] = useState(false);
  const [step, setStep] = useState<'form' | 'code'>('form');
  const [smsCode, setSmsCode] = useState('');
  const [info, setInfo] = useState('');
  useEffect(() => {
    if (authMode === 'api') void authMethods().then((m) => setOtpRequired(m.registerOtp));
  }, []);
  const issues = passwordIssues(f.password);
  const strength = passwordStrength(f.password);

  /* ثبت‌نام باید همان‌جایی بنویسد که ورود می‌خواند.

     قبلاً کاربر را فقط در localStorage می‌ساخت، در حالی که ورود از
     بک‌اند می‌پرسد. نتیجه: کاربر ثبت‌نام می‌کرد، پیام موفقیت می‌دید،
     و بعد ورودش «ایمیل یا رمز درست نیست» می‌گرفت — چون آن حساب هرگز
     در دیتابیس ساخته نشده بود. */
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!f.name.trim()) return setError('نام و نام خانوادگی لازم است.');
    // همان قاعدهٔ سرور (RegisterRequest.full_name: ۲ تا ۱۰۰ نویسه) — پیش‌تر نام یک‌حرفی پس از مصرف کد پیامکی رد می‌شد
    if (f.name.trim().length < 2) return setError('نام و نام خانوادگی دست‌کم ۲ نویسه است.');
    if (!isValidEmail(f.email)) return setError('ایمیل معتبر نیست.');
    const mobile = normalizeIranMobile(f.mobile);   // «۰۹۱۲…»، «+98912…» هم درست‌اند
    if (!mobile) return setError('شمارهٔ موبایل معتبر نیست (نمونه: ۰۹۱۲۱۲۳۴۵۶۷).');
    if (issues.length) return setError(`رمز عبور: ${issues.join('، ')}`);
    if (!terms) return setError('برای ثبت‌نام باید «قوانین و مقررات» را بپذیرید.');
    if (authMode === 'api' && !captcha) return setError('پاسخ سؤال امنیتی را وارد کنید.');

    setBusy(true);
    try {
      if (authMode === 'mock') {
        if ((db.users ?? []).some((u: any) => u.email.toLowerCase() === f.email.toLowerCase())) {
          return setError('این ایمیل قبلاً ثبت شده است.');
        }
        /* هم‌رفتار با سرور: کاربر تازه «ناظر» و بی‌سازمان است مگر با لینک دعوتِ
           فعال بیاید؛ آن‌وقت با نقش و دپارتمانِ لینک عضو همان سازمان می‌شود.
           (قبلاً «مدیر سازمان» بی‌سازمان می‌شد و دادهٔ نمایشیِ سازمان دیگری را می‌دید.) */
        const link = refCode
          ? (db.referralLinks ?? []).find((l: any) => (l.code ?? l.token) === refCode && l.isActive !== false
              && (l.maxUses == null || (l.uses ?? 0) < l.maxUses))
          : undefined;
        if (refCode && !link) return setError('لینک دعوت معتبر نیست یا ظرفیتش پر شده است.');
        if (link) {
          const e = localEntitlement(db, link.orgId, 'viewer');
          if (!e.active || (e.seatsLeft ?? 0) <= 0) return setError('ظرفیت این سازمان برای عضو تازه تکمیل است؛ با مدیر سازمان هماهنگ کنید.');
        }
        commit((d) => {
          const n = (d.userIdCounter ?? 100005) + 1;
          d.userIdCounter = n;
          const id = `u${Date.now()}`;
          const orgRole = link?.defaultOrgRole === 'org_admin' ? 'org_admin' : 'viewer';  // مثل سرور: نقش حساب جز برای مدیر سازمان «ناظر» می‌ماند
          d.users = [...(d.users ?? []), {
            id, displayId: `QX-${n}`, name: f.name.trim(), email: f.email.trim(),
            mobile, passwordHash: sha256Hex(f.password), role: orgRole, orgId: link?.orgId ?? null,
            departmentId: link?.defaultDepartmentId ?? null,
            active: true, twoFactorEnabled: false, ticket: { enabled: true, roleId: null, categoryIds: [] },
          }];
          if (link) {
            d.memberships = [...(d.memberships ?? []), {
              id: `mb${Date.now()}`, userId: id, orgId: link.orgId, orgRole, status: 'active',
              joinedAtISO: new Date().toISOString().slice(0, 10),
            }];
            d.referralLinks = (d.referralLinks ?? []).map((l: any) => (l.id === link.id ? { ...l, uses: (l.uses ?? 0) + 1 } : l));
          }
        });
        toast('ثبت‌نام انجام شد — حالا وارد شوید.', 'success');
        router.push('/login');
        return;
      }

      if (otpRequired) {
        // مرحلهٔ اول: کد به همین موبایل پیامک می‌شود. v8.3.9: تکراری‌بودن ایمیل/شماره فقط در گام آخر (با تیکت) گفته می‌شود
        const r = await requestSmsCode(mobile, 'register', captcha, f.email);
        setCaptchaNonce((n) => n + 1);  // توکن کپچا یک‌بارمصرف است
        if (!r.ok) return setError(r.error);
        setF((x) => ({ ...x, mobile }));
        setSmsCode(''); setInfo(r.message); setStep('code');
        return;
      }
      await createAccount(mobile, null);
    } finally {
      setBusy(false);
    }
  };

  /** ساخت حساب روی سرور — با تیکت تأیید موبایل (مرحلهٔ کد) یا با کپچا (وقتی سرور کد نمی‌خواهد) */
  const createAccount = async (mobile: string, ticket: string | null) => {
    const res = await signUp({
      fullName: f.name, email: f.email, password: f.password, mobile,
      acceptedTerms: terms, refCode, captcha: ticket ? null : captcha, verificationTicket: ticket,
      // نسخهٔ قوانین از CMS سرور (همان متنی که در /legal/terms دیده می‌شود)، نه seed فرانت
      termsVersion: (await fetchCurrentTerms())?.version ?? null,
    });
    if (!res.ok) {
      setCaptchaNonce((n) => n + 1);  // توکن کپچا یک‌بارمصرف است
      void fetchCurrentTerms(true);   // اگر خطا «قوانین به‌روز شده» بود، تلاش بعدی نسخهٔ تازه را بفرستد
      if (res.phoneOtpRequired) {     // سرویس پیامک همین حالا فعال شده — مرحلهٔ کد لازم است
        setOtpRequired(true); setStep('form');
        return setError('ثبت‌نام به تأیید موبایل نیاز دارد؛ دوباره «دریافت کد» را بزنید.');
      }
      if (ticket) setStep('form');   // تیکت مصرف یا منقضی شد؛ اطلاعات را درست کنید و کد تازه بگیرید
      return setError(res.error);
    }

    /* بک‌اند مستقیم توکن می‌دهد، پس کاربر همین حالا داخل است و
       فرستادنش به صفحهٔ ورود فقط یک قدم اضافه بود. */
    setSession(buildSession(res.user, [], db.sessionMinutes ?? 60, Date.now(), syncIsLive ? [] : db.users ?? []));
    toast(`خوش آمدید، ${res.user.name}`, 'success');
    router.replace('/app/dashboard');
  };

  /** مرحلهٔ دوم: کد پیامک → تیکت → ساخت حساب */
  const submitCode = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    const c = normalizeOtp(smsCode);
    if (!c) return setError('کد شش‌رقمیِ پیامک را وارد کنید.');
    setBusy(true);
    try {
      const v = await verifySmsCode(f.mobile, 'register', c);
      if (!v.ok) return setError(v.error);
      await createAccount(f.mobile, v.ticket);
    } finally {
      setBusy(false);
    }
  };

  const backToForm = () => { setStep('form'); setSmsCode(''); setError(''); setInfo(''); setCaptchaNonce((n) => n + 1); };

  /* v8.4.1 — کسی که حساب دارد و واردشده لینک دعوت را باز می‌کند، فرم ثبت‌نام نمی‌بیند (ایمیلش «تکراری» بود و
     راهی برای پیوستن نداشت)؛ همان‌جا با حساب خودش عضو سازمانِ لینک می‌شود. */
  const loginHref = refCode ? `/login?next=${encodeURIComponent(`/register?ref=${refCode}`)}` : '/login';
  if (refCode && session) {
    return (
      <div className="w-full max-w-md grid gap-2" data-testid="register-join-existing">
        <Note tone="info"><T>شما با حساب خودتان وارد شده‌اید؛ برای عضویت در سازمانِ این لینک نیازی به ثبت‌نام دوباره نیست.</T></Note>
        <JoinInviteCard initialCode={refCode} />
      </div>
    );
  }

  return (
    <Card className="w-full max-w-md animate-in">
      <h1 className="text-xl font-extrabold mb-1"><T>ساخت حساب کاربری</T></h1>
      <p className="text-sm text-muted mb-3"><T>پس از ثبت‌نام می‌توانید سازمان بسازید یا با لینک دعوت عضو شوید.</T></p>
      {refCode && (
        <div className="mb-3">
          <Note tone="success">
            <T>با لینک دعوت ثبت‌نام می‌کنید — پس از ساخت حساب، خودکار عضو همان سازمان و دپارتمان می‌شوید.</T>
          </Note>
          <p className="text-xs text-muted mt-1" data-testid="register-ref-login">
            <T>از قبل حساب دارید؟</T> <Link href={loginHref} className="text-accent font-semibold"><T>وارد شوید تا با همین لینک عضو شوید</T></Link>
          </p>
        </div>
      )}
      {error && <div className="mb-3"><Note tone="danger"><span data-testid="register-error">{error}</span></Note></div>}
      {step === 'code' && (
        <form onSubmit={submitCode} className="grid gap-2" data-testid="register-code-step">
          {info && <Note tone="success"><span data-testid="register-info">{info}</span></Note>}
          <p className="text-sm text-muted">
            <T>کد شش‌رقمی به این شماره پیامک شد:</T> <b dir="ltr">{toFaDigits(f.mobile)}</b>
          </p>
          <Field label="کد تأیید">
            <Input value={smsCode} onChange={(e) => setSmsCode(e.target.value)} inputMode="numeric" maxLength={6}
              required ltr autoFocus autoComplete="one-time-code" data-testid="register-code" />
          </Field>
          <Button type="submit" variant="primary" icon="check" className="w-full" loading={busy}><T>تأیید و ساخت حساب</T></Button>
          <button type="button" className="btn btn-ghost btn-sm" onClick={backToForm} data-testid="register-back">
            <T>کد نرسید یا شماره اشتباه است؟ بازگشت و ارسال دوباره</T>
          </button>
        </form>
      )}
      {step === 'form' && <form onSubmit={submit} className="grid gap-2">
        <Field label="نام و نام خانوادگی"><Input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} required maxLength={100} /></Field>
        <Field label="ایمیل"><Input type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} required ltr /></Field>
        <Field label="موبایل" hint={otpRequired ? 'برای تأیید شماره، کد شش‌رقمی پیامک می‌شود' : undefined}>
          <Input value={f.mobile} onChange={(e) => setF({ ...f, mobile: e.target.value })} inputMode="tel" maxLength={14} required ltr
            autoComplete="tel" data-testid="register-mobile" />
        </Field>
        <Field label="رمز عبور" hint={f.password ? `قدرت رمز: ${strength.label}` : 'حداقل ۸ کاراکتر، شامل حرف بزرگ، کوچک، رقم و نماد'}>
          <Input type="password" value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} required ltr />
        </Field>
        {f.password && (
          <div className="flex gap-1" aria-hidden>
            {[0, 1, 2, 3].map((i) => (
              <span key={i} style={{ flex: 1, height: 4, borderRadius: 99, background: i < strength.score ? 'rgb(var(--success))' : 'rgb(var(--text-2) / .25)' }} />
            ))}
          </div>
        )}
        {/* تیک قوانین و مقررات، با لینک به همان صفحه‌ها.

            لینک‌ها `target="_blank"` هستند تا کاربر وسط پر کردن فرم،
            فرمِ نیمه‌کاره‌اش را از دست ندهد. */}
        <label className="flex items-start gap-2 text-xs mt-1 cursor-pointer" htmlFor="acceptTerms">
          {/* عمداً `required` ندارد: با `required`، مرورگر خودش جلوی
              ارسال را می‌گیرد و پیامِ انگلیسیِ خودش را نشان می‌دهد،
              پس پیام فارسیِ فرم هرگز دیده نمی‌شود. */}
          <input id="acceptTerms" name="acceptTerms" type="checkbox"
            checked={terms} onChange={(e) => setTerms(e.target.checked)}
            style={{ accentColor: 'rgb(var(--accent))', width: 16, height: 16, marginBlockStart: 2, flex: '0 0 16px' }} />
          <span className="leading-relaxed">
            <T>خوانده‌ام و می‌پذیرم:</T>{' '}
            <Link href="/legal/terms" target="_blank" rel="noopener" className="text-accent font-semibold"><T>قوانین و مقررات</T></Link>
            {' · '}
            <Link href="/legal/privacy" target="_blank" rel="noopener" className="text-accent font-semibold"><T>حریم خصوصی</T></Link>
          </span>
        </label>

        {authMode === 'api' && <Captcha nonce={captchaNonce} onChange={setCaptcha} />}
        <Button type="submit" variant="primary" icon={otpRequired ? 'send' : 'check'} className="w-full mt-1" loading={busy}
          data-testid="register-submit">
          <T>{otpRequired ? 'دریافت کد تأیید' : 'ثبت‌نام'}</T>
        </Button>
        <p className="text-xs text-muted text-center">
          حساب دارید؟ <Link href={loginHref} className="text-accent font-semibold"><T>ورود</T></Link>
        </p>
        <p className="text-xs text-muted text-center">
          <Link href="/legal/terms" className="hover:text-accent"><T>متن کامل قوانین و مقررات</T></Link>
        </p>
      </form>}
    </Card>
  );
}

/* `useSearchParams` بدون Suspense، کل صفحه را از رندر ایستا بیرون
   می‌اندازد و `next build` هشدار می‌دهد — همان الگوی صفحهٔ ورود. */
export default function RegisterPage() {
  return (
    <Suspense fallback={<Card className="w-full max-w-md"><div className="skeleton" style={{ height: 260 }} /></Card>}>
      <RegisterInner />
    </Suspense>
  );
}
