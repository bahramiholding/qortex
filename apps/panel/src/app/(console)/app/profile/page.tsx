'use client';
import { demoPasswordMatches, sha256Hex } from '@/lib/sha256';
import { useT } from '@/lib/i18n';
import { T } from '@/components/ui/T';
import { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Card, Field, Input, Note, SectionTitle, Select, Switch, Tabs, Textarea } from '@/components/ui';
import { DatePicker } from '@/components/ui/DatePicker';
import { AvatarPicker } from '@/components/ui/AvatarPicker';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { ROLE_LABEL, type Role } from '@/lib/generated/features';
import { normalizeIranMobile, normalizeOtp, passwordIssues } from '@/lib/auth';
import { authMethods, authMode, requestSmsCode, verifySmsCode } from '@/lib/api/auth-service';
import { Captcha, type CaptchaValue } from '@/components/auth/Captcha';
import { api, ApiError, onMfaSatisfied } from '@/lib/api/client';
import { AccountSecurityLive } from '@/components/account/AccountSecurityLive';
import { toFaDigits } from '@/lib/format';
import {
  cancelErasure, myDataExport, myErasureRequests, privacyError, privacyIsLive,
  requestMyErasure, type ErasureRequest,
} from '@/lib/api/privacy-service';

/** وضعیت درخواست حذف — همان واژگان سرور (`ERASURE_STATUSES`). */
const ERASURE_FA: Record<string, string> = {
  pending: 'در انتظار بررسی',
  approved: 'تأیید شده — در مهلت لغو',
  rejected: 'رد شده',
  cancelled: 'لغو شده',
  completed: 'اجرا شده',
};

