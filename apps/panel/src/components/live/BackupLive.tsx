'use client';
/* پشتیبان‌گیری در حالت api — به سرور وصل (apps/api/app/routers/backup.py).

   سوپرادمین: پشتیبان کل سامانه (POST/GET /backup/platform). مدیر سازمان: فقط سازمان خودش
   (POST/GET /backup/org/{id}) و پیکربندی پشتیبان خودکار (PUT /backup/org/{id}/config).
   دانلود فقط با توکن (GET /backup/{job}/download) — هیچ نشانی عمومی ساخته نمی‌شود.
   گوگل‌درایو: OAuth سمت سرور (GET …/google-drive/connect → صفحهٔ رضایت گوگل → /backup/google-drive/callback
   → بازگشت به همین صفحه با ?gdrive=connected). نسخهٔ محلی همیشه می‌ماند؛ درایو نسخهٔ دوم است.
   پشتیبانِ کامل پایگاه داده (رمزنگاری‌شده) جداست: sudo bash backup.sh روی سرور. */
import { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Card, Empty, Note, SectionTitle, Switch, Table } from '@/components/ui';
import { T } from '@/components/ui/T';
import { PageHeader } from '@/components/shell/PageHeader';
import { API_BASE, ApiError, api, ensureAccessToken } from '@/lib/api/client';
import { useAppStore } from '@/lib/store/app-store';
import { bytes, toJalali } from '@/lib/format';

interface Job { id: string; scope: string; status: string; size_bytes: number | null; started_at: string; completed_at: string | null; error_message: string | null; triggered_by: string; google_drive_file_id?: string | null }
interface Cfg {
  auto_backup_enabled: boolean; auto_backup_frequency: string; destination: string; has_google_drive_connected: boolean;
  google_drive_account?: string | null; google_drive_available?: boolean;
  /* مهاجرت ۰۲۹: expires_at پر = برنامهٔ گوگل در حالت Testing (توکن ۷ روزه)؛ needs_reconnect = توکن باطل شد */
  google_drive_connected_at?: string | null; google_drive_expires_at?: string | null;
  google_drive_last_error?: string | null; google_drive_needs_reconnect?: boolean;
}

/* پیام کاربر کوتاه و بدون جزئیات فنی؛ راهنمای مدیر سرور (انتشار برنامهٔ OAuth) در apps/api/.env.example است */
const TESTING_HELP = 'این اتصال موقت است و پس از این تاریخ باید دوباره وصل شوید. برای اتصال دائمی با پشتیبانی تماس بگیرید.';

