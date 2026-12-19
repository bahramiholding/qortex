/* پیش‌نمایش آزمون اسکرین‌شات دور پنجم — همان کامپوننت‌ها و صفحه‌های واقعی پروژه، با API ساختگی.
   هر سناریو با #نام انتخاب می‌شود؛ fetch بر اساس سناریو پاسخ می‌دهد. فقط zustand، next/* و recharts شیم شده‌اند. */
import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { I18nProvider } from '@/lib/i18n';
import { Toaster } from '@/components/shell/Toaster';
import { Card, SectionTitle, StatCard } from '@/components/ui';
import { Gauge } from '@/components/charts';
import { useAppStore } from '@/lib/store/app-store';
import { computeDetailedKPIs, irrOf } from '@/lib/engine/finance';
import { executiveSummary, factsFromKpis } from '@/lib/proposals/ai-rules';
import { fmtDec, fmtPct, toFaDigits } from '@/lib/format';
import { BackupLive } from '@/components/live/BackupLive';
import { AccountSecurityLive } from '@/components/account/AccountSecurityLive';
import LoginPage from '@/app/(auth)/login/page';
import TermsPage from '@/app/(console)/app/terms/page';
import SiteAdminPage from '@/app/(console)/app/site/page';
import ResetPage from '@/app/(auth)/reset/page';

const scenario = location.hash.replace('#', '').split('?')[0] || 'kpis';
const calls: { method: string; url: string; body: any }[] = [];
(window as any).__calls = calls;

