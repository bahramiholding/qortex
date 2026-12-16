'use client';
/* امنیت حساب در حالت api — تغییر رمز و ورود دومرحله‌ای واقعی روی سرور.

   پیش از این، برگهٔ «امنیت حساب» حتی در تولید فقط دادهٔ localStorage را عوض می‌کرد: رمز سرور هرگز
   تغییر نمی‌کرد و کلید ۲FA فقط ظاهری بود — کاربر فکر می‌کرد ۲FA روشن است در حالی که سرور کدی نمی‌خواست.

   سرور: PUT /users/me/password · POST /auth/2fa/enable · /auth/2fa/verify · /auth/2fa/disable · GET /auth/me
   · POST /auth/2fa/recovery-codes — کدهای بازیابی مستقل از SECRET_KEY‌اند: اگر گوشی گم شود یا کلید سرور
   عوض شود، کاربر با یکی از آن‌ها وارد می‌شود (apps/api/app/core/totp_recovery.py). */
import { useEffect, useState } from 'react';
import { currentLang } from '@/lib/i18n';
import { useRouter } from 'next/navigation';
import { Button, Card, Field, Input, Note, SectionTitle } from '@/components/ui';
import { T } from '@/components/ui/T';
import { api, ApiError, broadcastLogout, notifyMfaSatisfied, tokens } from '@/lib/api/client';
import { usersApi } from '@/lib/api/endpoints';
import { normalizeOtp, passwordIssues } from '@/lib/auth';
import { useAppStore } from '@/lib/store/app-store';

