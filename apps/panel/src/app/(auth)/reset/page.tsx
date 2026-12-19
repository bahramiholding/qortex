'use client';
import { T } from '@/components/ui/T';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import { Button, Card, Field, Input, Note } from '@/components/ui';
import { useAppStore } from '@/lib/store/app-store';
import { genOtp, isValidIranMobile, normalizeIranMobile, normalizeOtp, passwordIssues } from '@/lib/auth';
import { authMode } from '@/lib/api/auth-service';
import { userMgmtApi } from '@/lib/api/endpoints';
import { api, ApiError } from '@/lib/api/client';
import { Captcha, type CaptchaValue } from '@/components/auth/Captcha';
import { toFaDigits } from '@/lib/format';
import { sha256Hex } from '@/lib/sha256';

/* بازیابی رمز.
   حالت api: پیامک واقعی — شماره + سؤال امنیتی → کد ۶ رقمی → تیکت تأیید → رمز تازه
   (apps/api/app/routers/licensing.py › /auth/sms/*). قبلاً این صفحه حتی در تولید فقط
   در دادهٔ محلیِ مرورگر می‌گشت، پس همیشه «کاربری با این ایمیل پیدا نشد» می‌گفت.
   حالت mock: همان دموی محلی. */
export default function ResetPage() {
  return authMode === 'api' ? <ApiReset /> : <MockReset />;
}