export default function ProfilePage() {
  const t = useT();
  const db = useAppStore((s) => s.db);
  const session = useAppStore((s) => s.session)!;
  const scope = useLocalScope();   // شناسهٔ محلی، نه شناسهٔ سرور — app-store.ts › useLocalScope
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);
  const user = (db.users ?? []).find((u: any) => u.id === scope.userId) ?? {};
  const profile = db.userProfiles?.[scope.userId] ?? {};
  const [tab, setTab] = useState('identity');
  /* v8.3.9: ?tab=security&mfa=required — مدیر پلتفرمِ بی ۲FA از هر صفحهٔ دیگر به این‌جا هدایت می‌شود */
  const [mfaRequired, setMfaRequired] = useState<false | 'required' | 'org'>(false);
  useEffect(() => {
    const q = new URLSearchParams(window.location.search);
    const mfa = q.get('mfa');   // required: مدیر پلتفرم · org: سازمانِ کاربر برای مدیرانش الزامی کرده (v8.3.10)
    if (q.get('tab') === 'security' || mfa === 'required' || mfa === 'org') setTab('security');
    if (mfa === 'required' || mfa === 'org') setMfaRequired(mfa);
    return onMfaSatisfied(() => setMfaRequired(false));   // پس از روشن شدن ۲FA راهنما برداشته می‌شود
  }, []);
  const [p, setP] = useState({ kind: profile.kind ?? 'natural', nationalId: profile.nationalId ?? '', birthDate: profile.birthDate ?? '', companyName: profile.companyName ?? '', registrationNumber: profile.registrationNumber ?? '', economicCode: profile.economicCode ?? '', address: profile.address ?? '', postalCode: profile.postalCode ?? '' });
  const [pw, setPw] = useState({ old: '', next: '' });

  /* ── دادهٔ من — SECURITY.md بندهای ۸.۵ و ۸.۶ ──
     خروجی داده و حذف قطعی روی سرور انجام می‌شوند؛ در حالت دادهٔ محلی
     چیزی برای دادن یا پاک‌کردن وجود ندارد و رابط همین را می‌گوید. */
  const [erasures, setErasures] = useState<ErasureRequest[]>([]);
  const [erasureReason, setErasureReason] = useState('');
  const [dataBusy, setDataBusy] = useState('');

  const reloadErasures = useCallback(() => {
    if (!privacyIsLive) return;
    void myErasureRequests().then(setErasures).catch(() => setErasures([]));
  }, []);
  useEffect(() => { reloadErasures(); }, [reloadErasures]);

  const openRequest = erasures.find((r) => r.status === 'pending' || r.status === 'approved');

  /* دانلود بدون هیچ کتابخانه‌ای: پاسخ JSON → Blob → لینک موقت.
     فایل هرگز از مرورگر بیرون نمی‌رود. */
  const downloadMyData = async () => {
    setDataBusy('export');
    try {
      const data = await myDataExport();
      const blob = new Blob([JSON.stringify(data, null, 2)], {
        type: 'application/json;charset=utf-8',
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `qortex-my-data-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
      toast('خروجی دادهٔ شما دانلود شد.', 'success');
    } catch (e) {
      toast(privacyError(e, 'گرفتن خروجی داده انجام نشد.'), 'error');
    } finally {
      setDataBusy('');
    }
  };

  const askErasure = async () => {
    setDataBusy('erasure');
    try {
      await requestMyErasure(erasureReason.trim());
      setErasureReason('');
      reloadErasures();
      toast('درخواست حذف ثبت شد و برای بررسی مدیر رفت.', 'success');
    } catch (e) {
      toast(privacyError(e, 'ثبت درخواست حذف انجام نشد.'), 'error');
    } finally {
      setDataBusy('');
    }
  };

  const undoErasure = async (id: string) => {
    setDataBusy('erasure');
    try {
      await cancelErasure(id);
      reloadErasures();
      toast('درخواست حذف لغو شد.', 'success');
    } catch (e) {
      toast(privacyError(e, 'لغو درخواست انجام نشد.'), 'error');
    } finally {
      setDataBusy('');
    }
  };

  /* حالت api: پروفایل از سرور خوانده و در سرور نوشته می‌شود (قبلاً فقط در مرورگر می‌ماند و روی
     دستگاه دیگر یا پس از پاک‌شدن مرورگر از دست می‌رفت؛ موبایل هم برای بازیابی رمز با پیامک ثبت نمی‌شد).
     فیلدهایی که ستون سروری ندارند (تاریخ تولد، کد اقتصادی، نشانی، کد پستی) مثل قبل محلی می‌مانند. */
  const [mobile, setMobile] = useState('');
  /* v8.3.1 — تأیید شماره با کد پیامکی. با سرویس پیامکِ فعال، سرور شمارهٔ تازه را بی‌کد نمی‌پذیرد؛ ورود و بازیابی
     پیامکی هم فقط برای شمارهٔ تأییدشده کار می‌کنند. */
  const [serverMobile, setServerMobile] = useState('');
  const [phoneVerified, setPhoneVerified] = useState(false);
  const [smsOn, setSmsOn] = useState(false);
  const [phoneTicket, setPhoneTicket] = useState<{ phone: string; ticket: string } | null>(null);
  const [verifyStep, setVerifyStep] = useState<'idle' | 'captcha' | 'code'>('idle');
  const [phoneCaptcha, setPhoneCaptcha] = useState<CaptchaValue | null>(null);
  const [phoneNonce, setPhoneNonce] = useState(0);
  const [phoneCode, setPhoneCode] = useState('');
  const [phoneBusy, setPhoneBusy] = useState(false);
  const loadProfile = useCallback(() => {
    if (authMode !== 'api') return;
    void api.get<Record<string, unknown>>('/user-mgmt/me/profile').then((raw) => {
      const r = raw as Record<string, string | null>;
      setMobile(r.mobile_number ?? '');
      setServerMobile(r.mobile_number ?? '');
      setPhoneVerified(raw.phone_verified === true);
      setP((cur) => ({ ...cur, kind: r.person_type === 'legal_entity' ? 'legal' : 'natural',
        nationalId: r.national_identifier ?? cur.nationalId, companyName: r.company_name ?? cur.companyName,
        registrationNumber: r.company_registration_no ?? cur.registrationNumber }));
    }).catch(() => undefined);
  }, []);
  useEffect(() => { loadProfile(); }, [loadProfile]);
  useEffect(() => { if (authMode === 'api') void authMethods().then((m) => setSmsOn(m.sms)); }, []);

  const typedPhone = normalizeIranMobile(mobile);
  const phoneChanged = !!typedPhone && typedPhone !== serverMobile;
  const ticketFor = phoneTicket && phoneTicket.phone === typedPhone ? phoneTicket.ticket : null;
  /* شمارهٔ تازه، یا شمارهٔ فعلیِ تأییدنشده — هر دو با کد پیامکی تأیید می‌شوند */
  const needsVerify = authMode === 'api' && smsOn && !!typedPhone && !ticketFor && (phoneChanged || !phoneVerified);

  const sendPhoneCode = async () => {
    if (!phoneCaptcha) { toast('پاسخ سؤال امنیتی را وارد کنید.', 'error'); return; }
    setPhoneBusy(true);
    try {
      const r = await requestSmsCode(typedPhone, 'phone_change', phoneCaptcha);
      setPhoneNonce((n) => n + 1);
      if (!r.ok) { toast(r.error, 'error'); return; }
      setPhoneCode(''); setVerifyStep('code'); toast(r.message, 'success');
    } finally { setPhoneBusy(false); }
  };
  const confirmPhoneCode = async () => {
    const c = normalizeOtp(phoneCode);
    if (!c) { toast('کد شش‌رقمیِ پیامک را وارد کنید.', 'error'); return; }
    setPhoneBusy(true);
    try {
      const v = await verifySmsCode(typedPhone, 'phone_change', c);
      if (!v.ok) { toast(v.error, 'error'); return; }
      setPhoneTicket({ phone: typedPhone, ticket: v.ticket }); setVerifyStep('idle');
      toast('شماره تأیید شد؛ «ذخیره» را بزنید.', 'success');
    } finally { setPhoneBusy(false); }
  };
  const save = async () => {
    commit((d) => { d.userProfiles = { ...(d.userProfiles ?? {}), [scope.userId]: p }; });
    if (authMode === 'api') {
      try {
        await api.patch('/user-mgmt/me/profile', {
          person_type: p.kind === 'legal' ? 'legal_entity' : 'individual',
          national_identifier: p.nationalId || null, company_name: p.companyName || null,
          company_registration_no: p.registrationNumber || null, mobile_number: typedPhone || mobile.trim() || null,
          phone_verification_ticket: ticketFor,
        });
      } catch (e) {
        const err = e as ApiError;
        if (err.header?.('X-Phone-OTP-Required') === '1') setVerifyStep('captcha');
        toast(err.message, 'error'); return;
      }
      setPhoneTicket(null); setVerifyStep('idle'); loadProfile();
    }
    toast('پروفایل ذخیره شد.', 'success');
  };

  return (
    <div className="grid gap-3">
      <PageHeader icon="users" title="پروفایل من" sub={user.displayId} />
      <Card>
        <div className="flex items-center gap-3 flex-wrap">
          {/* آپلود عکس — تا امروز اصلاً وجود نداشت. فیلد آواتار در
              دیتابیس بود ولی هیچ راهی برای پرکردنش نبود. */}
          {/* شناسهٔ سرور، نه محلی: عکس روی بک‌اند ذخیره می‌شود. */}
          <AvatarPicker userId={session.userId} name={session.name} size={76} />
          <div className="min-w-0">
            <div className="text-lg font-bold">{session.name}</div>
            <div className="text-sm text-muted en">{session.email}</div>
            <div className="flex gap-1 mt-1 flex-wrap">
              <Badge tone="accent">{ROLE_LABEL[session.role as Role]}</Badge>
              {user.twoFactorEnabled && <Badge tone="success" dot><T>۲FA فعال</T></Badge>}
            </div>
          </div>
        </div>
      </Card>

      <Tabs active={tab} onChange={setTab} tabs={[
        { key: 'identity', label: 'اطلاعات هویتی', icon: 'card' },
        { key: 'security', label: 'امنیت', icon: 'shield' },
        { key: 'data', label: 'دادهٔ من', icon: 'download' },
      ]} />

      {tab === 'identity' && (
        <Card>
          <SectionTitle icon="card" title="اطلاعات هویتی" sub="برای صدور فاکتور و قرارداد لازم است" />
          <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
            <Field label="نوع شخص">
              <Select value={p.kind} onChange={(e) => setP({ ...p, kind: e.target.value })}>
                <option value="natural">{t('حقیقی')}</option><option value="legal">{t('حقوقی')}</option>
              </Select>
            </Field>
            {p.kind === 'natural' ? (
              <>
                <Field label="کد ملی"><Input value={p.nationalId} onChange={(e) => setP({ ...p, nationalId: e.target.value })} ltr maxLength={10} /></Field>
                <Field label="تاریخ تولد" hint="در فارسی تقویم شمسی، در انگلیسی میلادی">
                  {/* تقویم بومی مرورگر همیشه میلادی است و زبانش از سیستم
                      می‌آید نه از برنامه؛ کاربر فارسی تقویم شمسی می‌خواهد. */}
                  <DatePicker value={p.birthDate} onChange={(v) => setP({ ...p, birthDate: v })} ariaLabel="تاریخ تولد" />
                </Field>
              </>
            ) : (
              <>
                <Field label="نام شرکت"><Input value={p.companyName} onChange={(e) => setP({ ...p, companyName: e.target.value })} /></Field>
                <Field label="شمارهٔ ثبت"><Input value={p.registrationNumber} onChange={(e) => setP({ ...p, registrationNumber: e.target.value })} ltr /></Field>
                <Field label="کد اقتصادی"><Input value={p.economicCode} onChange={(e) => setP({ ...p, economicCode: e.target.value })} ltr /></Field>
              </>
            )}
            {authMode === 'api' && (<>
              <Field label="موبایل" hint="برای ورود و بازیابی رمز با پیامک">
                <Input value={mobile} onChange={(e) => { setMobile(e.target.value); setVerifyStep('idle'); }}
                  inputMode="tel" maxLength={14} ltr data-testid="profile-mobile" />
                {authMode === 'api' && smsOn && !!typedPhone && (
                  <div className="flex items-center gap-1 flex-wrap mt-1">
                    {ticketFor || (!phoneChanged && phoneVerified)
                      ? <Badge tone="success" dot><span data-testid="phone-verified"><T>تأییدشده</T></span></Badge>
                      : <Badge tone="warning" dot><span data-testid="phone-unverified"><T>تأییدنشده</T></span></Badge>}
                    {needsVerify && verifyStep === 'idle' && (
                      <Button size="sm" variant="soft" icon="send" data-testid="phone-verify-start"
                        onClick={() => setVerifyStep('captcha')}><T>تأیید شماره با کد پیامکی</T></Button>
                    )}
                  </div>
                )}
              </Field>
              {needsVerify && verifyStep === 'captcha' && (
                <div className="grid gap-1" data-testid="phone-verify-captcha">
                  <Captcha nonce={phoneNonce} onChange={setPhoneCaptcha} />
                  <Button size="sm" variant="primary" icon="send" loading={phoneBusy} onClick={() => void sendPhoneCode()}
                    data-testid="phone-send-code"><T>ارسال کد تأیید</T></Button>
                </div>
              )}
              {needsVerify && verifyStep === 'code' && (
                <div className="grid gap-1">
                  <Field label="کد تأیید">
                    <Input value={phoneCode} onChange={(e) => setPhoneCode(e.target.value)} inputMode="numeric" maxLength={6} ltr
                      autoComplete="one-time-code" data-testid="phone-code" />
                  </Field>
                  <Button size="sm" variant="primary" icon="check" loading={phoneBusy} onClick={() => void confirmPhoneCode()}
                    data-testid="phone-confirm-code"><T>تأیید کد</T></Button>
                </div>
              )}
            </>)}
            <Field label="کد پستی"><Input value={p.postalCode} onChange={(e) => setP({ ...p, postalCode: e.target.value })} ltr maxLength={10} /></Field>
            <Field label="نشانی" className="col-span-full"><Input value={p.address} onChange={(e) => setP({ ...p, address: e.target.value })} /></Field>
          </div>
          <Button variant="primary" icon="save" className="mt-2" onClick={save}><T>ذخیرهٔ پروفایل</T></Button>
        </Card>
      )}

      {tab === 'security' && mfaRequired && !user.twoFactorEnabled && (
        <Note tone="warning">
          {mfaRequired === 'org'
            ? <T>سازمان شما ورود دومرحله‌ای را برای مدیرانش الزامی کرده است. برای ادامه، «ورود دومرحله‌ای» را در همین بخش فعال کنید.</T>
            : <T>برای ادامه، ابتدا «ورود دومرحله‌ای» را در پروفایل ← امنیت فعال کنید. برای حساب مدیر پلتفرم این کار الزامی است.</T>}
        </Note>
      )}
      {tab === 'security' && authMode === 'api' && <AccountSecurityLive />}
      {tab === 'security' && authMode !== 'api' && (
        <Card>
          <SectionTitle icon="shield" title="امنیت حساب" />
          <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
            <Field label="رمز فعلی"><Input type="password" value={pw.old} onChange={(e) => setPw({ ...pw, old: e.target.value })} ltr /></Field>
            <Field label="رمز جدید" hint="حداقل ۸ کاراکتر با حرف بزرگ، کوچک، رقم و نماد">
              <Input type="password" value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} ltr />
            </Field>
          </div>
          <Button variant="primary" icon="lock" className="mt-2" onClick={() => {
            if (!demoPasswordMatches(user, pw.old)) return toast('رمز فعلی درست نیست.', 'error');
            const issues = passwordIssues(pw.next);
            if (issues.length) return toast(`رمز جدید: ${issues.join('، ')}`, 'error');
            commit((d) => { d.users = (d.users ?? []).map((u: any) => (u.id === scope.userId ? { ...u, password: undefined, passwordHash: sha256Hex(pw.next) } : u)); });
            setPw({ old: '', next: '' }); toast('رمز عبور تغییر کرد.', 'success');
          }}><T>تغییر رمز</T></Button>

          <div className="glass-sm p-2 mt-3 flex items-center justify-between gap-2">
            <div><div className="font-semibold text-sm"><T>ورود دومرحله‌ای (۲FA)</T></div><div className="text-xs text-muted"><T>کد یک‌بارمصرف هنگام ورود</T></div></div>
            <Switch checked={!!user.twoFactorEnabled} onChange={(v) => {
              commit((d) => { d.users = (d.users ?? []).map((u: any) => (u.id === scope.userId ? { ...u, twoFactorEnabled: v } : u)); });
              toast(v ? '۲FA فعال شد.' : '۲FA غیرفعال شد.', 'info');
            }} />
          </div>
        </Card>
      )}

      {tab === 'data' && (
        <Card>
          <SectionTitle icon="download" title="دادهٔ من"
            sub="حق دسترسی به دادهٔ شخصی و حق حذف — بدون نیاز به تماس با پشتیبانی" />

          {!privacyIsLive ? (
            <Note tone="info">
              <T>خروجی داده و حذف قطعی روی سرور انجام می‌شوند و در حالت دادهٔ محلی در دسترس نیستند.</T>
            </Note>
          ) : (
            <div className="grid gap-3">
              <div className="glass-sm p-2 flex items-center gap-2 flex-wrap">
                <div className="flex-1 min-w-0">
                  <div className="font-semibold text-sm"><T>خروجی همهٔ دادهٔ من</T></div>
                  <div className="text-xs text-muted">
                    <T>حساب، پروفایل، عضویت‌ها، طرح‌ها، تیکت‌ها، خریدها و رویدادهای حسابرسی — در یک فایل JSON.</T>
                  </div>
                </div>
                <Button variant="soft" icon="download" disabled={dataBusy === 'export'}
                  onClick={() => void downloadMyData()}>
                  <T>دانلود خروجی</T>
                </Button>
              </div>

              <SectionTitle icon="trash" title="حذف قطعی حساب"
                sub="برگشت‌ناپذیر — هویت شما ناشناس می‌شود" />
              <Note tone="warning">
                <T>رکوردهای مالی (تراکنش، فاکتور، لایسنس) و لاگ حسابرسی طبق الزام قانونی نگهداری می‌مانند، ولی هویت شما از آن‌ها جدا می‌شود: ایمیل، نام، موبایل و اطلاعات هویتی برای همیشه پاک می‌شوند.</T>
              </Note>

              {openRequest ? (
                <div className="glass-sm p-2 flex items-center gap-2 flex-wrap">
                  <div className="flex-1 min-w-0">
                    <Badge tone={openRequest.status === 'approved' ? 'danger' : 'warning'} dot>
                      {ERASURE_FA[openRequest.status] ?? openRequest.status}
                    </Badge>
                    {openRequest.scheduledForISO && (
                      <div className="text-xs text-muted mt-1">
                        <T>تاریخ اجرا:</T>{' '}
                        <span className="num">
                          {toFaDigits(new Date(openRequest.scheduledForISO).toLocaleDateString('fa-IR'))}
                        </span>
                      </div>
                    )}
                  </div>
                  <Button variant="soft" icon="x" disabled={dataBusy === 'erasure'}
                    onClick={() => void undoErasure(openRequest.id)}>
                    <T>لغو درخواست</T>
                  </Button>
                </div>
              ) : (
                <div className="grid gap-2">
                  <Field label="دلیل (اختیاری)" hint="برای بررسی مدیر سازمان ثبت می‌شود">
                    <Textarea rows={2} value={erasureReason}
                      onChange={(e) => setErasureReason(e.target.value)} />
                  </Field>
                  <div>
                    <Button variant="danger" icon="trash" disabled={dataBusy === 'erasure'}
                      onClick={() => void askErasure()}>
                      <T>درخواست حذف قطعی</T>
                    </Button>
                  </div>
                </div>
              )}

              {erasures.filter((r) => r !== openRequest).length > 0 && (
                <div className="text-xs text-muted">
                  <T>درخواست‌های پیشین:</T>{' '}
                  {erasures.filter((r) => r !== openRequest)
                    .map((r) => ERASURE_FA[r.status] ?? r.status).join('، ')}
                </div>
              )}
            </div>
          )}
        </Card>
      )}
    </div>
  );
}
