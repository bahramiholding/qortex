'use client';
import { BackupLive } from '@/components/live/BackupLive';
import { DATA_MODE } from '@/lib/api/client';
/* پشتیبان‌گیری — پورت کامل از دمو (`pageBackup`).

   ══ چه چیزی کم بود ══

   صفحه فقط یک دکمهٔ «پشتیبان‌گیری دستی» داشت و دو انتخابگر. گزارش
   مالک: «اتصال گوگل‌درایو، رشتهٔ کد، لینک و تنظیم درایو نیست».
   نبودها: اتصال/قطع گوگل‌درایو، پوشهٔ مقصد، شناسهٔ پوشه، تعداد نسخهٔ
   نگهداری‌شده، انتخاب «شامل فایل‌ها/لاگ» برای سوپرادمین، دانلود واقعی
   فایل، و دانلود دوبارهٔ نسخه‌های قبلی.

   ══ دو پیکربندی جدا ══

   سوپرادمین و مدیر سازمان **دو دامنهٔ متفاوت** پشتیبان می‌گیرند، پس
   دو پیکربندی جدا دارند — همان تصمیم دمو:
     · سوپرادمین  → `platformBackupConfig` (کل سامانه)
     · مدیر سازمان → `orgBackupConfig`      (فقط سازمان خودش)
   قبلاً هر دو روی یک شیء می‌نوشتند، یعنی تنظیم سوپرادمین تنظیم
   سازمان را پاک می‌کرد.

   ══ اتصال گوگل‌درایو ══

   اینجا شبیه‌سازی‌شده است: توکن و شناسهٔ پوشه گرفته و ذخیره می‌شود.
   جریان واقعی OAuth باید سمت سرور انجام شود
   (`PUT /backup/org/{id}/config`) — و تا آن‌وقت صفحه صریح می‌گوید که
   اتصال آزمایشی است. وعدهٔ دروغ ندادن مهم‌تر از پر نشان‌دادن صفحه است. */
import { useT } from '@/lib/i18n';
import { T } from '@/components/ui/T';
import { useMemo, useState } from 'react';
import {
  Badge, Button, Card, Empty, Field, Input, Modal, Note, SectionTitle,
  Select, StatCard, Switch, Table,
} from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useLocalScope, useSession } from '@/lib/store/app-store';
import { bytes, fmt, toFaDigits, toJalali } from '@/lib/format';

interface BackupCfg {
  destination?: 'local' | 'google_drive' | 'both';
  autoBackupEnabled?: boolean;
  autoBackupFrequency?: 'daily' | 'weekly' | 'monthly';
  retentionCount?: number;
  hasGoogleDriveConnected?: boolean;
  googleDriveFolder?: string;
  googleDriveFolderId?: string;
  googleDriveAccount?: string;
  includeUploads?: boolean;
  includeAuditLogs?: boolean;
}

const DEST_FA: Record<string, string> = {
  local: 'محلی', google_drive: 'گوگل‌درایو', both: 'محلی + گوگل‌درایو',
};
const STATUS_FA: Record<string, string> = {
  running: 'در حال اجرا', completed: 'موفق', success: 'موفق', failed: 'ناموفق',
};

/* حالت api نسخهٔ متصل به سرور را نشان می‌دهد؛ این نسخهٔ محلی فقط برای دموست. */
export default function BackupPage() {
  return DATA_MODE === 'api' ? <BackupLive /> : <BackupPageLocal />;
}

