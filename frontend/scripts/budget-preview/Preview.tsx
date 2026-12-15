/* پوستهٔ پیش‌نمایش — همان کلاس‌ها و چیدمان AppShell کورتکس (سایدبار شیشه‌ای، تاپ‌بار)،
   بدون نشست و store واقعی. مسیرها به همان صفحه‌های app/budget/* نگاشت می‌شوند.

   دو حالت (build.mjs → DATA_MODE):
     mock — دادهٔ fixture از اجرای واقعی سرویس؛ بدون ورود.
     api  — ورود واقعی به هستهٔ کورتکس (POST /auth/login) و کار با میکروسرویس بودجه از
            همان مبدأ (/api/v1/budget/* پشت Caddy یا tools/e2e/gateway). */
import React, { useEffect, useState } from 'react';
import { I18nProvider, useI18n } from '@/lib/i18n';
import { Icon } from '@/components/ui/Icon';
import { Button, Card, Field, Input, Note } from '@/components/ui';
import { Toaster } from '@/components/shell/Toaster';
import { ApiError, DATA_MODE, api, tokens } from '@/lib/api/client';
import { clearBudgetOfflineCache } from '@/lib/budget/service';
import { Link, navigate, useLoc } from './shims';
import BudgetLayout from '@/app/(console)/app/budget/layout';
import BudgetIdLayout from '@/app/(console)/app/budget/[id]/layout';
import BudgetHome from '@/app/(console)/app/budget/page';
import Wizard from '@/app/(console)/app/budget/new/page';
import Settings from '@/app/(console)/app/budget/settings/page';
import Table from '@/app/(console)/app/budget/[id]/page';
import Compare from '@/app/(console)/app/budget/[id]/compare/page';
import Projects from '@/app/(console)/app/budget/[id]/projects/page';
import Changes from '@/app/(console)/app/budget/[id]/changes/page';
import Monitor from '@/app/(console)/app/budget/[id]/monitor/page';
import Closing from '@/app/(console)/app/budget/[id]/closing/page';

declare const LOGO: string;
const LIVE = DATA_MODE === 'api';

const SUB = { compare: Compare, projects: Projects, changes: Changes, monitor: Monitor, closing: Closing } as const;
function route(path: string) {
  if (path === '/app/budget/new') return <Wizard />;
  if (path === '/app/budget/settings') return <Settings />;
  const m = path.match(/^\/app\/budget\/([^/]+)(?:\/(compare|projects|changes|monitor|closing))?\/?$/);
  if (m) {
    const P = SUB[m[2] as keyof typeof SUB] ?? Table;
    return <BudgetIdLayout><P /></BudgetIdLayout>;
  }
  return <BudgetHome />;
}

/* منوی پیش‌نمایش فقط مسیرهای ماژول بودجه را دارد — هر آیتم واقعاً باز می‌شود.
   (در کنسول اصلی، «بودجهٔ سالانه» یک آیتم از ORG_FEATURES است و بقیهٔ منو همان منوی کورتکس.) */
const NAV = [
  { label: 'بودجه‌ها', icon: 'wallet', path: '/app/budget', exact: true },
  { label: 'ساخت بودجهٔ تازه', icon: 'plus', path: '/app/budget/new' },
  { label: 'تنظیمات بودجه', icon: 'settings', path: '/app/budget/settings' },
];
const BUDGET_NAV = [
  { seg: '', label: 'جدول بودجه', icon: 'grid' },
  { seg: 'compare', label: 'مقایسه با سال قبل', icon: 'layers' },
  { seg: 'projects', label: 'پروژه‌های عمرانی', icon: 'building' },
  { seg: 'changes', label: 'تغییرات', icon: 'workflow' },
  { seg: 'monitor', label: 'پایش و هشدار', icon: 'gauge' },
  { seg: 'closing', label: 'تفریغ', icon: 'archive' },
];
const activeStyle = { background: 'rgb(var(--accent) / .14)', color: 'rgb(var(--accent-2))', fontWeight: 700 } as const;