/* ── API ساختگی ─────────────────────────────────────────── */
const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
const inDays = (d: number) => new Date(Date.now() + d * 86400e3).toISOString();
let loginStep = 0;
let acceptTries = 0;
window.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
  const url = String(input instanceof Request ? input.url : input).replace(location.origin, '');
  const method = (init?.method ?? 'GET').toUpperCase();
  let body: any = null;
  try { body = init?.body ? JSON.parse(String(init.body)) : null; } catch { body = init?.body; }
  calls.push({ method, url, body });
  const p = url.split('?')[0].replace(/^\/api\/v1/, '');
  if (p === '/auth/refresh') return json(200, { access_token: 'acc-' + Date.now(), refresh_token: '' });
  if (p === '/auth/me') {
    if (scenario === 'security') return json(200, { user_id: 'srv-1', email: 'admin@sabz.ir', full_name: 'مدیر سازمان', role: 'org_admin', org_id: 'o1', is_2fa_enabled: false, recovery_codes_remaining: 0 });
    return json(200, { user_id: 'srv-1', email: 'admin@sabz.ir', full_name: 'مدیر سازمان', role: 'org_admin', org_id: 'o1', is_2fa_enabled: true, recovery_codes_remaining: 9 });
  }
  if (p === '/backup/org/o1') return json(200, [
    { id: 'j2', scope: 'org', status: 'completed', size_bytes: 482113, started_at: inDays(-1), completed_at: inDays(-1), triggered_by: 'auto', google_drive_file_id: null,
      error_message: scenario === 'backup-reconnect' ? 'آپلود به گوگل‌درایو ناموفق بود (نسخهٔ محلی سالم است): اتصال گوگل‌درایو باطل شده…' : null },
    { id: 'j1', scope: 'org', status: 'completed', size_bytes: 470022, started_at: inDays(-8), completed_at: inDays(-8), triggered_by: 'manual', google_drive_file_id: 'f1', error_message: null },
  ]);
  if (p === '/backup/org/o1/config') {
    const base = { org_id: 'o1', destination: 'both', google_drive_folder_id: 'fld1', auto_backup_enabled: true, auto_backup_frequency: 'daily', google_drive_available: true };
    if (scenario === 'backup-reconnect') return json(200, { ...base, destination: 'local', has_google_drive_connected: false, google_drive_account: 'backup.owner@gmail.com',
      google_drive_needs_reconnect: true, google_drive_last_error: 'اتصال گوگل‌درایو منقضی یا باطل شده است؛ دوباره وصل کنید. اگر این تکرار شد، با پشتیبانی تماس بگیرید.' });
    return json(200, { ...base, has_google_drive_connected: true, google_drive_account: 'backup.owner@gmail.com',
      google_drive_connected_at: inDays(-2), google_drive_expires_at: inDays(5), google_drive_last_error: null, google_drive_needs_reconnect: false });
  }
  if (p === '/auth/2fa/enable') return json(200, { secret: 'JBSWY3DPEHPK3PXP', qr_uri: 'otpauth://totp/Qortex:admin@sabz.ir?secret=JBSWY3DPEHPK3PXP' });
  if (p === '/auth/2fa/verify') return json(200, { message: 'ok', recovery_codes: ['K7QM2-XH4PA', 'R9TZC-8WEN3', 'D3VYB-LQ6HS', 'P5NJA-2MKUC', 'W8EGR-T4ZDY', 'H2CXS-9VBQM', 'Y6LUF-3PNAE', 'B4RKW-7JDTZ', 'M9SAH-5GXCL', 'T3QEN-6YWVB'] });
  if (p === '/auth/login') {
    loginStep++;
    if (body?.recovery_code) {
      return body.recovery_code.replace(/-/g, '') === 'K7QM2XH4PA' ? json(200, { access_token: 'acc', refresh_token: '' }) : json(401, { detail: 'کد بازیابی نامعتبر یا مصرف‌شده است' });
    }
    if (!body?.totp_code) return json(400, { detail: 'کد احراز هویت دو مرحله‌ای الزامی است' });
    return json(409, { detail: 'ورود دومرحله‌ای این حساب فعلاً تأیید نمی‌شود؛ با کد بازیابی وارد شوید یا با پشتیبانی تماس بگیرید.' });
  }
  if (p === '/site/terms/current') return json(200, {
    version: acceptTries > 0 ? '1405.2' : '1405.1', title: 'قوانین و مقررات کورتکس پلاس', requires_reaccept: true, source: 'cms', updated_at: inDays(-3),
    sections: [
      { title: 'پذیرش شرایط', body: 'با ساخت حساب یا استفاده از سامانه، این شرایط را می‌پذیرید. این متن از «مدیریت سایت › صفحات قانونی» (CMS سرور) می‌آید، نه از دادهٔ نمونهٔ فرانت.' },
      { title: 'حساب کاربری و ورود دومرحله‌ای', body: 'حفظ رمز و کدهای بازیابی ورود دومرحله‌ای بر عهدهٔ کاربر است.' },
      { title: 'لایسنس و سهمیه', body: 'هر لایسنس سقف مشخصی از طرح، کاربر و ویژگی دارد.' },
    ] });
  if (p === '/user-mgmt/me/terms-acceptances' && method === 'GET') return json(200, []);
  if (p === '/user-mgmt/me/terms-acceptances' && method === 'POST') {
    acceptTries++;
    if (acceptTries === 1 && location.hash.includes('conflict')) return json(409, { detail: 'نسخهٔ جاری قوانین «1405.2» است، نه «1405.1»؛ صفحه را تازه کنید.' });
    return json(201, { version: body.version, terms_id: body.terms_id, via: 'console', accepted_at: new Date().toISOString() });
  }
  if (p === '/auth/reset-methods') return json(200, { email: true, sms: true });
  if (p === '/auth/email/reset') {
    return body?.code === '482913' ? json(200, { message: 'رمز عبور تغییر کرد و همهٔ نشست‌های قبلی بسته شد. حالا وارد شوید.' })
      : json(400, { detail: 'کد نادرست یا منقضی است؛ دوباره درخواست دهید.' });
  }
  if (p === '/site/content' && method === 'GET') return json(200, { content: {}, version: 3, updated_at: inDays(-3) });
  return json(404, { detail: `mock: ${method} ${p}` });
}) as typeof fetch;

/* ── سناریوی شاخص‌ها: IRR/سربه‌سر با موتور واقعی ───────────── */
const LOSS_DRAFT = {
  products: [{ name: 'محصول', nominalCapacity: 100000, practicalCapacity: 100000, price: 40000 }],
  costs: { direct: [{ name: 'مواد', annualQty: 100000, unitCost: 52000 }], annualRent: 600_000_000, insuranceRate: 0.23, bonusMonths: 2, maintenanceRate: 0.02, depreciationRate: 0.1 },
  personnel: [{ position: 'کارگر', count: 10, salary: 150_000_000 }],
  finance: { fixedCapitalItems: { building: 20_000_000_000 }, contingencyRate: 0.05 },
  assumptions: { inflation: 0.3, discount: 0.25, projectLifetimeYears: 7 },
};
const OK_DRAFT = JSON.parse(JSON.stringify(LOSS_DRAFT));
OK_DRAFT.products[0].price = 600000;
const EDGE: [string, number[]][] = [
  ['طرح معمولی', [-100, 30, 40, 50, 60]],
  ['زیان‌دهِ شدید (پیش‌تر ۰)', [-1000, 1, 1]],
  ['بسیار سودآور (پیش‌تر ۰)', [-100, 800, 800]],
  ['سرمایه هرگز برنمی‌گردد', [-100, -5, -5]],
];