export function BackupLive() {
  const session = useAppStore((s) => s.session)!;
  const toast = useAppStore((s) => s.toast);
  const isSuper = session.role === 'super_admin';
  const base = isSuper ? '/backup/platform' : `/backup/org/${session.orgId}`;
  /* تنظیم پشتیبان خودکار و گوگل‌درایو فقط برای سازمان است (سرور برای platform چنین مسیری ندارد) */
  const orgBase = `/backup/org/${session.orgId}`;
  const [jobs, setJobs] = useState<Job[] | null>(null);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [cfg, setCfg] = useState<Cfg | null>(null);

  const load = useCallback(async () => {
    setError('');
    try {
      setJobs(await api.get<Job[]>(base));
      if (!isSuper && session.orgId) setCfg(await api.get<Cfg>(`${orgBase}/config`));
    } catch (e) { setJobs([]); setError((e as ApiError).message); }
  }, [base, isSuper, session.orgId]);
  useEffect(() => { void load(); }, [load]);

  /* بازگشت از صفحهٔ رضایت گوگل: ?gdrive=connected|error&msg=… */
  useEffect(() => {
    const q = new URLSearchParams(window.location.search);
    const st = q.get('gdrive');
    if (!st) return;
    const msg = q.get('msg') ?? '';
    const ok = st === 'connected' || st === 'connected_testing';
    toast(ok ? `گوگل‌درایو وصل شد${msg ? ` (${msg})` : ''} — پشتیبان‌ها از این پس در درایو هم ذخیره می‌شوند.${st === 'connected_testing' ? ' هشدار: این اتصال ۷ روزه است (حالت Testing گوگل).' : ''}` : `اتصال گوگل‌درایو ناموفق بود: ${msg}`,
      ok ? (st === 'connected_testing' ? 'info' : 'success') : 'error');
    window.history.replaceState(null, '', window.location.pathname);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const run = async () => {
    setBusy('run'); setError('');
    try { await api.post(base); toast('پشتیبان ساخته شد.', 'success'); await load(); }
    catch (e) { setError((e as ApiError).message); }
    finally { setBusy(''); }
  };
  const download = async (j: Job) => {
    setBusy(j.id);
    try {
      const res = await fetch(`${API_BASE}/backup/${j.id}/download`, { headers: { Authorization: `Bearer ${(await ensureAccessToken()) ?? ''}` } });
      if (!res.ok) throw new Error((await res.json().catch(() => ({})))?.detail || `خطا (${res.status})`);
      const url = URL.createObjectURL(await res.blob());
      const a = document.createElement('a'); a.href = url; a.download = `qortex-backup-${j.scope}-${j.started_at.slice(0, 10)}.json`; a.click();
      URL.revokeObjectURL(url);
    } catch (e) { toast((e as Error).message, 'error'); }
    finally { setBusy(''); }
  };
  /* قبلاً destination همیشه 'local' فرستاده می‌شد — هر بار روشن/خاموش‌کردن پشتیبان خودکار، درایو را قطع می‌کرد */
  const saveCfg = async (patch: Partial<Cfg>, okMsg: string) => {
    if (!cfg) return;
    const next = { ...cfg, ...patch };
    setCfg(next);
    try {
      setCfg(await api.put<Cfg>(`${orgBase}/config`, { destination: next.destination, auto_backup_enabled: next.auto_backup_enabled, auto_backup_frequency: next.auto_backup_frequency }));
      toast(okMsg, 'success');
    } catch (e) { toast((e as ApiError).message, 'error'); void load(); }
  };
  const connectDrive = async () => {
    setBusy('gdrive');
    try {
      const r = await api.get<{ auth_url: string }>(`${orgBase}/google-drive/connect`);
      window.location.assign(r.auth_url);   // صفحهٔ رضایت گوگل؛ بازگشت به همین صفحه
    } catch (e) { toast((e as ApiError).message, 'error'); setBusy(''); }
  };
  const disconnectDrive = async () => {
    setBusy('gdrive');
    try { setCfg(await api.post<Cfg>(`${orgBase}/google-drive/disconnect`)); toast('اتصال گوگل‌درایو قطع شد.', 'info'); }
    catch (e) { toast((e as ApiError).message, 'error'); }
    finally { setBusy(''); }
  };

  if (!isSuper && !session.orgId) return <Card><Note tone="info"><T>برای پشتیبان‌گیری ابتدا سازمان بسازید.</T></Note></Card>;
  return (
    <div className="grid gap-3">
      <PageHeader icon="archive" title={isSuper ? 'پشتیبان کل سامانه' : 'پشتیبان سازمان'}
        sub={isSuper ? 'خروجی JSON داده‌های پلتفرم (بدون رمز و راز ورود دومرحله‌ای)' : 'خروجی JSON طرح‌ها، لایسنس‌ها و اعضای سازمان شما'} />
      {error && <Note tone="danger">{error}</Note>}
      <Card>
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <SectionTitle icon="save" title="پشتیبان‌ها" />
          <Button variant="primary" icon="save" loading={busy === 'run'} onClick={run}><T>ساخت پشتیبان الان</T></Button>
        </div>
        {jobs === null ? <div className="skeleton" style={{ height: 80 }} /> : jobs.length === 0 ? <Empty icon="archive" title="هنوز پشتیبانی ساخته نشده" /> : (
          <Table head={['تاریخ', 'وضعیت', 'حجم', 'نوع', '']}>
            {jobs.map((j) => (
              <tr key={j.id}>
                <td className="num">{toJalali(j.started_at)}</td>
                <td><Badge tone={j.status === 'completed' ? 'success' : j.status === 'failed' ? 'danger' : 'warning'}>{j.status === 'completed' ? 'کامل' : j.status === 'failed' ? 'ناموفق' : 'در جریان'}</Badge></td>
                <td className="num">{j.size_bytes ? bytes(j.size_bytes) : '—'}</td>
                <td>{j.triggered_by === 'manual' ? 'دستی' : 'خودکار'}{j.google_drive_file_id ? <> <Badge tone="accent">درایو</Badge></> : null}
                  {j.error_message && j.status === 'completed' ? <div className="text-xs" style={{ color: 'rgb(var(--warning))' }}>{j.error_message}</div> : null}</td>
                <td>{j.status === 'completed' && <Button size="sm" variant="ghost" icon="download" loading={busy === j.id} onClick={() => download(j)}><T>دانلود</T></Button>}</td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
      {!isSuper && cfg && (
        <Card>
          <SectionTitle icon="clock" title="پشتیبان خودکار" sub="در بازهٔ انتخاب‌شده خودکار ساخته می‌شود" />
          <div className="flex items-center gap-3 flex-wrap">
            <Switch checked={cfg.auto_backup_enabled} onChange={(v) => saveCfg({ auto_backup_enabled: v }, v ? 'پشتیبان خودکار روشن شد.' : 'پشتیبان خودکار خاموش شد.')} label="روشن" />
            {(['daily', 'weekly', 'monthly'] as const).map((f) => (
              <Button key={f} size="sm" variant={cfg.auto_backup_frequency === f ? 'primary' : 'ghost'} disabled={!cfg.auto_backup_enabled}
                onClick={() => saveCfg({ auto_backup_enabled: true, auto_backup_frequency: f }, 'بازهٔ پشتیبان خودکار ذخیره شد.')}>
                {f === 'daily' ? 'روزانه' : f === 'weekly' ? 'هفتگی' : 'ماهانه'}
              </Button>
            ))}
          </div>
        </Card>
      )}
      {!isSuper && cfg && (
        <Card data-testid="gdrive-card">
          <SectionTitle icon="upload" title="نسخهٔ دوم در گوگل‌درایو" sub="دسترسی فقط به پوشه و فایل‌هایی که خود کورتکس می‌سازد (drive.file)" />
          {!cfg.google_drive_available ? (
            <Note tone="info"><T>اتصال گوگل‌درایو روی این سامانه فعال نیست.</T></Note>
          ) : cfg.has_google_drive_connected ? (
            <div className="grid gap-2">
              <div className="flex items-center gap-2 flex-wrap">
                <Badge tone={cfg.google_drive_expires_at ? 'warning' : 'success'} dot>{cfg.google_drive_expires_at ? 'وصل (موقت)' : 'وصل'}</Badge>
                <span className="text-sm" dir="ltr">{cfg.google_drive_account || '—'}</span>
                {cfg.google_drive_connected_at && <span className="text-xs text-muted"><T>زمان اتصال:</T> <span className="num">{toJalali(cfg.google_drive_connected_at)}</span></span>}
              </div>
              {cfg.google_drive_expires_at && (
                <div data-testid="gdrive-testing-warning"><Note tone="warning">
                  <b><T>تاریخ باطل‌شدن این اتصال:</T> <span className="num">{toJalali(cfg.google_drive_expires_at)}</span></b>{' '}<T>{TESTING_HELP}</T>
                </Note></div>
              )}
              {cfg.google_drive_last_error && (
                <Note tone="danger"><T>آخرین بارگذاری در درایو ناموفق بود:</T> {cfg.google_drive_last_error}</Note>
              )}
              <div className="flex items-center gap-2 flex-wrap">
                <Button size="sm" variant={cfg.destination !== 'local' ? 'primary' : 'ghost'} onClick={() => saveCfg({ destination: 'both' }, 'پشتیبان‌ها روی سرور و گوگل‌درایو ذخیره می‌شوند.')}><T>سرور + گوگل‌درایو</T></Button>
                <Button size="sm" variant={cfg.destination === 'local' ? 'primary' : 'ghost'} onClick={() => saveCfg({ destination: 'local' }, 'پشتیبان‌ها فقط روی سرور ذخیره می‌شوند.')}><T>فقط سرور</T></Button>
                <Button size="sm" variant="danger" loading={busy === 'gdrive'} onClick={() => void disconnectDrive()}><T>قطع اتصال</T></Button>
              </div>
            </div>
          ) : (
            <div className="grid gap-2">
            {cfg.google_drive_needs_reconnect && (
              <div data-testid="gdrive-reconnect"><Note tone="danger">
                <b><T>اتصال گوگل‌درایو باطل شد و پشتیبان‌ها اکنون فقط روی سرور ذخیره می‌شوند.</T></b>{' '}
                {cfg.google_drive_last_error ?? ''}
              </Note></div>
            )}
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <span className="text-xs text-muted"><T>با اتصال، هر پشتیبان پس از ذخیره روی سرور، در پوشهٔ «Qortex Backups» درایو شما هم بارگذاری می‌شود.</T></span>
              <Button variant="primary" icon="link" loading={busy === 'gdrive'} onClick={() => void connectDrive()} data-testid="gdrive-connect"><T>{cfg.google_drive_needs_reconnect ? 'اتصال مجدد گوگل‌درایو' : 'اتصال گوگل‌درایو'}</T></Button>
            </div>
            </div>
          )}
        </Card>
      )}
      {isSuper && <Note tone="info"><T>پشتیبان کامل و رمزنگاری‌شدهٔ پایگاه داده جداگانه روی خود سرور ساخته می‌شود.</T></Note>}
    </div>
  );
}