function Shell({ who, onLogout }: { who: { name: string; org: string } | null; onLogout: () => void }) {
  const { path } = useLoc();
  const { t } = useI18n();
  const [open, setOpen] = useState(false);
  useEffect(() => setOpen(false), [path]);
  const bid = path.match(/^\/app\/budget\/([^/]+)/)?.[1];
  const inBudget = bid && !['new', 'settings'].includes(bid);
  return (
    <div className="app-root min-h-dvh flex" style={{ flexDirection: 'row' }}>
      {open && <div className="fixed inset-0 z-30 lg:hidden" style={{ background: 'rgb(var(--navy) / .4)' }} onClick={() => setOpen(false)} aria-hidden />}
      <aside data-open={open} className="sidebar glass fixed lg:sticky top-0 z-40 h-dvh flex flex-col gap-1 p-2 transition-transform"
        style={{ width: 'var(--sidebar-w)', flex: 'none', borderRadius: 0, insetInlineStart: 0 }} aria-label={t('منوی اصلی')}>
        <div className="sidebar-brand flex items-center gap-2 p-2 mb-1">
          <img src={LOGO} alt="Qortex" width={38} height={38} style={{ width: 38, height: 38, objectFit: 'contain' }} />
          <span className="min-w-0 flex-1">
            <span className="font-extrabold text-lg tracking-tight block leading-tight">Qortex</span>
            <span className="text-faint block truncate" style={{ fontSize: 11 }}>{t('بودجهٔ سالانه')}</span>
          </span>
          <button className="btn btn-ghost btn-icon btn-sm lg:hidden" onClick={() => setOpen(false)} aria-label={t('بستن منو')}><Icon name="x" size={16} /></button>
        </div>
        <nav className="nav-scroll flex-1 flex flex-col gap-[2px]">
          {NAV.map((n) => {
            const active = n.exact ? path === n.path || (path.startsWith(`${n.path}/`) && !!inBudget) : path.startsWith(n.path);
            return (
              <Link key={n.path} href={n.path} className="btn btn-ghost justify-start w-full" style={active ? activeStyle : undefined} aria-current={active ? 'page' : undefined}>
                <Icon name={n.icon} size={17} /><span className="truncate">{t(n.label)}</span>
              </Link>
            );
          })}
          {inBudget && (
            <>
              <div className="text-xs text-faint px-2 mt-3 mb-1">{t('این بودجه')}</div>
              {BUDGET_NAV.map((n) => {
                const href = n.seg ? `/app/budget/${bid}/${n.seg}` : `/app/budget/${bid}`;
                const active = n.seg ? path.startsWith(href) : path === href;
                return (
                  <Link key={n.seg} href={href} className="btn btn-ghost btn-sm justify-start w-full" style={active ? activeStyle : undefined} aria-current={active ? 'page' : undefined}>
                    <Icon name={n.icon} size={15} /><span className="truncate">{t(n.label)}</span>
                  </Link>
                );
              })}
            </>
          )}
        </nav>
        {who ? (
          <div className="glass-sm p-2 text-xs flex items-center gap-2">
            <Icon name="users" size={16} />
            <span className="min-w-0 flex-1"><b className="block truncate">{who.name}</b><span className="text-muted truncate block">{who.org}</span></span>
            <button className="btn btn-ghost btn-icon btn-sm" onClick={onLogout} aria-label={t('خروج')} title={t('خروج')}><Icon name="logout" size={15} /></button>
          </div>
        ) : (
          <div className="glass-sm p-2 text-xs text-muted">{t('داده‌ها از اجرای واقعی سرویس بودجه — مثال شرکت خدماتی سند')}</div>
        )}
      </aside>
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="topbar glass sticky top-0 z-20 flex items-center gap-1 px-2 flex-nowrap"
          style={{ height: 'var(--topbar-h)', borderRadius: 0, borderInline: 'none', borderTop: 'none' }}>
          <button className="btn btn-ghost btn-icon lg:hidden shrink-0" onClick={() => setOpen((v) => !v)} aria-label={t('منو')} aria-expanded={open}><Icon name="menu" size={18} /></button>
          <div className="flex-1 min-w-0 text-sm text-muted truncate">{who?.org ?? t('شرکت خدماتی شهرک صنعتی نمونه')}</div>
          <ThemeLang />
        </header>
        <main className="flex-1 p-2 md:p-3 min-w-0" style={{ maxWidth: 1500, width: '100%', marginInline: 'auto' }}>
          <BudgetLayout>{route(path)}</BudgetLayout>
        </main>
      </div>
      <Toaster />
    </div>
  );
}