function ApiReset() {
  /* دو راه: ایمیل (SMTP دامنه) و پیامک (درگاه پیامک). سرور می‌گوید کدام فعال است. */
  const [methods, setMethods] = useState<{ email: boolean; sms: boolean } | null>(null);
  const [method, setMethod] = useState<'email' | 'sms'>('email');
  const [step, setStep] = useState<'ask' | 'verify' | 'done'>('ask');
  const [ident, setIdent] = useState('');
  const [code, setCode] = useState('');
  const [pw, setPw] = useState('');
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');
  const [busy, setBusy] = useState(false);
  const [captcha, setCaptcha] = useState<CaptchaValue | null>(null);
  const [nonce, setNonce] = useState(0);

  useEffect(() => {
    void api.get<{ email: boolean; sms: boolean }>('/auth/reset-methods', undefined, { anonymous: true })
      .then((m) => { setMethods(m); setMethod(m.email || !m.sms ? 'email' : 'sms'); })
      .catch(() => setMethods({ email: true, sms: false }));
  }, []);

  const ask = async (e: React.FormEvent) => {
    e.preventDefault(); setError(''); setInfo('');
    if (method === 'sms' && !isValidIranMobile(ident)) return setError('شمارهٔ موبایل معتبر نیست (نمونه: ۰۹۱۲۱۲۳۴۵۶۷).');
    if (method === 'email' && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(ident.trim())) return setError('ایمیل معتبر نیست.');
    if (!captcha) return setError('پاسخ سؤال امنیتی را وارد کنید.');
    if (method === 'sms') setIdent(normalizeIranMobile(ident));   // «۰۹۱۲…» → «0912…»؛ مرحلهٔ بعد همین را می‌فرستد
    setBusy(true);
    try {
      const cap = { captcha_token: captcha.token, captcha_answer: captcha.answer };
      const r = method === 'email'
        ? await api.post<{ message: string }>('/auth/email/request', { email: ident.trim(), ...cap }, { anonymous: true })
        : await userMgmtApi.requestOtp({ phone: normalizeIranMobile(ident), purpose: 'password_reset', ...cap }) as { message: string };
      // v8.3: سرور هرگز کد را در پاسخ نمی‌دهد (پیش‌تر «محیط آزمایشی — کد: …» اینجا نشان داده می‌شد)
      setInfo(r?.message || 'کد ارسال شد.');
      setStep('verify');
    } catch (err) {
      setError((err as ApiError).message); setNonce((n) => n + 1);
    } finally { setBusy(false); }
  };

  const verify = async (e: React.FormEvent) => {
    e.preventDefault(); setError('');
    const issues = passwordIssues(pw);
    if (issues.length) return setError(`رمز جدید: ${issues.join('، ')}`);
    const c = normalizeOtp(code);
    if (!c) return setError('کد شش‌رقمی را وارد کنید.');
    setBusy(true);
    try {
      if (method === 'email') {
        await api.post('/auth/email/reset', { email: ident.trim(), code: c, new_password: pw }, { anonymous: true });
      } else {
        const phone = normalizeIranMobile(ident);
        const v = await userMgmtApi.verifyOtp({ phone, purpose: 'password_reset', code: c });
        await userMgmtApi.resetPasswordSms({ phone, verification_ticket: v.verification_ticket, new_password: pw });
      }
      setStep('done');
    } catch (err) {
      setError((err as ApiError).message);
    } finally { setBusy(false); }
  };

  const none = methods && !methods.email && !methods.sms;
  return (
    <Card className="w-full max-w-md animate-in">
      <h1 className="text-xl font-extrabold mb-1"><T>بازیابی رمز عبور</T></h1>
      {error && <div className="my-2"><Note tone="danger">{error}</Note></div>}
      {info && step === 'verify' && <div className="my-2"><Note tone="info">{info}</Note></div>}
      {none && <div className="my-2"><Note tone="warning"><T>بازیابی خودکار رمز هنوز راه‌اندازی نشده است؛ با پشتیبانی تماس بگیرید.</T></Note></div>}
      {step === 'ask' && !none && (
        <form onSubmit={ask} className="grid gap-2 mt-3">
          {methods?.email && methods?.sms && (
            <div className="flex gap-2">
              <Button type="button" size="sm" variant={method === 'email' ? 'primary' : 'ghost'} onClick={() => { setMethod('email'); setIdent(''); }}><T>با ایمیل</T></Button>
              <Button type="button" size="sm" variant={method === 'sms' ? 'primary' : 'ghost'} onClick={() => { setMethod('sms'); setIdent(''); }}><T>با پیامک</T></Button>
            </div>
          )}
          {method === 'email'
            ? <Field label="ایمیل حساب"><Input type="email" value={ident} onChange={(e) => setIdent(e.target.value)} required ltr autoComplete="email" /></Field>
            : <Field label="شمارهٔ موبایل حساب" hint="مثال: ۰۹۱۲۱۲۳۴۵۶۷"><Input value={ident} onChange={(e) => setIdent(e.target.value)} inputMode="tel" maxLength={14} required ltr autoComplete="tel" /></Field>}
          <Captcha nonce={nonce} onChange={setCaptcha} />
          <Button type="submit" variant="primary" icon="send" loading={busy} className="w-full"><T>ارسال کد بازیابی</T></Button>
          {/* کدی که پشتیبانی/سوپرادمین فرستاده: بدون درخواست کد تازه (که کد قبلی را بی‌اثر می‌کرد) مستقیم وارد شود */}
          <button type="button" className="btn btn-ghost btn-sm" data-testid="have-code" onClick={() => {
            setError('');
            if (method === 'sms' && !isValidIranMobile(ident)) return setError('شمارهٔ موبایل معتبر نیست (نمونه: ۰۹۱۲۱۲۳۴۵۶۷).');
            if (method === 'email' && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(ident.trim())) return setError('ایمیل معتبر نیست.');
            if (method === 'sms') setIdent(normalizeIranMobile(ident));
            setInfo(''); setStep('verify');
          }}><T>کد بازیابی را قبلاً دریافت کرده‌ام</T></button>
        </form>
      )}
      {step === 'verify' && (
        <form onSubmit={verify} className="grid gap-2 mt-3">
          <Field label="کد ۶ رقمی"><Input value={code} onChange={(e) => setCode(e.target.value)} inputMode="numeric" maxLength={6} required ltr autoFocus autoComplete="one-time-code" /></Field>
          <Field label="رمز عبور جدید" hint="حداقل ۸ نویسه با حرف بزرگ، کوچک، رقم و نماد">
            <Input type="password" value={pw} onChange={(e) => setPw(e.target.value)} required ltr autoComplete="new-password" />
          </Field>
          <Button type="submit" variant="primary" icon="check" loading={busy} className="w-full"><T>تغییر رمز</T></Button>
          <Button type="button" variant="ghost" onClick={() => { setStep('ask'); setCode(''); setNonce((n) => n + 1); }}><T>ارسال دوباره</T></Button>
        </form>
      )}
      {step === 'done' && (
        <div className="mt-3 grid gap-2">
          <Note tone="success"><T>رمز عبور تغییر کرد و همهٔ نشست‌های قبلی بسته شد. حالا وارد شوید.</T></Note>
          <Link href="/login"><Button variant="primary" className="w-full"><T>رفتن به ورود</T></Button></Link>
        </div>
      )}
      <p className="text-xs text-muted text-center mt-3"><Link href="/login" className="text-accent"><T>بازگشت به ورود</T></Link></p>
    </Card>
  );
}

