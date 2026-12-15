'use client';
/* وضعیت امنیتی سوپرادمین.

   ══ چه چیزی کم بود ══

   رویدادهای پرخطر فقط یک **عدد** بودند — «۳ رویداد پرخطر» و تمام.
   گزارش مالک: «ننوشته چه خطری؛ باید جزئیات و ابزار کنترل فوری باشد».
   دو اشکال جدا داشت:

   ۱) فقط `severity === 'HIGH'` شمرده می‌شد. رویدادهای `CRITICAL` —
      یعنی *جدی‌ترین‌ها* — اصلاً به حساب نمی‌آمدند.
   ۲) هیچ جدولی از خودِ رویدادها نبود، پس معلوم نبود چه شده، کِی، و
      توسط چه کسی.

   حالا جدول کامل رویدادها هست (زمان، اقدام، کاربر، سازمان، شدت، شرح)
   با فیلتر شدت، و یک نوار «کنترل فوری» که از روی همان رویداد اقدام
   می‌کند — نه اینکه سوپرادمین را به سه صفحهٔ دیگر بفرستد.

   ══ و یک اشکال بزرگ‌تر که بعداً پیدا شد ══

   همهٔ این‌ها روی **دادهٔ محلی** کار می‌کرد. «تعلیق حساب» فقط رکورد
   نمونهٔ داخل مرورگر را عوض می‌کرد و پیام سبز می‌داد؛ حسابِ واقعی
   روی سرور دست‌نخورده می‌ماند. این بدترین حالت است — سوپرادمین فکر
   می‌کند حمله را متوقف کرده. (همان تلهٔ «فرمی که به سرور وصل نیست»
   که یک بار در پنل درگاه گرفته شد.)

   حالا در حالت `api`:
     • رویدادها از `GET /admin/audit-logs` می‌آیند، با `user_id` و
       `org_id` واقعی — اقدام روی *شناسه* انجام می‌شود نه روی نام.
     • «تعلیق حساب» → `POST /user-mgmt/users/{id}/deactivate`
     • «قفل سازمان» → `POST /admin/crisis/lockdown-org/{id}`
     • چک‌لیست سخت‌سازی، ردیف‌های زنده‌اش را از
       `GET /auth/security-status` می‌گیرد نه از متنِ دست‌نویس.

   در حالت `mock` همان رفتار محلیِ قبلی می‌ماند و رابط صریح می‌گوید
   که اقدام‌ها فقط محلی‌اند. */
import { T } from '@/components/ui/T';
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Badge, Button, Card, Empty, Field, Modal, Note, Pagination, SectionTitle,
  Select, StatCard, Table, Textarea, rowNumber,
} from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore } from '@/lib/store/app-store';
import { fmt, toFaDigits } from '@/lib/format';
import { Donut, DonutLegend, ChartFrame } from '@/components/charts';
import {
  pendingErasureRequests, privacyError, privacyIsLive, reviewErasure,
  type ErasureRequest,
} from '@/lib/api/privacy-service';
import {
  deactivateUser, lockdownOrg, securityError, securityIsLive, serverAuditLogs,
  serverSecurityStatus, type AuditRow, type SecurityStatus,
} from '@/lib/api/security-service';

const PAGE_SIZE = 20;

/** شدت‌های «پرخطر» — هر دو، نه فقط HIGH. */
const RISKY = ['HIGH', 'CRITICAL'];

const SEV_TONE: Record<string, 'danger' | 'warning' | 'accent' | 'default'> = {
  CRITICAL: 'danger', HIGH: 'warning', MEDIUM: 'accent', LOW: 'default',
};
const SEV_FA: Record<string, string> = {
  CRITICAL: 'بحرانی', HIGH: 'پرخطر', MEDIUM: 'متوسط', LOW: 'کم‌خطر',
};

/** شدت روی سرور گاهی «AuditSeverity.HIGH» می‌آید، گاهی «HIGH» — هر دو
    را به یک شکل برگردان، وگرنه فیلتر بی‌صدا هیچ‌چیز نمی‌گیرد. */