let setLangGlobal: (l: 'fa' | 'en') => void = () => {};
function ThemeLang() {
  const { lang } = useI18n();
  const [dark, setDark] = useState(() => document.documentElement.getAttribute('data-theme') === 'dark');
  useEffect(() => { document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light'); }, [dark]);
  return (
    <div className="flex items-center gap-[2px] shrink-0">
      <button className="topbar-btn" onClick={() => setLangGlobal(lang === 'fa' ? 'en' : 'fa')} aria-label="Language"><span className="en font-bold" style={{ fontSize: 11 }}>{lang === 'fa' ? 'EN' : 'فا'}</span></button>
      <button className="topbar-btn" onClick={() => setDark((d) => !d)} aria-label="theme"><Icon name={dark ? 'sun' : 'moon'} size={17} /></button>
    </div>
  );
}

/* ── ورود (فقط حالت api) — همان POST /auth/login کنسول ── */
function Login({ onIn }: { onIn: () => void }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [totp, setTotp] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true); setErr('');
    try {
      const r = await api.post<{ access_token: string; refresh_token: string }>('/auth/login', { email, password, totp_code: totp || null }, { anonymous: true });
      tokens.set(r.access_token, r.refresh_token);
      onIn();
    } catch (x) { setErr(x instanceof ApiError ? x.message : String(x)); } finally { setBusy(false); }
  };
  return (
    <div className="min-h-dvh grid place-items-center p-3">
      <Card className="w-full max-w-sm animate-in">
        <div className="flex items-center gap-2 mb-3">
          <img src={LOGO} alt="Qortex" width={40} height={40} />
          <div><div className="font-extrabold text-lg">Qortex</div><div className="text-xs text-muted">ورود به کنسول — بودجهٔ سالانه</div></div>
        </div>
        <form className="grid gap-2" onSubmit={submit}>
          <Field label="ایمیل"><Input ltr type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} required /></Field>
          <Field label="رمز عبور"><Input ltr type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required /></Field>
          <Field label="کد دومرحله‌ای (اگر فعال است)"><Input ltr inputMode="numeric" value={totp} onChange={(e) => setTotp(e.target.value)} /></Field>
          {err && <Note tone="danger">{err}</Note>}
          <Button variant="primary" type="submit" loading={busy} icon="key">ورود</Button>
        </form>
      </Card>
    </div>
  );
}

function App() {
  const [who, setWho] = useState<{ name: string; org: string } | null>(null);
  const [state, setState] = useState<'checking' | 'out' | 'in'>(LIVE ? 'checking' : 'in');
  const check = async () => {
    if (!tokens.access()) { setState('out'); return; }
    try {
      const me = await api.get<{ full_name: string; email: string }>('/auth/me');
      let org = '';
      try { org = (await api.get<{ org_name: string }>('/budget/me')).org_name; } catch { /* مجوز بودجه ندارد — صفحه خودش خطا را نشان می‌دهد */ }
      setWho({ name: me.full_name || me.email, org });
      setState('in');
    } catch { tokens.clear(); setState('out'); }
  };
  useEffect(() => { if (LIVE) void check(); }, []);
  const logout = async () => {
    try { await api.post('/auth/logout', {}); } catch { /* نشست شاید منقضی شده */ }
    tokens.clear();
    clearBudgetOfflineCache();
    setWho(null); setState('out'); navigate('/app/budget');
  };
  if (state === 'checking') return <div id="boot">…</div>;
  if (state === 'out') return <Login onIn={() => { setState('checking'); void check(); }} />;
  return <Shell who={LIVE ? who : null} onLogout={logout} />;
}

export default function Preview() {
  const [lang, setLang] = useState<'fa' | 'en'>('fa');
  setLangGlobal = (l) => { setLang(l); document.documentElement.setAttribute('lang', l); document.documentElement.setAttribute('dir', l === 'en' ? 'ltr' : 'rtl'); };
  return <I18nProvider lang={lang}><App /></I18nProvider>;
}
