'use client';
import { useT } from '@/lib/i18n';
import { T } from '@/components/ui/T';
import { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Card, Empty, Field, Icon, Input, Note, SectionTitle, Select, Switch, Table } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useAppearance, APPEARANCE_DEFAULTS, FONT_OPTIONS } from '@/lib/store/app-store';
import { Tabs } from '@/components/ui';
import { TENANT_MODES } from '@/lib/generated/constants';
import { UPLOAD_PROFILES, extensionsOf, humanSize, type UploadProfile } from '@/lib/upload-limits';
import { GatewayPanel } from '@/components/settings/GatewayPanel';
import { DATA_MODE, api } from '@/lib/api/client';
import {
  TXN_STATUS_FA, gatewayIsLive, getPresets, listTransactions, txnTone,
  type BillingTransaction, type PresetCatalog,
} from '@/lib/api/gateway-service';
import { fmt, toFaDigits, toJalali } from '@/lib/format';

const ACCENTS = [
  { name: 'آبی برند', accent: '1E6BFF', accent2: '22C8FF' },
  { name: 'طلایی', accent: 'D4AF37', accent2: 'F5B041' },
  { name: 'فیروزه‌ای', accent: '16A2B8', accent2: '48C9B0' },
  { name: 'بنفش', accent: '8E7CC3', accent2: 'B39DDB' },
  { name: 'زمردی', accent: '2ECC71', accent2: '58D68D' },
  { name: 'قرمز', accent: 'E74C3C', accent2: 'EC7063' },
];