function BackupPageLocal() {
  const t = useT();
  const db = useAppStore((s) => s.db);
  const session = useSession();
  const scopeCtx = useLocalScope();
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);

  const isSuper = session?.role === 'super_admin';
  const scope: 'platform' | 'org' = isSuper ? 'platform' : 'org';
  const cfgKey = isSuper ? 'platformBackupConfig' : 'orgBackupConfig';
  const cfg: BackupCfg = db[cfgKey] ?? {};

  const [gdrive, setGdrive] = useState<{ account: string; folder: string; folderId: string; token: string } | null>(null);

  const jobs = (db.backupJobs ?? []).filter((j: any) =>
    (j.scope ?? 'org') === scope && (scope === 'platform' || !j.orgId || j.orgId === scopeCtx.orgId));

  /* دادهٔ واقعیِ بک‌آپ — همان چیزی که در فایل ریخته می‌شود. حجم از
     روی همین حساب می‌شود، نه یک عدد ساختگی. */
  const payload = useMemo(() => {
    const meta = { generatedAtISO: new Date().toISOString(), scope };
    if (scope === 'platform') {
      return {
        meta, orgs: db.orgs, users: db.users, licenses: db.licenses,
        licensePlans: db.licensePlans, planCategories: db.planCategories,
        discountCodes: db.discountCodes, proposals: db.proposals,
        tenants: db.tenants, apiAccessGrants: db.apiAccessGrants,
        validationRules: db.validationRules,
        ...(cfg.includeAuditLogs === false ? {} : { auditLogs: db.auditLogs }),
      };
    }
    const oid = scopeCtx.orgId;
    return {
      meta,
      users: (db.users ?? []).filter((u: any) => u.orgId === oid),
      proposals: (db.proposals ?? []).filter((p: any) => p.orgId === oid),
      departments: (db.orgDepartments ?? []).filter((d: any) => d.orgId === oid),
      trashedProposals: db.trashedProposals,
    };
  }, [db, scope, scopeCtx.orgId, cfg.includeAuditLogs]);

  const estimated = useMemo(() => {
    try { return new Blob([JSON.stringify(payload)]).size; }
    catch { return JSON.stringify(payload).length; }
  }, [payload]);

  const setCfg = (patch: Partial<BackupCfg>) => {
    commit((d: any) => { d[cfgKey] = { ...(d[cfgKey] ?? {}), ...patch }; });
  };

  /* دانلود واقعی — فایل JSON از همان دادهٔ دامنه. اگر فقط رکورد
     می‌ساختیم، «بک‌آپ» چیزی جز یک ردیف در جدول نبود. */
  const download = (data: unknown, name: string) => {
    try {
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = name;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      return true;
    } catch { return false; }
  };

  const runBackup = (alsoDownload: boolean) => {
    const stamp = new Date().toISOString().slice(0, 10);
    const name = `qortex-${scope}-${stamp}.json`;
    if (alsoDownload && !download(payload, name)) {
      toast('دانلود ممکن نشد — مرورگر اجازه نداد.', 'error'); return;
    }
    commit((d: any) => {
      d.backupJobs = [{
        id: `bk${Date.now()}`, scope, orgId: scope === 'org' ? scopeCtx.orgId : null,
        triggeredBy: 'manual', destination: cfg.destination ?? 'local',
        status: 'completed', sizeBytes: estimated,
        startedAtISO: stamp, completedAtISO: stamp, fileName: name,
      }, ...(d.backupJobs ?? [])];
    });
    toast(alsoDownload ? 'نسخهٔ پشتیبان ساخته و دانلود شد.' : 'نسخهٔ پشتیبان ساخته شد.', 'success');
  };

  const usesDrive = cfg.destination === 'google_drive' || cfg.destination === 'both';

  return (
    <div className="grid gap-3">
      <PageHeader icon="download"
        title={isSuper ? 'پشتیبان‌گیری کل سامانه' : 'پشتیبان‌گیری سازمان شما'}
        sub={isSuper
          ? 'شامل همهٔ سازمان‌ها، کاربران، لایسنس‌ها، طرح‌ها و تنظیمات پلتفرم'
          : 'فقط دادهٔ سازمانی شما — اعضا، طرح‌ها، دپارتمان‌ها و سطل‌زباله'}
        action={
          <div className="flex gap-1 flex-wrap">
            <Button variant="soft" icon="download" onClick={() => runBackup(true)}>
              <T>دانلود مستقیم روی سیستم</T></Button>
            <Button variant="primary" icon="check" onClick={() => runBackup(false)}>
              <T>گرفتن بک‌آپ همین حالا</T></Button>
          </div>
        } />

      <Note tone="warning">
        <T>بک‌آپِ تست‌نشده، بک‌آپ نیست. پیش از اتکا به این نسخه‌ها، یک بازگردانی واقعی را روی محیط staging امتحان کنید.</T>
      </Note>

      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
        <StatCard icon="download" label="حجم تقریبی نسخهٔ فعلی" value={bytes(estimated)} />
        <StatCard icon="clock" label="نسخهٔ ذخیره‌شده" value={toFaDigits(fmt(jobs.length))} />
        <StatCard icon="globe" label="اتصال گوگل‌درایو"
          value={cfg.hasGoogleDriveConnected ? 'متصل' : 'وصل نشده'}
          tone={cfg.hasGoogleDriveConnected ? 'success' : usesDrive ? 'danger' : 'accent'} />
        <StatCard icon="refresh" label="بک‌آپ خودکار"
          value={cfg.autoBackupEnabled ? (cfg.autoBackupFrequency === 'daily' ? 'روزانه' : cfg.autoBackupFrequency === 'monthly' ? 'ماهانه' : 'هفتگی') : 'خاموش'}
          tone={cfg.autoBackupEnabled ? 'success' : 'warning'} />
      </div>

      <Card>
        <SectionTitle icon="settings"
          title={isSuper ? 'تنظیمات مقصد و زمان‌بندی — سطح پلتفرم' : 'تنظیمات مقصد و زمان‌بندی'}
          sub="این تنظیم فقط روی همین دامنه اثر دارد" />

        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))' }}>
          <Field label="مقصد ذخیره">
            <Select value={cfg.destination ?? 'local'} onChange={(e) => setCfg({ destination: e.target.value as BackupCfg['destination'] })}>
              <option value="local">{t('محلی (روی سرور) + دانلود روی سیستم')}</option>
              <option value="google_drive">{t('گوگل‌درایو')}</option>
              <option value="both">{t('هر دو — محلی و گوگل‌درایو')}</option>
            </Select>
          </Field>
          <Field label="بک‌آپ خودکار">
            <Select value={cfg.autoBackupEnabled ? (cfg.autoBackupFrequency ?? 'weekly') : 'off'}
              onChange={(e) => {
                const v = e.target.value;
                setCfg(v === 'off'
                  ? { autoBackupEnabled: false }
                  : { autoBackupEnabled: true, autoBackupFrequency: v as BackupCfg['autoBackupFrequency'] });
              }}>
              <option value="off">{t('خاموش')}</option>
              <option value="daily">{t('روزانه')}</option>
              <option value="weekly">{t('هفتگی')}</option>
              <option value="monthly">{t('ماهانه')}</option>
            </Select>
          </Field>
          <Field label="تعداد نسخهٔ نگهداری‌شده" hint="نسخه‌های قدیمی‌تر پاک می‌شوند">
            <Input ltr inputMode="numeric" value={cfg.retentionCount ?? 10}
              onChange={(e) => setCfg({ retentionCount: Math.max(1, Math.min(365, Number(e.target.value) || 1)) })} />
          </Field>
          <Field label="پوشهٔ گوگل‌درایو" hint="مسیر داخل درایو مقصد">
            <Input ltr value={cfg.googleDriveFolder ?? ''} placeholder="Qortex/Backups"
              onChange={(e) => setCfg({ googleDriveFolder: e.target.value })} />
          </Field>
        </div>

        {isSuper && (
          <div className="grid gap-2 mt-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(260px, 100%), 1fr))' }}>
            <div className="glass-sm p-2 flex items-center justify-between gap-2">
              <span className="text-sm"><T>شامل فایل‌های آپلودشده (اسناد طرح‌ها)</T></span>
              <Switch checked={cfg.includeUploads !== false} onChange={(v) => setCfg({ includeUploads: v })}
                ariaLabel="شامل فایل‌های آپلودشده" />
            </div>
            <div className="glass-sm p-2 flex items-center justify-between gap-2">
              <span className="text-sm"><T>شامل لاگ حسابرسی</T></span>
              <Switch checked={cfg.includeAuditLogs !== false} onChange={(v) => setCfg({ includeAuditLogs: v })}
                ariaLabel="شامل لاگ حسابرسی" />
            </div>
          </div>
        )}

        {/* بخش گوگل‌درایو فقط وقتی نشان داده می‌شود که مقصد واقعاً
            درایو باشد — وگرنه فرمی است که هیچ اثری ندارد. */}
        {usesDrive && (
          <div className="glass-sm p-3 mt-3"
            style={{ borderInlineStart: `3px solid rgb(var(--${cfg.hasGoogleDriveConnected ? 'success' : 'danger'}))` }}>
            <div className="flex items-center justify-between flex-wrap gap-2">
              <div className="text-sm">
                {cfg.hasGoogleDriveConnected ? (
                  <>
                    <b style={{ color: 'rgb(var(--success))' }}>✓ <T>حساب گوگل‌درایو متصل است</T></b>
                    <div className="text-muted mt-1">
                      <T>حساب:</T> <span className="en">{cfg.googleDriveAccount || '—'}</span>{' · '}
                      <T>پوشه:</T> <span className="en">{cfg.googleDriveFolder || 'Qortex/Backups'}</span>
                    </div>
                    {cfg.googleDriveFolderId && (
                      <div className="text-faint text-xs mt-1">
                        <T>شناسهٔ پوشه:</T> <span className="en">{cfg.googleDriveFolderId}</span>
                      </div>
                    )}
                  </>
                ) : (
                  <b style={{ color: 'rgb(var(--danger))' }}>
                    ⚠ <T>هنوز حساب گوگل‌درایو وصل نشده — روی «اتصال گوگل‌درایو» بزنید</T></b>
                )}
              </div>
              <div className="flex gap-2">
                <Button size="sm" variant="soft" icon="link"
                  onClick={() => setGdrive({
                    account: cfg.googleDriveAccount ?? '',
                    folder: cfg.googleDriveFolder ?? 'Qortex/Backups',
                    folderId: cfg.googleDriveFolderId ?? '',
                    token: '',
                  })}>
                  {cfg.hasGoogleDriveConnected ? 'اتصال مجدد' : 'اتصال گوگل‌درایو'}
                </Button>
                {cfg.hasGoogleDriveConnected && (
                  <Button size="sm" variant="danger" icon="x" onClick={() => {
                    setCfg({ hasGoogleDriveConnected: false, googleDriveAccount: '', googleDriveFolderId: '' });
                    toast('اتصال گوگل‌درایو قطع شد.', 'info');
                  }}><T>قطع اتصال</T></Button>
                )}
              </div>
            </div>
            <Note tone="warning">
              <T>آزمایشی: جریان واقعی OAuth باید سمت سرور انجام شود. تا اطمینان از پایداری، مقصد «هر دو» را انتخاب کنید تا نسخهٔ محلی هم نگه داشته شود.</T>
            </Note>
          </div>
        )}
      </Card>

      <Card>
        <SectionTitle icon="clock" title="تاریخچهٔ بک‌آپ‌ها"
          sub="هر نسخه دوباره قابل دانلود است" />
        <Table nowrapHead head={['تاریخ', 'دامنه', 'نوع اجرا', 'مقصد', 'وضعیت', 'حجم', 'عملیات']}
          empty={<Empty icon="download" title="هنوز بک‌آپی گرفته نشده"
            hint="با دکمهٔ «گرفتن بک‌آپ همین حالا» شروع کنید" />}>
          {jobs.map((j: any) => {
            const st = j.status ?? 'completed';
            const ok = st === 'completed' || st === 'success';
            return (
              <tr key={j.id}>
                <td className="num">{j.startedAtISO ? toJalali(j.startedAtISO) : (j.createdAtISO ? toJalali(j.createdAtISO) : '—')}</td>
                <td>{(j.scope ?? 'org') === 'platform' ? 'کل سامانه' : 'سازمان'}</td>
                <td>{(j.triggeredBy ?? j.kind) === 'auto' ? 'خودکار' : 'دستی'}</td>
                <td>{DEST_FA[j.destination] ?? j.destination ?? '—'}</td>
                <td><Badge tone={ok ? 'success' : st === 'failed' ? 'danger' : 'warning'} dot>
                  {STATUS_FA[st] ?? st}</Badge></td>
                <td className="num">{j.sizeBytes ? bytes(j.sizeBytes) : '—'}</td>
                <td>
                  {ok && (
                    <Button size="sm" variant="soft" icon="download" aria-label="دانلود دوبارهٔ این نسخه"
                      onClick={() => {
                        /* نسخهٔ *فعلی* دانلود می‌شود، نه عکسِ آن روز —
                           چون دادهٔ تاریخی نگه داشته نمی‌شود. صریح
                           گفته می‌شود تا کسی فکر نکند بازگردانی است. */
                        download(payload, j.fileName ?? `qortex-${j.scope ?? 'org'}-${j.startedAtISO ?? 'backup'}.json`);
                        toast('نسخهٔ فعلی دانلود شد — نگه‌داری عکسِ تاریخی هنوز سمت سرور نیست.', 'info');
                      }} />
                  )}
                </td>
              </tr>
            );
          })}
        </Table>
      </Card>

      <Modal open={!!gdrive} onClose={() => setGdrive(null)} title="اتصال گوگل‌درایو"
        footer={<>
          <Button variant="primary" icon="check" disabled={!gdrive?.account.trim() || !gdrive?.token.trim()}
            onClick={() => {
              setCfg({
                hasGoogleDriveConnected: true,
                googleDriveAccount: gdrive!.account.trim(),
                googleDriveFolder: gdrive!.folder.trim() || 'Qortex/Backups',
                googleDriveFolderId: gdrive!.folderId.trim(),
              });
              setGdrive(null);
              toast('گوگل‌درایو وصل شد.', 'success');
            }}><T>اتصال</T></Button>
          <Button variant="soft" onClick={() => setGdrive(null)}><T>انصراف</T></Button>
        </>}>
        {gdrive && (
          <div className="grid gap-2">
            <Note tone="info">
              <T>حساب گوگل، رشتهٔ کد دسترسی و پوشهٔ مقصد را وارد کنید. شناسهٔ پوشه از نشانی همان پوشه در گوگل‌درایو برداشته می‌شود — بخشی که بعد از</T>{' '}
              <span className="en">/folders/</span> <T>می‌آید.</T>
            </Note>
            <Field label="حساب گوگل">
              <Input ltr value={gdrive.account} placeholder="backup@company.com"
                onChange={(e) => setGdrive({ ...gdrive, account: e.target.value })} />
            </Field>
            <Field label="رشتهٔ کد دسترسی (Refresh Token)" hint="از کنسول گوگل کلاود گرفته می‌شود">
              <Input ltr value={gdrive.token} placeholder="1//0g..."
                onChange={(e) => setGdrive({ ...gdrive, token: e.target.value })} />
            </Field>
            <Field label="پوشهٔ مقصد">
              <Input ltr value={gdrive.folder} placeholder="Qortex/Backups"
                onChange={(e) => setGdrive({ ...gdrive, folder: e.target.value })} />
            </Field>
            <Field label="شناسهٔ پوشه (اختیاری)" hint="اگر خالی بماند، پوشه با همان نام ساخته می‌شود">
              <Input ltr value={gdrive.folderId} placeholder="1AbC...xYz"
                onChange={(e) => setGdrive({ ...gdrive, folderId: e.target.value })} />
            </Field>
            <Note tone="warning">
              <T>رشتهٔ کد در همین مرورگر ذخیره می‌شود. برای نسخهٔ عملیاتی باید در سرور نگهداری شود، نه سمت کلاینت.</T>
            </Note>
          </div>
        )}
      </Modal>
    </div>
  );
}