export function AccountSecurityLive() {
  const router = useRouter();
  const toast = useAppStore((s) => s.toast);
  const setSession = useAppStore((s) => s.setSession);
  const [pw, setPw] = useState({ old: '', next: '' });
  const [busy, setBusy] = useState('');
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [setup, setSetup] = useState<{ secret: string; uri: string } | null>(null);
  const [code, setCode] = useState('');
  const [setupPw, setSetupPw] = useState('');   // v8.4.2: راه‌اندازی ۲FA رمز فعلی می‌خواهد
  const [off, setOff] = useState({ password: '', code: '' });
  const [error, setError] = useState('');
  /* کدهای بازیابی فقط یک بار (پس از فعال‌سازی یا ساخت دوباره) از سرور می‌آیند و دیگر قابل دیدن نیستند */
  const [codes, setCodes] = useState<string[] | null>(null);
  const [remaining, setRemaining] = useState<number | null>(null);

  const load = async () => {
    try {
      const me = await api.get<{ is_2fa_enabled: boolean; recovery_codes_remaining?: number }>('/auth/me');
      setEnabled(!!me.is_2fa_enabled); setRemaining(me.recovery_codes_remaining ?? null);
    } catch { setEnabled(null); }
  };
  useEffect(() => { void load(); }, []);

  const changePassword = async () => {
    setError('');
    const issues = passwordIssues(pw.next);
    if (issues.length) return setError(`رمز جدید: ${issues.join('، ')}`);
    setBusy('pw');
    try {
      await usersApi.changePassword(pw.old, pw.next);
      // سرور همهٔ نشست‌ها را می‌بندد؛ با رمز تازه دوباره وارد شوید
      tokens.clear(); broadcastLogout(); setSession(null);
      toast('رمز عبور تغییر کرد. با رمز تازه وارد شوید.', 'success');
      router.replace('/login');
    } catch (e) { setError((e as ApiError).message); }
    finally { setBusy(''); }
  };

  const startSetup = async () => {
    setError(''); setBusy('2fa');
    try { const r = await api.post<{ secret: string; qr_uri: string }>('/auth/2fa/enable', { password: setupPw }); setSetupPw(''); setSetup({ secret: r.secret, uri: r.qr_uri }); }
    catch (e) { setError((e as ApiError).message); }
    finally { setBusy(''); }
  };
  const confirmSetup = async () => {
    setError(''); setBusy('2fa');
    try {
      // v8.3.12: «۱۲۳۴۵۶» (صفحه‌کلید فارسی) هم — سرور هم یکسانش می‌کند
      const r = await api.post<{ recovery_codes?: string[] }>('/auth/2fa/verify', { code: normalizeOtp(code) || code.trim() });
      setSetup(null); setCode(''); setEnabled(true);
      if (r?.recovery_codes?.length) { setCodes(r.recovery_codes); setRemaining(r.recovery_codes.length); }
      toast('ورود دومرحله‌ای فعال شد — کدهای بازیابی را همین حالا ذخیره کنید.', 'success');
      notifyMfaSatisfied();   // v8.3.9: مدیر پلتفرمی که تا این لحظه محدود بود، فضای کاری‌اش را بگیرد
    } catch (e) { setError((e as ApiError).message); }
    finally { setBusy(''); }
  };
  const disable = async () => {
    setError(''); setBusy('2fa');
    try {
      await api.post('/auth/2fa/disable', { password: off.password, code: normalizeOtp(off.code) || off.code.trim() });
      setOff({ password: '', code: '' }); setEnabled(false); setCodes(null); setRemaining(0);
      toast('ورود دومرحله‌ای خاموش شد.', 'info');
    } catch (e) { setError((e as ApiError).message); }
    finally { setBusy(''); }
  };
  const regenerate = async () => {
    setError(''); setBusy('codes');
    try {
      const r = await api.post<{ recovery_codes: string[] }>('/auth/2fa/recovery-codes', { password: off.password, code: normalizeOtp(off.code) || off.code.trim() });
      setCodes(r.recovery_codes); setRemaining(r.recovery_codes.length); setOff({ password: '', code: '' });
      toast('ده کد بازیابی تازه ساخته شد؛ کدهای قبلی دیگر کار نمی‌کنند.', 'success');
    } catch (e) { setError((e as ApiError).message); }
    finally { setBusy(''); }
  };
  const downloadCodes = () => {
    if (!codes) return;
    // سرآیند فایل به زبان رابط (v8.3.2) — پیش‌تر در رابط انگلیسی هم فارسی بود
    const head = currentLang() === 'en' ? 'Qortex — two-factor sign-in recovery codes' : 'Qortex — کدهای بازیابی ورود دومرحله‌ای';
    const blob = new Blob([`${head}\n${new Date().toISOString().slice(0, 10)}\n\n${codes.join('\n')}\n`], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a'); a.href = url; a.download = 'qortex-recovery-codes.txt'; a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <Card>
      <SectionTitle icon="shield" title="امنیت حساب" />
      {error && <div className="mb-2"><Note tone="danger">{error}</Note></div>}
      <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
        <Field label="رمز فعلی"><Input type="password" value={pw.old} onChange={(e) => setPw({ ...pw, old: e.target.value })} autoComplete="current-password" ltr /></Field>
        <Field label="رمز جدید" hint="حداقل ۸ نویسه با حرف بزرگ، کوچک، رقم و نماد">
          <Input type="password" value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} autoComplete="new-password" ltr />
        </Field>
      </div>
      <Button variant="primary" icon="lock" className="mt-2" loading={busy === 'pw'} disabled={!pw.old || !pw.next} onClick={changePassword}>
        <T>تغییر رمز</T>
      </Button>

      <div className="glass-sm p-3 mt-3 grid gap-2">
        <div className="font-semibold text-sm"><T>ورود دومرحله‌ای (۲FA) با اپ Authenticator</T></div>
        {enabled === null && <div className="text-xs text-muted"><T>در حال خواندن وضعیت…</T></div>}
        {enabled === false && !setup && (
          <div className="grid gap-2">
            <span className="text-xs text-muted"><T>خاموش — با Google Authenticator، Microsoft Authenticator یا مشابه فعال کنید.</T></span>
            <div className="flex items-end gap-2 flex-wrap">
              <Field label="رمز فعلی برای فعال‌سازی">
                <Input type="password" value={setupPw} onChange={(e) => setSetupPw(e.target.value)} autoComplete="current-password"
                  ltr data-testid="totp-setup-password" />
              </Field>
              <Button variant="soft" size="sm" icon="key" loading={busy === '2fa'} disabled={!setupPw} onClick={startSetup}><T>فعال‌سازی</T></Button>
            </div>
          </div>
        )}
        {setup && (
          <div className="grid gap-2">
            <Note tone="info"><T>در اپ Authenticator «افزودن حساب با کلید» را بزنید و این کلید را وارد کنید، سپس کد ۶ رقمی را بنویسید.</T></Note>
            <code dir="ltr" className="glass-sm p-2 text-center font-bold" style={{ letterSpacing: 2, wordBreak: 'break-all' }} data-testid="totp-secret">{setup.secret}</code>
            <a href={setup.uri} className="text-xs text-accent" dir="ltr"><T>باز کردن در اپ (روی گوشی)</T></a>
            <div className="flex gap-2 items-end">
              <Field label="کد ۶ رقمی"><Input value={code} onChange={(e) => setCode(e.target.value)} inputMode="numeric" maxLength={6} ltr /></Field>
              <Button variant="primary" loading={busy === '2fa'} disabled={code.trim().length !== 6} onClick={confirmSetup}><T>تأیید</T></Button>
            </div>
          </div>
        )}
        {codes && (
          <div className="grid gap-2" data-testid="recovery-codes">
            <Note tone="warning"><T>این ده کد را جایی امن (بیرون از گوشی) نگه دارید. هر کد یک بار کار می‌کند و دیگر نشان داده نمی‌شود. اگر گوشی گم شود یا کلید سرور عوض شود، فقط با همین کدها وارد می‌شوید.</T></Note>
            <div dir="ltr" className="grid gap-1 glass-sm p-2 num" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(120px, 1fr))', fontFamily: 'ui-monospace, monospace', letterSpacing: 1 }}>
              {codes.map((c) => <span key={c} className="text-center font-bold">{c}</span>)}
            </div>
            <div className="flex gap-2 flex-wrap">
              <Button size="sm" variant="soft" icon="download" onClick={downloadCodes}><T>دانلود فایل متنی</T></Button>
              <Button size="sm" variant="ghost" icon="copy" onClick={() => { void navigator.clipboard?.writeText(codes.join('\n')); toast('کپی شد.', 'success'); }}><T>کپی</T></Button>
              <Button size="sm" variant="ghost" onClick={() => setCodes(null)}><T>ذخیره کردم</T></Button>
            </div>
          </div>
        )}
        {enabled === true && (
          <div className="grid gap-2">
            <span className="text-xs" style={{ color: 'rgb(var(--success))' }}><T>فعال است. برای خاموش‌کردن یا ساخت کدهای بازیابی تازه، رمز و کد جاری لازم است.</T></span>
            {remaining !== null && !codes && (
              <span className="text-xs" style={{ color: remaining <= 2 ? 'rgb(var(--danger))' : undefined }} data-testid="recovery-remaining">
                <T>کدهای بازیابی باقی‌مانده:</T> <span className="num">{remaining}</span>
                {remaining <= 2 && <> — <T>کدهای تازه بسازید.</T></>}
              </span>
            )}
            <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))' }}>
              <Input type="password" placeholder="رمز فعلی" value={off.password} onChange={(e) => setOff({ ...off, password: e.target.value })} ltr />
              <Input placeholder="کد ۶ رقمی" value={off.code} onChange={(e) => setOff({ ...off, code: e.target.value })} inputMode="numeric" maxLength={6} ltr />
              <Button variant="soft" size="sm" icon="key" loading={busy === 'codes'} disabled={!off.password || off.code.trim().length !== 6} onClick={regenerate}><T>کدهای بازیابی تازه</T></Button>
              <Button variant="danger" size="sm" loading={busy === '2fa'} disabled={!off.password || off.code.trim().length !== 6} onClick={disable}><T>خاموش‌کردن</T></Button>
            </div>
          </div>
        )}
      </div>
    </Card>
  );
}