export default function SettingsPage() {
  const t = useT();
  const session = useAppStore((s) => s.session)!;
  const isSuper = session.role === 'super_admin';
  const [tab, setTab] = useState<'mine' | 'system'>('mine');
  const a = useAppearance();
  const setAppearance = useAppStore((s) => s.setAppearance);
  const reset = useAppStore((s) => s.reset);
  const db = useAppStore((s) => s.db);
  const toast = useAppStore((s) => s.toast);

  const exportAll = () => {
    const blob = new Blob([JSON.stringify(db, null, 2)], { type: 'application/json' });
    const el = document.createElement('a');
    el.href = URL.createObjectURL(blob);
    el.download = `qortex-backup-${new Date().toISOString().slice(0, 10)}.json`;
    el.click(); URL.revokeObjectURL(el.href);
    toast('پشتیبان JSON دانلود شد.', 'success');
  };

  return (
    <div className="grid gap-3">
      <PageHeader icon="settings" title={isSuper ? 'تنظیمات سیستم' : 'تنظیمات من'}
        sub={isSuper ? 'تنظیمات شخصی شما و پارامترهای سراسری پلتفرم' : 'این تنظیمات فقط برای حساب شماست، نه کل سازمان'} />

      {isSuper && (
        <Tabs active={tab} onChange={(k) => setTab(k as 'mine' | 'system')} tabs={[
          { key: 'mine', label: 'تنظیمات من', icon: 'palette' },
          { key: 'system', label: 'پارامترهای پلتفرم', icon: 'shield' },
        ]} />
      )}

      {isSuper && tab === 'system' && <SystemSettings />}

      {(!isSuper || tab === 'mine') && <><Card>
        <SectionTitle icon="palette" title="ظاهر" sub="تم، رنگ و اندازهٔ فونت" />
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
          <Field label="تم">
            <Select value={a.theme} onChange={(e) => setAppearance({ theme: e.target.value as any })}>
              <option value="light">{t('روشن')}</option><option value="dark">{t('تیره')}</option>
            </Select>
          </Field>
          <Field label="زبان">
            <Select value={a.lang} onChange={(e) => setAppearance({ lang: e.target.value as any })}>
              <option value="fa">{t('فارسی')}</option><option value="en">English</option>
            </Select>
          </Field>
          <Field label={`اندازهٔ فونت (${toFaDigits(Math.round(a.fontScale * 100))}٪)`}>
            <input type="range" min={0.85} max={1.3} step={0.05} value={a.fontScale}
              onChange={(e) => setAppearance({ fontScale: Number(e.target.value) })} className="w-full" />
          </Field>
        </div>

        <SectionTitle icon="file" title="قلم" sub="روی کل پنل اعمال می‌شود" />
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))' }}>
          {FONT_OPTIONS.map((f) => {
            const on = a.font === f.key;
            return (
              <button key={f.key} className="glass-sm p-2 text-start flex items-center gap-2"
                disabled={!f.available}
                title={f.available ? undefined : 'فایل این قلم روی سرور نیست'}
                style={{
                  ...(on ? { borderColor: 'rgb(var(--accent))', borderWidth: 2 } : undefined),
                  ...(f.available ? undefined : { opacity: 0.55, cursor: 'not-allowed' }),
                }}
                onClick={() => f.available && setAppearance({ font: f.key })}>
                {/* پیش‌نمایش با خودِ همان قلم — تنها راه دیدن تفاوت.
                    برای قلمِ نصب‌نشده عمداً از قلم جاری استفاده می‌کنیم:
                    وگرنه مرورگر فایل نبوده را می‌خواهد و ۴۰۴ می‌گیرد. */}
                <span style={{
                  fontFamily: f.available ? `'${f.key}', Tahoma, sans-serif` : 'inherit',
                  fontSize: 21, fontWeight: 700, lineHeight: 1.2,
                }}>
                  {f.available ? 'آ ب پ' : <Icon name="lock" size={19} />}
                </span>
                <span className="flex-1 min-w-0">
                  <span className="block font-semibold text-sm truncate">{t(f.label)}</span>
                  <span className="block text-faint" style={{ fontSize: 11 }}>{t(f.note)}</span>
                </span>
                {on && <Badge tone="accent">{t('فعال')}</Badge>}
              </button>
            );
          })}
        </div>
        {!FONT_OPTIONS.every((f) => f.available) && (
          <Note tone="info">
            <T>«ایران‌سنس» قلمی تجاری است و همراه سامانه توزیع نمی‌شود. اگر مجوزش را دارید، فایل IRANSansX.woff2 را در پوشهٔ public/fonts بگذارید تا فعال شود.</T>
          </Note>
        )}

        <SectionTitle icon="sparkles" title="رنگ تأکیدی" />
        <div className="flex gap-2 flex-wrap">
          {ACCENTS.map((c) => (
            <button key={c.name} className="glass-sm p-2 flex items-center gap-2"
              style={a.accent === c.accent ? { borderColor: `#${c.accent}`, borderWidth: 2 } : undefined}
              onClick={() => setAppearance({ accent: c.accent, accent2: c.accent2 })}>
              <span style={{ width: 22, height: 22, borderRadius: 7, background: `linear-gradient(135deg, #${c.accent}, #${c.accent2})` }} />
              <span className="text-sm">{c.name}</span>
            </button>
          ))}
          <Field label="رنگ دلخواه">
            <input type="color" value={`#${a.accent}`} onChange={(e) => setAppearance({ accent: e.target.value.slice(1) })}
              style={{ width: 46, height: 36, border: 'none', background: 'none', cursor: 'pointer' }} />
          </Field>
        </div>
        <Button variant="ghost" icon="refresh" className="mt-2" onClick={() => setAppearance(APPEARANCE_DEFAULTS)}><T>بازگشت به پیش‌فرض</T></Button>
      </Card>

      {/* v8.3.2: فقط حالت نمایشی — در سامانهٔ واقعی «پشتیبان JSON» فقط کش مرورگر بود و «بازنشانی دادهٔ دمو» گمراه‌کننده؛
          پشتیبان واقعی در صفحهٔ «پشتیبان‌گیری» است */}
      {DATA_MODE !== 'api' && <Card>
        <SectionTitle icon="download" title="داده‌ها" sub="در حالت دمو، همهٔ داده در مرورگر شماست" />
        <Note tone="warning">حالت دمو داده را در localStorage نگه می‌دارد. با اتصال به بک‌اند واقعی، این بخش به API منتقل می‌شود.</Note>
        <div className="flex gap-2 flex-wrap mt-2">
          <Button variant="soft" icon="download" onClick={exportAll}><T>دانلود پشتیبان JSON</T></Button>
          <Button variant="danger" icon="refresh" onClick={() => {
            if (!confirm('همهٔ داده‌های محلی پاک و به حالت اولیه برمی‌گردد. مطمئنید؟')) return;
            reset(); toast('داده‌ها بازنشانی شد.', 'info');
          }}><T>بازنشانی دادهٔ دمو</T></Button>
        </div>
      </Card>}</>}
    </div>
  );
}

/** مقدارهای واقعیِ سرور (GET /platform/effective-settings، v8.3.12) — فقط خواندنی */
interface ServerPolicy {
  session: { accessTokenMinutes: number; refreshTokenDays: number };
  lockout: { maxFailures: number; windowMinutes: number; firstLockMinutes: number; maxLockMinutes: number; captchaAfter: number };
  auditRetentionDays: number;
}