function MockReset() {
  const db = useAppStore((s) => s.db);
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);
  const [step, setStep] = useState<'ask' | 'verify' | 'done'>('ask');
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [sent, setSent] = useState('');
  const [pw, setPw] = useState('');
  const [error, setError] = useState('');

  const ask = (e: React.FormEvent) => {
    e.preventDefault(); setError('');
    const u = (db.users ?? []).find((x: any) => x.email.toLowerCase() === email.trim().toLowerCase());
    if (!u) return setError('کاربری با این ایمیل پیدا نشد.');
    const c = genOtp(); setSent(c); setStep('verify');
    toast(`کد بازیابی: ${toFaDigits(c)}`, 'info');
  };
  const verify = (e: React.FormEvent) => {
    e.preventDefault(); setError('');
    if (code.trim() !== sent) return setError('کد درست نیست.');
    const issues = passwordIssues(pw);
    if (issues.length) return setError(`رمز جدید: ${issues.join('، ')}`);
    commit((d) => {
      // passwordHash بر password مقدم است (lib/sha256 › demoPasswordMatches)؛ قبلاً فقط password عوض می‌شد و
      // کاربری که با ثبت‌نام (passwordHash) ساخته شده بود با رمز تازه وارد نمی‌شد
      d.users = (d.users ?? []).map((u: any) => (u.email.toLowerCase() === email.trim().toLowerCase()
        ? { ...u, passwordHash: sha256Hex(pw), password: undefined } : u));
    });
    setStep('done');
  };

  return (
    <Card className="w-full max-w-md animate-in">
      <h1 className="text-xl font-extrabold mb-1"><T>بازیابی رمز عبور</T></h1>
      {error && <div className="my-2"><Note tone="danger">{error}</Note></div>}
      {step === 'ask' && (
        <form onSubmit={ask} className="grid gap-2 mt-3">
          <Field label="ایمیل حساب"><Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required ltr /></Field>
          <Button type="submit" variant="primary" icon="send" className="w-full"><T>ارسال کد بازیابی</T></Button>
        </form>
      )}
      {step === 'verify' && (
        <form onSubmit={verify} className="grid gap-2 mt-3">
          <Field label="کد بازیابی"><Input value={code} onChange={(e) => setCode(e.target.value)} inputMode="numeric" required ltr autoFocus /></Field>
          <Field label="رمز عبور جدید"><Input type="password" value={pw} onChange={(e) => setPw(e.target.value)} required ltr /></Field>
          <Button type="submit" variant="primary" icon="check" className="w-full"><T>تغییر رمز</T></Button>
        </form>
      )}
      {step === 'done' && (
        <div className="mt-3 grid gap-2">
          <Note tone="success"><T>رمز عبور تغییر کرد. حالا می‌توانید وارد شوید.</T></Note>
          <Link href="/login"><Button variant="primary" className="w-full"><T>رفتن به ورود</T></Button></Link>
        </div>
      )}
      <p className="text-xs text-muted text-center mt-3"><Link href="/login" className="text-accent"><T>بازگشت به ورود</T></Link></p>
    </Card>
  );
}