function Kpis() {
  const loss = computeDetailedKPIs(LOSS_DRAFT as any);
  const ok = computeDetailedKPIs(OK_DRAFT as any);
  const hl = executiveSummary(factsFromKpis(loss, LOSS_DRAFT, 'طرح زیان‌ده')).financial_highlights;
  return (
    <div className="grid gap-3" data-testid="kpis">
      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(4, minmax(0, 1fr))' }}>
        <StatCard icon="percent" value={fmtPct(ok.irr)} label="IRR — طرح سودده" tone="success" />
        <StatCard icon="gauge" value={fmtPct(ok.bep)} label="سربه‌سر — طرح سودده" tone="warning" />
        <StatCard icon="percent" value={fmtPct(loss.irr)} label="IRR — طرح زیان‌ده" tone={(loss.irr ?? 0) > 0 ? 'success' : 'danger'} />
        <StatCard icon="gauge" value={fmtPct(loss.bep)} label="سربه‌سر — طرح زیان‌ده" tone="danger" />
      </div>
      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(3, minmax(0, 1fr))' }}>
        <Card><SectionTitle icon="gauge" title="سربه‌سر طرح سودده" /><div className="grid place-items-center"><Gauge value={ok.bep} size={160} sub="از ظرفیت" /></div></Card>
        <Card><SectionTitle icon="gauge" title="سربه‌سر بالای ۱۰۰٪ (بدون سقف ۱۵۰)" /><div className="grid place-items-center"><Gauge value={240} size={160} sub="از ظرفیت" /></div></Card>
        <Card><SectionTitle icon="gauge" title="طرح زیان‌ده — سربه‌سر تعریف نمی‌شود" /><div className="grid place-items-center" data-testid="gauge-null"><Gauge value={loss.bep} size={160} sub="از ظرفیت" /></div></Card>
      </div>
      <Card>
        <SectionTitle icon="percent" title="IRR در حالت‌های مرزی (موتور واقعی apps/panel/src/lib/engine/finance.ts)" />
        <table className="w-full text-sm" data-testid="irr-table">
          <thead><tr className="text-muted"><th className="text-start p-1">جریان نقدی</th><th className="text-start p-1">سری</th><th className="text-start p-1">IRR</th></tr></thead>
          <tbody>{EDGE.map(([n, cf]) => (
            <tr key={n} style={{ borderTop: '1px solid rgb(var(--line))' }}>
              <td className="p-1">{n}</td><td className="p-1 num" dir="ltr">{toFaDigits(cf.join(' , '))}</td>
              <td className="p-1 num font-bold">{fmtPct(irrOf(cf), 1)}</td>
            </tr>))}
          </tbody>
        </table>
      </Card>
      <Card>
        <SectionTitle icon="sparkles" title="تحلیل قاعده‌محور طرح زیان‌ده" />
        <ul className="grid gap-1 text-sm" data-testid="ai-highlights">{hl.map((h) => <li key={h}>• {h}</li>)}</ul>
        <div className="text-xs text-muted mt-2">NPV: {toFaDigits(fmtDec(loss.npv, 0))} م.ر</div>
      </Card>
    </div>
  );
}

function Boot({ children }: { children: React.ReactNode }) {
  const hydrate = useAppStore((s) => s.hydrate);
  const setSession = useAppStore((s) => s.setSession);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    hydrate();
    if (scenario !== 'login' && scenario !== 'reset') {
      setSession({ userId: 'srv-1', role: 'org_admin', orgId: 'o1', name: 'مدیر سازمان', email: 'admin@sabz.ir', expiresAtMs: Date.now() + 3600e3, token: 't' } as any);
    }
    setReady(true);
  }, [hydrate, setSession]);
  return ready ? <>{children}</> : null;
}

const VIEWS: Record<string, () => React.ReactNode> = {
  kpis: () => <Kpis />,
  'backup-testing': () => <BackupLive />,
  'backup-reconnect': () => <BackupLive />,
  security: () => <AccountSecurityLive />,
  login: () => <div className="grid place-items-center" style={{ minHeight: '80vh' }}><LoginPage /></div>,
  terms: () => <TermsPage />,
  site: () => <SiteAdminPage />,
  reset: () => <div className="grid place-items-center" style={{ minHeight: '80vh' }}><ResetPage /></div>,
};

function App() {
  return (
    <I18nProvider lang="fa">
      <Boot>
        <main className="p-4" style={{ maxWidth: 1180, margin: '0 auto' }} data-scenario={scenario}>
          {(VIEWS[scenario] ?? VIEWS.kpis)()}
        </main>
        <Toaster />
      </Boot>
    </I18nProvider>
  );
}

localStorage.clear();
createRoot(document.getElementById('root')!).render(<App />);