const sevOf = (v: unknown): string => {
  const s = String(v ?? '').toUpperCase();
  const dot = s.lastIndexOf('.');
  return (dot >= 0 ? s.slice(dot + 1) : s) || 'LOW';
};

export default function SecurityPage() {
  const db = useAppStore((s) => s.db);
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);

  const users = db.users ?? [];
  const with2fa = users.filter((u: any) => u.twoFactorEnabled).length;
  const inactive = users.filter((u: any) => u.active === false).length;
  const keys = (db.apiKeys ?? []).filter((k: any) => k.isActive !== false).length;

  const localLogs = db.auditLogs ?? [];
  const [sev, setSev] = useState('risky');
  const [page, setPage] = useState(1);
  const [act, setAct] = useState<any>(null);
  const [reason, setReason] = useState('');

  /* ── رویدادهای واقعی سرور (ROADMAP بند ۷) ──
     `risky` روی سرور یک فیلتر نیست، پس دو بار می‌پرسیم و به هم
     می‌چسبانیم — همان چیزی که کاربر می‌بیند: پرخطر و بحرانی با هم. */
  const [serverRows, setServerRows] = useState<AuditRow[]>([]);
  const [serverTotal, setServerTotal] = useState(0);
  const [status, setStatus] = useState<SecurityStatus | null>(null);
  const [busy, setBusy] = useState('');

  const loadLogs = useCallback(async () => {
    if (!securityIsLive) return;
    try {
      if (sev === 'risky') {
        const [high, critical] = await Promise.all([
          serverAuditLogs('high', page, PAGE_SIZE),
          serverAuditLogs('critical', page, PAGE_SIZE),
        ]);
        const merged = [...critical.items, ...high.items].sort(
          (a, b) => (b.createdAtISO ?? '').localeCompare(a.createdAtISO ?? ''),
        );
        setServerRows(merged);
        setServerTotal(high.total + critical.total);
      } else {
        const res = await serverAuditLogs(sev.toLowerCase(), page, PAGE_SIZE);
        setServerRows(res.items);
        setServerTotal(res.total);
      }
    } catch {
      setServerRows([]);
      setServerTotal(0);
    }
  }, [sev, page]);

  useEffect(() => { void loadLogs(); }, [loadLogs]);

  /* شمارِ سرصفحه نباید به فیلترِ جدول وابسته باشد: اگر کاربر فیلتر را
     روی «کم‌خطر» بگذارد، «۴۰ رویداد پرخطر» نباید ناگهان عدد کم‌خطرها
     را نشان دهد. پس این دو یک بار و مستقل شمرده می‌شوند. */
  const [counts, setCounts] = useState({ high: 0, critical: 0 });

  const loadCounts = useCallback(async () => {
    if (!securityIsLive) return;
    try {
      const [high, critical] = await Promise.all([
        serverAuditLogs('high', 1, 1),
        serverAuditLogs('critical', 1, 1),
      ]);
      setCounts({ high: high.total, critical: critical.total });
    } catch {
      setCounts({ high: 0, critical: 0 });
    }
  }, []);

  useEffect(() => {
    void loadCounts();
    if (!securityIsLive) return;
    void serverSecurityStatus().then(setStatus).catch(() => setStatus(null));
  }, [loadCounts]);

  /* ── صف حذف دادهٔ شخصی — SECURITY.md بند ۸.۵ ──
     کاربر درخواست را از پروفایل خودش می‌زند؛ تأییدش کارِ اینجاست.
     بدون این صفحه، تنها راهِ تأیید یک درخواستِ `curl` بود — یعنی
     قابلیتی که عملاً استفاده نمی‌شد. */
  const [erasures, setErasures] = useState<ErasureRequest[]>([]);
  const [erasureBusy, setErasureBusy] = useState('');

  const reloadErasures = useCallback(() => {
    if (!privacyIsLive) return;
    void pendingErasureRequests().then(setErasures).catch(() => setErasures([]));
  }, []);
  useEffect(() => { reloadErasures(); }, [reloadErasures]);

  const decideErasure = async (id: string, approve: boolean) => {
    setErasureBusy(id);
    try {
      await reviewErasure(id, approve);
      reloadErasures();
      toast(approve
        ? 'درخواست تأیید شد — پس از پایان مهلت لغو اجرا می‌شود.'
        : 'درخواست رد شد.', approve ? 'success' : 'info');
    } catch (e) {
      toast(privacyError(e, 'ثبت تصمیم انجام نشد.'), 'error');
    } finally {
      setErasureBusy('');
    }
  };

  /* یک شکلِ واحد برای جدول، از هر دو منبع — تا JSX دو مسیر نداشته
     باشد. `userId`/`orgId` فقط در حالت سرور پر می‌شوند، و دقیقاً
     همان‌ها هستند که اقدام واقعی رویشان انجام می‌شود. */
  type Row = {
    id: string; time: string; action: string; actor: string; org: string;
    severity: string; detail: string; userId: string | null; orgId: string | null;
  };

  const rows: Row[] = useMemo(() => {
    if (securityIsLive) {
      return serverRows.map((l) => ({
        id: l.id,
        time: l.createdAtISO ? new Date(l.createdAtISO).toLocaleString('fa-IR') : '—',
        action: l.action,
        actor: l.userEmail ?? (l.userId ? l.userId.slice(0, 8) : '—'),
        org: l.orgId ? l.orgId.slice(0, 8) : '—',
        severity: sevOf(l.severity),
        detail: l.errorMessage ?? ([l.resourceType, l.resourceId].filter(Boolean).join(' · ') || '—'),
        userId: l.userId,
        orgId: l.orgId,
      }));
    }
    const base = sev === 'risky'
      ? localLogs.filter((l: any) => RISKY.includes(sevOf(l.severity)))
      : sev === '' ? localLogs
        : localLogs.filter((l: any) => sevOf(l.severity) === sev);
    return base.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE).map((l: any) => ({
      id: String(l.id ?? ''),
      time: l.time ?? '—',
      action: String(l.action ?? '—'),
      actor: l.actor ?? '—',
      org: l.org ?? '—',
      severity: sevOf(l.severity),
      detail: l.detail ?? '—',
      userId: null,
      orgId: null,
    }));
  }, [serverRows, localLogs, sev, page]);

  const total = securityIsLive
    ? serverTotal
    : (sev === 'risky'
      ? localLogs.filter((l: any) => RISKY.includes(sevOf(l.severity))).length
      : sev === '' ? localLogs.length
        : localLogs.filter((l: any) => sevOf(l.severity) === sev).length);

  const riskyCount = securityIsLive
    ? counts.high + counts.critical
    : localLogs.filter((l: any) => RISKY.includes(sevOf(l.severity))).length;
  const criticalCount = securityIsLive
    ? counts.critical
    : localLogs.filter((l: any) => sevOf(l.severity) === 'CRITICAL').length;

  /* چک‌لیست سخت‌سازی — همان ردیف‌های SECURITY.md، خلاصه‌شده.
     «انجام نشده»ها عمداً می‌مانند: چک‌لیستی که همه‌چیزش سبز است،
     کسی نگاهش نمی‌کند. */
  const checks = [
    /* ردیف‌هایی که سرور *زنده* جوابشان را می‌دهد — نه متن دست‌نویس.
       اگر روزی لایه‌ای خاموش شود، اینجا قرمز می‌شود. */
    ...(status ? [
      { name: 'HTTPS اجباری (وضعیت زنده)', ok: status.httpsEnforced,
        note: status.httpsEnforced ? 'سرور در حالت تولید است' : 'سرور هنوز در حالت تولید نیست' },
      { name: 'هدرهای امنیتی (وضعیت زنده)', ok: status.headersEnabled, note: 'فعال' },
      { name: 'پاک‌سازی ورودی (وضعیت زنده)', ok: status.inputSanitization, note: 'فعال' },
      { name: 'سقف نرخ روی ورود (وضعیت زنده)', ok: status.rateLimitOnAuth, note: 'فعال' },
      { name: 'قفل تطبیقی (وضعیت زنده)', ok: status.adaptiveLockout,
        note: `${toFaDigits(status.lockedIdentifiers)} شناسه هم‌اکنون قفل است · ${toFaDigits(status.failedLogins24h)} ورود ناموفق در ۲۴ ساعت` },
      { name: 'کپچا (وضعیت زنده)', ok: status.captchaEnabled, note: 'روی مسیرهای حساس' },
      { name: 'دومرحله‌ای در دسترس (وضعیت زنده)', ok: status.totpAvailable, note: 'TOTP' },
      { name: 'ثبت حسابرسی (وضعیت زنده)', ok: status.auditLogging, note: 'فعال' },
      { name: 'رمزنگاری اسرار (وضعیت زنده)', ok: status.sensitiveEncryption, note: 'کلید رمزنگاری تنظیم شده' },
    ] : [
      { name: 'HTTPS اجباری', ok: true, note: 'هدایت دائمی به HTTPS' },
      { name: 'هدرهای امنیتی', ok: true, note: 'فعال' },
      { name: 'قفل حساب پس از تلاش ناموفق', ok: true, note: '۵ تلاش → ۱۰ دقیقه قفل' },
    ]),
    { name: 'ایزولاسیون داده بین سازمان‌ها', ok: true, note: 'فیلتر org_id در کوئری‌ها — middleware جایگزینش نیست' },
    { name: 'گارد مسیر پنل سوپرادمین', ok: true, note: 'مسیرهای فقط-سوپرادمین مشتق می‌شوند و زیرمسیر هم بسته است' },
    { name: 'چرخش کلید رمزنگاری', ok: true, note: 'پشتیبانی از کلید قبلی هنگام چرخش' },
    { name: 'نگهداری ۹۰ روزهٔ لاگ + آرشیو', ok: true, note: 'الزام افتا' },
    { name: 'هشدار خودکار روی رویداد بحرانی', ok: true, note: 'اعلان و ایمیل به سوپرادمین‌ها' },
    { name: 'بازبینی دوره‌ای دسترسی‌ها', ok: true, note: 'هر ۹۰ روز، از صفحهٔ «کاربران»' },
    { name: 'حذف قطعی و خروجی دادهٔ شخصی', ok: true, note: 'فعال' },
    { name: 'بازگردانی بک‌آپ تست‌شده', ok: false, note: 'روی سرور واقعی هنوز آزموده نشده' },
    { name: 'رمزنگاری دیسک سرور', ok: false, note: 'هنگام راه‌اندازی سرور' },
    { name: 'پین گواهی درگاه', ok: false, note: 'هنوز تنظیم نشده' },
    { name: 'کلید خصوصی Ed25519 لایسنس آفلاین', ok: false, note: 'باید فقط روی سرور نگه داشته شود' },
  ];

  const twofa = [{ name: 'با ۲FA', value: with2fa }, { name: 'بدون ۲FA', value: Math.max(0, users.length - with2fa) }];

  /* اقدام فوری روی یک رویداد. عمداً دلیل می‌خواهد: هر اقدام امنیتی
     باید در لاگ حسابرسی ردی داشته باشد، وگرنه بعداً معلوم نیست چرا
     حساب کسی بسته شده. */
  /* اقدام واقعی روی سرور — فقط وقتی ردیف شناسهٔ واقعی دارد.
     دلیل همچنان اجباری است و در لاگ حسابرسیِ *سرور* می‌نشیند
     (قفل سازمان دلیل را می‌گیرد؛ غیرفعال‌سازی خودش رویداد
     `user.deactivated` با شدت بالا ثبت می‌کند). */
  const applyServerAction = async () => {
    if (!act || !reason.trim()) return;
    setBusy(act.log.id);
    try {
      if (act.kind === 'deactivate' && act.log.userId) {
        await deactivateUser(act.log.userId);
        toast(`حساب روی سرور غیرفعال شد — نشست‌های فعالش هم بسته شدند.`, 'success');
      } else if (act.kind === 'lockOrg' && act.log.orgId) {
        const count = await lockdownOrg(act.log.orgId, reason.trim());
        toast(`${toFaDigits(count)} کاربر سازمان روی سرور قفل شدند.`, 'success');
      }
      await Promise.all([loadLogs(), loadCounts()]);
      setAct(null); setReason('');
    } catch (e) {
      toast(securityError(e, 'اقدام روی سرور انجام نشد.'), 'error');
    } finally {
      setBusy('');
    }
  };

  const applyAction = () => {
    if (!act || !reason.trim()) return;
    if (securityIsLive) { void applyServerAction(); return; }
    const stamp = new Date().toLocaleString('fa-IR');
    commit((d: any) => {
      if (act.kind === 'deactivate') {
        d.users = (d.users ?? []).map((u: any) =>
          (u.name === act.log.actor ? { ...u, active: false } : u));
      }
      if (act.kind === 'lockOrg') {
        d.orgs = (d.orgs ?? []).map((o: any) =>
          (o.name === act.log.org ? { ...o, locked: true, lockReason: reason.trim() } : o));
      }
      d.auditLogs = [{
        id: `a${Date.now()}`,
        action: act.kind === 'deactivate' ? 'ACCOUNT_SUSPENDED'
          : act.kind === 'lockOrg' ? 'ORG_LOCKDOWN' : 'EVENT_ACKNOWLEDGED',
        actor: 'مدیر پلتفرم',
        org: act.log.org ?? '—',
        detail: `${act.label} — ${reason.trim()}`,
        severity: act.kind === 'ack' ? 'MEDIUM' : 'HIGH',
        time: stamp,
      }, ...(d.auditLogs ?? [])];
    });
    toast(`${act.label} انجام شد و در لاگ حسابرسی ثبت شد.`, 'success');
    setAct(null); setReason('');
  };

  return (
    <div className="grid gap-3">
      <PageHeader icon="shield" title="وضعیت امنیتی"
        sub={`${toFaDigits(fmt(riskyCount))} رویداد پرخطر · ${toFaDigits(fmt(criticalCount))} بحرانی`} />

      {!securityIsLive && (
        <Note tone="warning">
          <b><T>حالت دادهٔ محلی</T></b>
          <div className="text-sm mt-1">
            <T>رویدادهای این صفحه نمونه‌اند و «تعلیق حساب» و «قفل سازمان» فقط روی همین مرورگر اثر می‌کنند. برای اقدام واقعی، فرانت باید در حالت اتصال به سرور باشد.</T>
          </div>
        </Note>
      )}

      {criticalCount > 0 && (
        <Note tone="danger">
          <b><T>رویداد بحرانی ثبت شده است</T></b>
          <div className="text-sm mt-1">
            <span className="num">{toFaDigits(fmt(criticalCount))}</span>{' '}
            <T>رویداد با شدت «بحرانی» در فهرست زیر هست. هر کدام را باز کنید و اقدام فوری بزنید.</T>
          </div>
        </Note>
      )}

      <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
        <StatCard icon="lock" value={`${toFaDigits(with2fa)} / ${toFaDigits(users.length)}`} label="کاربران با ۲FA"
          tone={with2fa > users.length / 2 ? 'success' : 'warning'} />
        <StatCard icon="users" value={toFaDigits(inactive)} label="حساب غیرفعال" />
        <StatCard icon="key" value={toFaDigits(keys)} label="کلید API فعال" />
        <StatCard icon="alert" value={toFaDigits(riskyCount)} label="رویداد پرخطر و بحرانی"
          tone={riskyCount ? 'danger' : 'success'}
          sub={criticalCount ? `${toFaDigits(criticalCount)} بحرانی` : undefined} />
      </div>

      {/* ── رویدادها با جزئیات و کنترل فوری ── */}
      <Card>
        <SectionTitle icon="alert" title="رویدادهای امنیتی"
          sub="جزئیات هر رویداد و اقدام فوری روی همان‌جا"
          action={
            <Field label="شدت" className="mb-0">
              <Select value={sev} onChange={(e) => { setSev(e.target.value); setPage(1); }}>
                <option value="risky">پرخطر و بحرانی</option>
                <option value="CRITICAL">فقط بحرانی</option>
                <option value="HIGH">فقط پرخطر</option>
                <option value="MEDIUM">متوسط</option>
                <option value="LOW">کم‌خطر</option>
                <option value="">همه</option>
              </Select>
            </Field>
          } />

        <Table nowrapHead head={['#', 'زمان', 'اقدام', 'کاربر', 'سازمان', 'شدت', 'شرح', 'کنترل فوری']}
          empty={<Empty icon="shield" title="رویدادی با این شدت ثبت نشده"
            hint="این خبر خوبی است — یعنی چیزی برای رسیدگی نیست." />}>
          {rows.map((l, i) => {
            /* در حالت سرور، دکمه فقط وقتی فعال است که ردیف شناسهٔ
               واقعی داشته باشد. دکمهٔ فعالی که کلیکش کاری نمی‌کند،
               بدتر از دکمهٔ غیرفعال است. */
            const canDeactivate = securityIsLive ? !!l.userId : true;
            const canLockOrg = securityIsLive ? !!l.orgId : true;
            return (
              <tr key={l.id || i}>
                <td className="num text-muted">{toFaDigits(rowNumber(page, PAGE_SIZE, i))}</td>
                <td className="num text-muted">{l.time}</td>
                <td><Badge tone="default"><span className="en">{l.action}</span></Badge></td>
                <td className="en text-sm">{l.actor}</td>
                <td className="text-muted en text-sm">{l.org}</td>
                <td>
                  <Badge tone={SEV_TONE[l.severity.toUpperCase()] ?? 'default'} dot>
                    {SEV_FA[l.severity.toUpperCase()] ?? l.severity}
                  </Badge>
                </td>
                <td className="text-sm text-muted" style={{ maxWidth: 320 }}>{l.detail}</td>
                <td>
                  <div className="flex gap-1">
                    <Button size="sm" variant="danger" icon="lock"
                      disabled={!canDeactivate || busy === l.id}
                      title={canDeactivate ? undefined : 'این رویداد کاربرِ مشخصی ندارد'}
                      onClick={() => { setAct({ kind: 'deactivate', log: l, label: `تعلیق حساب «${l.actor}»` }); setReason(''); }}>
                      <T>تعلیق حساب</T>
                    </Button>
                    <Button size="sm" variant="soft" icon="building"
                      disabled={!canLockOrg || busy === l.id}
                      title={canLockOrg ? undefined : 'این رویداد به سازمان مشخصی وصل نیست'}
                      onClick={() => { setAct({ kind: 'lockOrg', log: l, label: `قفل بحرانی سازمان «${l.org}»` }); setReason(''); }}>
                      <T>قفل سازمان</T>
                    </Button>
                    {!securityIsLive && (
                      <Button size="sm" variant="ghost" icon="check" aria-label="بی‌خطر علامت بزن"
                        onClick={() => { setAct({ kind: 'ack', log: l, label: 'رسیدگی‌شده علامت خورد' }); setReason(''); }} />
                    )}
                  </div>
                </td>
              </tr>
            );
          })}
        </Table>
        <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPage={setPage} />
      </Card>

      {/* ── صف حذف دادهٔ شخصی (بند ۸.۵) ── */}
      {privacyIsLive && erasures.length > 0 && (
        <Card>
          <SectionTitle icon="trash" title="درخواست‌های حذف دادهٔ شخصی"
            sub="حق قانونی کاربر — تأیید شما آغاز مهلت لغو است، نه اجرای فوری" />
          <Note tone="warning">
            <T>حذف قطعی برگشت‌ناپذیر است: هویت کاربر ناشناس می‌شود. رکوردهای مالی و لاگ حسابرسی طبق الزام نگهداری می‌مانند. صاحبِ داده نمی‌تواند درخواست خودش را تأیید کند.</T>
          </Note>
          <Table nowrapHead head={['کاربر', 'دلیل', 'تاریخ ثبت', 'تصمیم']}>
            {erasures.map((r) => (
              <tr key={r.id}>
                <td className="en text-sm">{r.userId}</td>
                <td className="text-sm text-muted" style={{ maxWidth: 320 }}>{r.reason ?? '—'}</td>
                <td className="num text-muted">
                  {r.createdAtISO
                    ? toFaDigits(new Date(r.createdAtISO).toLocaleDateString('fa-IR'))
                    : '—'}
                </td>
                <td>
                  <div className="flex gap-1">
                    <Button size="sm" variant="danger" icon="check" disabled={erasureBusy === r.id}
                      onClick={() => void decideErasure(r.id, true)}>
                      <T>تأیید حذف</T>
                    </Button>
                    <Button size="sm" variant="soft" icon="x" disabled={erasureBusy === r.id}
                      onClick={() => void decideErasure(r.id, false)}>
                      <T>رد</T>
                    </Button>
                  </div>
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}

      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(300px, 100%), 1fr))' }}>
        <Card>
          <SectionTitle icon="check" title="چک‌لیست سخت‌سازی" />
          <Table nowrapHead head={['بررسی', 'وضعیت', 'توضیح']}>
            {checks.map((c) => (
              <tr key={c.name}>
                <td className="font-semibold">{c.name}</td>
                <td><Badge tone={c.ok ? 'success' : 'warning'} dot>{c.ok ? 'انجام شده' : 'مانده'}</Badge></td>
                <td className="text-sm text-muted">{c.note}</td>
              </tr>
            ))}
          </Table>
        </Card>
        <Card>
          <ChartFrame title="پوشش ۲FA" height={250}>
            <div className="grid gap-2" style={{ alignContent: 'center', height: '100%' }}>
              <Donut height={160} data={twofa} />
              <DonutLegend data={twofa} />
            </div>
          </ChartFrame>
        </Card>
      </div>

      <Note tone="warning">
        <T>این صفحه وضعیت را گزارش می‌کند، تضمین نمی‌کند. تست نفوذ ایزولاسیون (نشست سازمان الف → منبع سازمان ب باید ۴۰۳ بدهد) باید دستی روی staging اجرا شود.</T>
      </Note>

      <Modal open={!!act} onClose={() => setAct(null)} title={act?.label ?? 'اقدام امنیتی'}
        footer={<>
          <Button variant="danger" icon="check" disabled={!reason.trim()} onClick={applyAction}>
            <T>تأیید و ثبت در لاگ</T></Button>
          <Button variant="soft" onClick={() => setAct(null)}><T>انصراف</T></Button>
        </>}>
        {act && (
          <div className="grid gap-2">
            <div className="glass-sm p-2 text-sm">
              <div><b><T>رویداد:</T></b> <span className="en">{act.log.action}</span></div>
              <div className="text-muted mt-1">{act.log.detail}</div>
              <div className="text-faint text-xs mt-1 num">{act.log.time}</div>
            </div>
            <Field label="دلیل (الزامی)"
              hint={securityIsLive
                ? 'این اقدام روی سرور انجام می‌شود و در لاگ حسابرسی سرور ثبت می‌ماند'
                : 'حالت دادهٔ محلی — این اقدام فقط روی همین مرورگر اثر دارد'}>
              <Textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={3} autoFocus />
            </Field>
          </div>
        )}
      </Modal>
    </div>
  );
}