/* ══════════ پارامترهای سراسری پلتفرم (فقط سوپرادمین) ══════════
   این‌ها رفتار کل سامانه را عوض می‌کنند نه ظاهر یک حساب را — به همین
   دلیل از تنظیمات شخصی جدا شده‌اند. */
function SystemSettings() {
  /* فهرست ارائه‌دهنده‌ها و تراکنش‌ها از سرور می‌آیند. فهرست فیلدها
     عمداً اینجا تکرار نمی‌شود — منبعش `gateway_presets.py` است. */
  const [catalog, setCatalog] = useState<PresetCatalog | null>(null);
  const [presetsError, setPresetsError] = useState('');
  const [txns, setTxns] = useState<BillingTransaction[]>([]);

  const loadTransactions = useCallback(() => {
    if (!gatewayIsLive) return;
    void listTransactions().then(setTxns).catch(() => setTxns([]));
  }, []);

  useEffect(() => {
    if (!gatewayIsLive) return;
    let alive = true;
    void getPresets()
      .then((c) => { if (alive) setCatalog(c); })
      .catch((e) => { if (alive) setPresetsError(e instanceof Error ? e.message : 'فهرست ارائه‌دهنده‌ها خوانده نشد.'); });
    return () => { alive = false; };
  }, []);
  useEffect(() => { loadTransactions(); }, [loadTransactions]);

  const db = useAppStore((s) => s.db);
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);
  const set = (key: string, value: unknown) => commit((d) => { (d as Record<string, unknown>)[key] = value; });

  /* v8.3.12 (QX-BUG-06 و هم‌خانواده‌هایش): در حالت واقعی، نشست، قفل ورود، نگه‌داری داده، سقف آپلود، چنداجاره‌ای و
     «حالت تعمیر» فقط دادهٔ همین مرورگر را عوض می‌کردند و سرور هرگز خبردار نمی‌شد — «حالت تعمیر» پیام «سامانه بسته است»
     می‌داد در حالی که کاربران همچنان وارد می‌شدند، و «نگهداری لاگ حسابرسی» ۳۶۵ روز نشان می‌داد در حالی که سرور ۹۰ روز
     نگه می‌دارد. حالا در حالت واقعی مقدارِ واقعیِ سرور فقط‌خواندنی نشان داده می‌شود و کنترل‌های بی‌اثر دیده نمی‌شوند. */
  const live = DATA_MODE === 'api';
  const [policy, setPolicy] = useState<ServerPolicy | null>(null);
  useEffect(() => {
    if (!live) return;
    void api.get<ServerPolicy>('/platform/effective-settings')
      .then((r) => setPolicy(r && typeof r === 'object' && !Array.isArray(r) && r.session ? r : null))
      .catch(() => setPolicy(null));
  }, [live]);
  const n = (v: number | undefined) => (typeof v === 'number' && isFinite(v) ? toFaDigits(String(v)) : '—');

  return (
    <div className="grid gap-3">
      <Note tone="warning"><T>تغییر این مقادیر روی همهٔ سازمان‌ها اثر می‌گذارد. مقدارهای امنیتی را بدون دلیل شل نکنید.</T></Note>

      {live && (
        <Card>
          <SectionTitle icon="shield" title="نشست و امنیت" />
          <div data-testid="server-policy">
            <Note tone="info"><T>این مقدارها روی سرور تعیین می‌شوند و از این صفحه تغییر نمی‌کنند.</T></Note>
            <Table nowrapHead head={['پارامتر', 'مقدار']}>
              <tr><td className="font-semibold"><T>اعتبار هر نشست (دقیقه)</T></td><td className="num">{n(policy?.session.accessTokenMinutes)}</td></tr>
              <tr><td className="font-semibold"><T>ماندن در حساب بی ورود دوباره (روز)</T></td><td className="num">{n(policy?.session.refreshTokenDays)}</td></tr>
              <tr><td className="font-semibold"><T>تلاش ناموفق تا قفل (از یک شبکه)</T></td><td className="num">{n(policy?.lockout.maxFailures)}</td></tr>
              <tr><td className="font-semibold"><T>سؤال امنیتی پس از تلاش ناموفق</T></td><td className="num">{n(policy?.lockout.captchaAfter)}</td></tr>
              <tr><td className="font-semibold"><T>مدت قفل نخست (دقیقه)</T></td><td className="num">{n(policy?.lockout.firstLockMinutes)}</td></tr>
              <tr><td className="font-semibold"><T>بیشترین مدت قفل (دقیقه)</T></td><td className="num">{n(policy?.lockout.maxLockMinutes)}</td></tr>
              <tr><td className="font-semibold"><T>نگهداری لاگ حسابرسی (روز)</T></td><td className="num">{n(policy?.auditRetentionDays)}</td></tr>
            </Table>
          </div>
          <div className="glass-sm p-2 mt-2" data-testid="force2fa-live-note">
            <div className="font-semibold text-sm"><T>ورود دومرحله‌ای مدیران</T></div>
            <div className="text-xs text-muted">
              <T>برای مدیر پلتفرم همیشه اجباری است. هر سازمان برای مدیرانش از «کاربران و دسترسی‌ها ← امنیت سازمان» تصمیم می‌گیرد.</T>
            </div>
          </div>
        </Card>
      )}

      {!live && <>
      <Card>
        <SectionTitle icon="shield" title="نشست و امنیت" />
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
          <Field label="طول نشست (دقیقه)" hint="پس از این مدت بی‌فعالیتی، کاربر باید دوباره وارد شود">
            <Input ltr inputMode="numeric" value={db.sessionMinutes ?? 60} onChange={(e) => set('sessionMinutes', Number(e.target.value) || 60)} />
          </Field>
          <Field label="سقف تلاش ناموفق ورود" hint="پس از آن، حساب موقتاً قفل می‌شود">
            <Input ltr inputMode="numeric" value={db.maxLoginAttempts ?? 5} onChange={(e) => set('maxLoginAttempts', Number(e.target.value) || 5)} />
          </Field>
          <Field label="مدت قفل (دقیقه)">
            <Input ltr inputMode="numeric" value={db.lockMinutes ?? 10} onChange={(e) => set('lockMinutes', Number(e.target.value) || 10)} />
          </Field>
          {/* v8.3.10: این کلید فقط دادهٔ محلیِ مرورگر را عوض می‌کرد؛ در حالت واقعی جای آن راهنمای بالا (force2fa-live-note) است */}
          <div className="glass-sm p-2 flex items-center justify-between gap-2">
            <div>
              <div className="font-semibold text-sm"><T>اجبار ۲FA برای مدیران</T></div>
              <div className="text-xs text-muted"><T>مدیر سازمان و بالاتر</T></div>
            </div>
            <Switch checked={!!db.force2faForAdmins} onChange={(v) => set('force2faForAdmins', v)} />
          </div>
        </div>
      </Card>

      <Card>
        <SectionTitle icon="trash" title="نگهداری داده" />
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
          <Field label="نگهداری سطل‌زباله (روز)" hint="پس از آن، حذف قطعی می‌شود">
            <Input ltr inputMode="numeric" value={db.orgTrashSettings?.retentionDays ?? 30}
              onChange={(e) => commit((d) => { d.orgTrashSettings = { ...(d.orgTrashSettings ?? {}), retentionDays: Number(e.target.value) || 30 }; })} />
          </Field>
          <Field label="نگهداری لاگ حسابرسی (روز)">
            <Input ltr inputMode="numeric" value={db.auditRetentionDays ?? 365} onChange={(e) => set('auditRetentionDays', Number(e.target.value) || 365)} />
          </Field>
          <Field label="سقف حجم پشتیبان (MB)">
            <Input ltr inputMode="numeric" value={db.backupMaxMb ?? 500} onChange={(e) => set('backupMaxMb', Number(e.target.value) || 500)} />
          </Field>
        </div>
      </Card>
      </>}

      {/* ── سقف آپلود ──
          سیاست واقعی در `lib/upload-limits.ts` و قرینه‌اش در
          `apps/api/app/core/upload_limits.py` است و آزمون تطابق
          نگه‌شان می‌دارد. این کارت آن سیاست را *نشان* می‌دهد و اجازهٔ
          سخت‌گیرانه‌ترکردن می‌دهد.

          ⚠️ عمداً فقط پایین‌آوردن سقف ممکن است، نه بالا بردن: سقف
          بالاتر باید در سرور هم عوض شود وگرنه کاربر فایلی را انتخاب
          می‌کند که مرورگر می‌پذیرد و سرور رد می‌کند — بدترین حالت. */}
      <Card>
        <SectionTitle icon="upload" title="سقف حجم و فرمت آپلود"
          sub={live ? 'سیاست سرور — فقط نمایش' : 'سیاست پایه در سرور تعریف شده؛ اینجا فقط می‌توان سخت‌گیرانه‌ترش کرد'} />
        <Table nowrapHead head={['مورد', 'سقف پایه', 'سقف مؤثر', 'حداکثر فایل', 'فرمت مجاز']}>
          {(Object.values(UPLOAD_PROFILES) as UploadProfile[]).map((up) => {
            const override = live ? undefined : db.uploadOverrides?.[up.key];   // v8.3.12: سقف محلی فقط در حالت نمایشی
            const effective = Math.min(up.maxBytes, override?.maxBytes ?? up.maxBytes);
            return (
              <tr key={up.key}>
                <td className="font-semibold"><T>{up.label}</T></td>
                <td className="num text-muted">{toFaDigits(humanSize(up.maxBytes))}</td>
                <td style={{ maxWidth: 170 }}>
                  {live ? <span className="num">{toFaDigits(humanSize(up.maxBytes))}</span> : <>
                  <Input ltr inputMode="numeric" value={Math.round(effective / 1024)}
                    aria-label={`سقف ${up.label} به کیلوبایت`}
                    onChange={(e) => {
                      const kb = Math.max(1, Number(e.target.value) || 1);
                      const wanted = kb * 1024;
                      if (wanted > up.maxBytes) {
                        toast(`سقف پایه ${humanSize(up.maxBytes)} است. برای بالاتر بردن باید سرور هم عوض شود.`, 'error');
                        return;
                      }
                      commit((d: any) => {
                        d.uploadOverrides = { ...(d.uploadOverrides ?? {}),
                          [up.key]: { ...(d.uploadOverrides?.[up.key] ?? {}), maxBytes: wanted } };
                      });
                    }} />
                  <div className="text-faint" style={{ fontSize: 10 }}><T>کیلوبایت</T></div>
                  </>}
                </td>
                <td className="num">{toFaDigits(String(up.maxFiles))}</td>
                <td className="en text-xs text-muted">{extensionsOf(up).join(' ')}</td>
              </tr>
            );
          })}
        </Table>
        <Note tone="info">
          <T>فرمت‌های اجرایی و ماکرودار (xlsx، docx، zip، svg) عمداً بسته‌اند. پسوند فایل هم بررسی می‌شود، نه فقط نوع اعلام‌شدهٔ مرورگر — پس فایل exe با نوع جعلیِ PDF هم رد می‌شود.</T>
        </Note>
      </Card>

      {/* ── درگاه پیامک و درگاه پرداخت ──

          ⚠️ این دو پنل تا دیروز *ظاهری* بودند: هرچه سوپرادمین وارد
          می‌کرد در localStorage می‌نشست و به سرور نمی‌رسید، و دکمه‌های
          «تست» فقط یک پیام سبز نشان می‌دادند بدون اینکه چیزی بفرستند.
          یعنی مالک فکر می‌کرد درگاه تنظیم شده، تا اولین پرداخت واقعی.

          حالا هر دو به `/licensing/admin/*` وصل‌اند: پیکربندی روی سرور
          رمزنگاری می‌شود، آزمون واقعاً درخواست می‌زند، و جدول تراکنش‌ها
          از جدول واقعی پرداخت‌ها می‌آید نه از دادهٔ نمونه. */}
      {!gatewayIsLive ? (
        <Card>
          <SectionTitle icon="card" title="درگاه پرداخت و سرویس پیامک" />
          <Note tone="warning">
            <T>این دو تنظیم روی سرور ذخیره می‌شوند و در حالت دادهٔ محلی در دسترس نیستند.</T>
          </Note>
        </Card>
      ) : presetsError ? (
        <Card>
          <SectionTitle icon="card" title="درگاه پرداخت و سرویس پیامک" />
          <Note tone="danger">{presetsError}</Note>
        </Card>
      ) : catalog && (
        <>
          <GatewayPanel
            kind="sms" catalog={catalog} icon="message"
            title="درگاه پیامک پلتفرم"
            sub="پیامک ورود، کد بازیابی و اعلان‌ها از همین سرویس ارسال می‌شود"
            intro="هیچ سرویس پیامکی فعال نیست — تا وقتی یکی فعال نشود، «ارسال کد بازیابی» و ورود با پیامک کار نمی‌کنند." />

          <GatewayPanel
            kind="payment" catalog={catalog} icon="card"
            title="درگاه پرداخت پلتفرم"
            sub="برای صورتحساب صدور و تمدید لایسنس سازمان‌ها"
            intro="هیچ درگاه پرداختی فعال نیست — تا وقتی یکی فعال نشود، خرید و تمدید لایسنس با خطای «درگاه فعالی نیست» رد می‌شود."
            onChanged={loadTransactions} />

          <Card>
            <SectionTitle icon="trend" title="تراکنش‌های صورتحساب"
              sub="پرداخت‌های واقعی سازمان‌ها بابت صدور و تمدید لایسنس"
              action={<Button size="sm" variant="ghost" icon="refresh"
                onClick={loadTransactions}><T>تازه‌سازی</T></Button>} />
            <Table nowrapHead head={['سازمان', 'پلن', 'مبلغ (ریال)', 'وضعیت', 'تاریخ', 'شناسهٔ پیگیری']}
              empty={<Empty icon="card" title="هنوز تراکنشی ثبت نشده"
                hint="با اولین خرید لایسنس، تراکنش‌ها اینجا می‌آیند." />}>
              {txns.map((t) => (
                <tr key={t.id}>
                  <td className="font-semibold">{t.org}</td>
                  <td><Badge tone="accent">{t.plan}</Badge></td>
                  <td className="num">{toFaDigits(fmt(t.amountRial))}</td>
                  <td><Badge tone={txnTone(t.status)} dot>{TXN_STATUS_FA[t.status] ?? t.status}</Badge></td>
                  <td className="num text-muted">{t.createdAtISO ? toJalali(t.createdAtISO) : '—'}</td>
                  <td className="num text-faint en">{t.reference ?? '—'}</td>
                </tr>
              ))}
            </Table>
          </Card>
        </>
      )}

      {!live && <>
      <Card>
        <SectionTitle icon="building2" title="چنداجاره‌ای" sub="حالت پیش‌فرض استقرار سازمان‌های جدید" />
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
          <Field label="دامنهٔ پلتفرم">
            <Input ltr value={db.platformDomain ?? ''} onChange={(e) => set('platformDomain', e.target.value)} />
          </Field>
          <Field label="حالت پیش‌فرض">
            <Select value={db.defaultTenantMode ?? 'subdomain'} onChange={(e) => set('defaultTenantMode', e.target.value)}>
              {Object.entries(TENANT_MODES ?? {}).map(([k, v]: [string, any]) => (
                <option key={k} value={k}>{v?.label ?? k}</option>
              ))}
            </Select>
          </Field>
        </div>
      </Card>

      <Card>
        <SectionTitle icon="alert" title="حالت تعمیر" sub="ورود کاربران بسته می‌شود، سوپرادمین همچنان دسترسی دارد" />
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <Switch checked={!!db.maintenanceMode} label={db.maintenanceMode ? 'فعال — سامانه بسته است' : 'غیرفعال'}
            onChange={(v) => { set('maintenanceMode', v); toast(v ? 'حالت تعمیر فعال شد.' : 'حالت تعمیر خاموش شد.', 'info'); }} />
          {db.maintenanceMode ? <Badge tone="danger" dot><T>سامانه در حالت تعمیر</T></Badge> : <Badge tone="success" dot><T>در دسترس</T></Badge>}
        </div>
        <Field label="پیام نمایشی" className="mt-2">
          <Input value={db.maintenanceMessage ?? ''} placeholder="به‌زودی برمی‌گردیم" onChange={(e) => set('maintenanceMessage', e.target.value)} />
        </Field>
      </Card>

      <Card>
        <SectionTitle icon="gauge" title="خلاصهٔ وضعیت" />
        <Table nowrapHead head={['پارامتر', 'مقدار']}>
          {([['سازمان‌ها', (db.orgs ?? []).length], ['کاربران', (db.users ?? []).length],
             ['لایسنس‌ها', (db.licenses ?? []).length], ['طرح‌ها', (db.proposals ?? []).length],
             ['قوانین اعتبارسنجی', (db.validationRules ?? []).length]] as [string, number][]).map(([k, v]) => (
            <tr key={k}><td className="font-semibold"><T>{k}</T></td><td className="num">{toFaDigits(String(v))}</td></tr>
          ))}
        </Table>
      </Card>
      </>}
    </div>
  );
}
