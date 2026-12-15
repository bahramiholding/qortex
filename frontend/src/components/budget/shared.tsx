'use client';
/* قطعه‌های مشترک صفحه‌های بودجه — قاب، زمینه، نوار وضعیت، قواعد، نمودار.
   همه از کیت رابط کورتکس ساخته می‌شوند تا ظاهر با بقیهٔ کنسول یکی بماند. */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import Link from 'next/link';
import { useParams, usePathname } from 'next/navigation';
import { Badge, Button, Card, Icon, Money, Note, Skeleton } from '@/components/ui';
import { T } from '@/components/ui/T';
import { MoneyDisplayPicker } from '@/components/ui/MoneyDisplayPicker';
import { displayToRial as displayToRialSafe, useMoneyDisplay } from '@/lib/money-display';
import { useAppStore } from '@/lib/store/app-store';
import { useI18n } from '@/lib/i18n';
import { ApiError } from '@/lib/api/client';
import { orgsApi } from '@/lib/api/endpoints';
import { BUDGET_TABS, rememberBudget } from '@/lib/budget/nav';
import { BudgetConflict, OFFLINE_EVENT, USAGE_EVENT, budgetApi, budgetIsLive, budgetSupportOrg, errorBody, setBudgetSupportOrg } from '@/lib/budget/service';
import { LIFECYCLE, STATUS_LABEL, STATUS_TONE, faNum, mr, pctOf, budgetTitle, unitLabel } from '@/lib/budget/meta';
import type { BudgetMe, BudgetView, Cap, RuleResult, Validation } from '@/lib/budget/types';

/* ── مبلغ ─────────────────────────────────────────────── */
export function MR({ v, className, strong }: { v: string | number | null | undefined; className?: string; strong?: boolean }) {
  const { lang } = useI18n();
  return <Money value={mr(v, lang)} className={`${strong ? 'font-bold' : ''} ${className ?? ''}`} />;
}

/* ── خطا → پیام ─────────────────────────────────────────
   سرویس بودجه برای قواعد و ورود عملکرد فهرست می‌دهد (blocking، errors)؛
   فقط پیام اول کافی نیست. */
export function errText(e: unknown): string {
  if (e instanceof BudgetConflict) return e.message;
  const body = errorBody(e);
  const base = e instanceof Error ? e.message : String(e);
  if (Array.isArray(body.errors) && body.errors.length) {
    const first = body.errors.slice(0, 3).map((x: any) => (typeof x === 'string' ? x : x.error ?? x.message ?? '')).filter(Boolean);
    return [base, ...first].join(' — ');
  }
  if (Array.isArray(body.blocking) && body.blocking.length) return `${base} (${body.blocking.join('، ')})`;
  return base;
}

export function useToast() {
  const toast = useAppStore((s) => s.toast);
  return useCallback((e: unknown, ok?: string) => {
    if (ok) toast(ok, 'success');
    else toast(errText(e), 'error');
  }, [toast]);
}

/* ── زمینهٔ کاربر بودجه ─────────────────────────────────── */
interface MeCtx { me: BudgetMe | null; error: ApiError | null; can: (c: Cap) => boolean; unitOnly: (c: Cap) => boolean; reload: () => void; money?: number }
const MeContext = createContext<MeCtx>({ me: null, error: null, can: () => false, unitOnly: () => false, reload: () => {} });
export const useBudgetMe = () => useContext(MeContext);

export function BudgetMeProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<BudgetMe | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [tick, setTick] = useState(0);
  /* سوپرادمین بدون «سازمانِ پشتیبانی» ⇒ انتخابگر سازمان، نه پیام فنی سرآیند (v1.4.2) */
  const role = useAppStore((s) => s.session?.role);
  const [supportOrg, setSupportOrg] = useState<string | null>(() => budgetSupportOrg());
  const needsOrg = budgetIsLive && role === 'super_admin' && !supportOrg;
  useEffect(() => {
    if (needsOrg) return;
    let alive = true;
    budgetApi.me().then((m) => { if (alive) { setMe(m); setError(null); } })
      .catch((e) => { if (alive) setError(e instanceof ApiError ? e : new ApiError(0, String(e))); });
    return () => { alive = false; };
  }, [tick, needsOrg, supportOrg]);
  /* تغییر ارز/واحد نمایش ⇒ مقدار زمینه عوض می‌شود ⇒ همهٔ صفحه‌های بودجه با واحد تازه دوباره رندر می‌شوند */
  const money = useMoneyDisplay().v;
  const value = useMemo<MeCtx>(() => ({
    me, error, money,
    can: (c) => !!me?.capabilities?.[c],
    unitOnly: (c) => me?.capabilities?.[c] === 'unit',
    reload: () => setTick((x) => x + 1),
  }), [me, error, money]);
  useEffect(() => {
    let t: ReturnType<typeof setTimeout> | undefined;
    const on = () => { clearTimeout(t); t = setTimeout(() => setTick((x) => x + 1), 400); };
    window.addEventListener(USAGE_EVENT, on);
    return () => { clearTimeout(t); window.removeEventListener(USAGE_EVENT, on); };
  }, []);
  const [offline, setOffline] = useState(false);
  useEffect(() => {
    const on = (e: Event) => setOffline(!!(e as CustomEvent<boolean>).detail);
    window.addEventListener(OFFLINE_EVENT, on);
    return () => window.removeEventListener(OFFLINE_EVENT, on);
  }, []);
  return (
    <MeContext.Provider value={value}>
      <div className="flex items-start gap-2 flex-wrap justify-between">
        {/* پایهٔ ۲۶۰px: روی گوشی انتخاب ارز/واحد به سطر بعد می‌رود، نه اینکه متن را در ستونی
            چندپیکسلی (یک واژه در هر سطر) فشرده کند — گزارش مالک v1.2.0 */}
        <div className="min-w-0" style={{ flex: '1 1 260px' }}>
          {!budgetIsLive && <LocalModeNote />}
          {budgetIsLive && me?.quota && !me.quota.unlimited && <QuotaStrip q={me.quota} />}
        </div>
        {!error && <div className="mb-3"><MoneyDisplayPicker /></div>}
      </div>
      {offline && <div className="mb-3"><Note tone="warning">آفلاین هستید — آخرین نسخهٔ ذخیره‌شده نمایش داده می‌شود؛ ثبت و ویرایش تا وصل شدن ممکن نیست.</Note></div>}
      {budgetIsLive && role === 'super_admin' && supportOrg && (
        <div className="mb-3"><Note tone="info">
          <T>حالت پشتیبانی فقط‌خواندنی — سازمان:</T> <b>{me?.org_name || (typeof window !== 'undefined' ? sessionStorage.getItem('qortex_budget_support_org_name') : '') || '…'}</b>{' '}
          <button type="button" className="text-accent font-semibold" onClick={() => { setBudgetSupportOrg(null); setSupportOrg(null); setMe(null); }}><T>تغییر سازمان</T></button>
        </Note></div>
      )}
      {needsOrg ? <SupportOrgPicker onPick={(id, name) => { try { sessionStorage.setItem('qortex_budget_support_org_name', name); } catch { /* حالت خصوصی */ } setBudgetSupportOrg(id); setSupportOrg(id); setError(null); }} />
        : error ? <AccessError e={error} /> : children}
    </MeContext.Provider>
  );
}

/** سوپرادمین: کدام سازمان را در حالت پشتیبانی (فقط‌خواندنی) ببیند */
function SupportOrgPicker({ onPick }: { onPick: (id: string, name: string) => void }) {
  /* شناسهٔ سرور لازم است، نه شناسهٔ محلی فروشگاه — فهرست از /admin/orgs */
  const [orgs, setOrgs] = useState<{ id: string; name: string }[] | null>(null);
  useEffect(() => {
    orgsApi.list({ page: 1, page_size: 100 }).then((r: any) => setOrgs((r?.items ?? []).map((o: any) => ({ id: String(o.id), name: o.name }))))
      .catch(() => setOrgs([]));
  }, []);
  const [q, setQ] = useState('');
  const list = (orgs ?? []).filter((o) => !q || (o.name ?? '').includes(q)).slice(0, 50);
  return (
    <Card className="animate-in max-w-lg mx-auto mt-6">
      <div className="flex items-center gap-2 mb-2"><Icon name="shield" size={20} className="text-accent" />
        <h2 className="text-lg font-bold"><T>بودجهٔ کدام سازمان را می‌بینید؟</T></h2></div>
      <p className="text-sm text-muted mb-3"><T>مدیر پلتفرم بودجهٔ سازمان‌ها را در حالت پشتیبانیِ فقط‌خواندنی می‌بیند؛ هیچ تغییری ثبت نمی‌شود.</T></p>
      <input className="input mb-2" placeholder="جست‌وجوی نام سازمان" value={q} onChange={(e) => setQ(e.target.value)} />
      <div className="grid gap-1" style={{ maxHeight: 320, overflowY: 'auto' }}>
        {list.map((o) => (
          <button key={o.id} type="button" className="glass-sm p-2 text-start hover:opacity-90" onClick={() => onPick(o.id, o.name)} data-support-org={o.id}>
            {o.name}
          </button>
        ))}
        {orgs === null && <Skeleton h={80} />}
        {orgs !== null && !list.length && <p className="text-sm text-muted"><T>سازمانی پیدا نشد.</T></p>}
      </div>
    </Card>
  );
}

function AccessError({ e }: { e: ApiError }) {
  const reason = (errorBody(e) as any).reason;
  const map: Record<number, { icon: string; title: string; hint: string; tone: 'warning' | 'danger' }> = {
    402: { icon: 'card', title: 'ماژول بودجه در لایسنس سازمان نیست', hint: 'از «خرید و تمدید لایسنس» آن را به پلن اضافه کنید.', tone: 'warning' },
    403: { icon: 'lock', title: 'برای ماژول بودجه نقشی ندارید', hint: e.message || 'از مدیر سازمان بخواهید نقش بودجه‌ای به شما بدهد.', tone: 'danger' },
    503: { icon: 'alert', title: 'سرویس بودجه در دسترس نیست', hint: 'کمی بعد دوباره تلاش کنید.', tone: 'warning' },
    0: { icon: 'alert', title: 'ارتباط با سرور برقرار نشد', hint: 'اتصال شبکه را بررسی کنید.', tone: 'warning' },
  };
  const m = map[e.status] ?? { icon: 'alert', title: 'خطا', hint: e.message, tone: 'danger' as const };
  return (
    <Card className="text-center animate-in max-w-lg mx-auto mt-6">
      <div className="grid place-items-center mb-2" style={{ color: `rgb(var(--${m.tone}))` }}><Icon name={m.icon} size={30} /></div>
      <h2 className="text-lg font-bold mb-1"><T>{m.title}</T></h2>
      <p className="text-sm text-muted mb-3"><T>{m.hint}</T></p>
      {e.status === 402 && <Link href="/app/purchase"><Button variant="primary" icon="card"><T>خرید و ارتقا</T></Button></Link>}
      {/* کد دلیل خام (feature_not_in_plan …) برای کاربر معنایی ندارد؛ فقط برای پشتیبانی در title */}
      {reason && <span className="sr-only" title={reason}>{reason}</span>}
    </Card>
  );
}

/** کورتکس پلاس — سهمیهٔ ماژول بودجه (محاسبه، خروجی، کاربر) از لایسنس؛ نزدیک سقف، راهِ خرید را نشان می‌دهد. */
function QuotaStrip({ q }: { q: NonNullable<BudgetMe['quota']> }) {
  const { lang } = useI18n();
  const item = (label: string, used: number | undefined, max: number | null | undefined) => {
    if (max === null || max === undefined) return null;
    const tight = used !== undefined && max > 0 && used / max >= 0.85;
    return (
      <span className="flex items-center gap-1" style={tight ? { color: 'rgb(var(--danger))' } : undefined}>
        <T>{label}</T> <b className="num">{used !== undefined ? `${faNum(used, lang)} / ` : ''}{faNum(max, lang)}</b>
      </span>
    );
  };
  const tight = [q.calcs, q.exports].some((x) => x && x.max && (x.used ?? 0) / x.max >= 0.85);
  return (
    <div className="text-xs text-muted mb-3 flex items-center gap-3 flex-wrap" aria-label="سهمیهٔ ماژول بودجه">
      <Icon name="gauge" size={14} />
      {item('محاسبه', q.calcs?.used, q.calcs?.max)}
      {item('خروجی', q.exports?.used, q.exports?.max)}
      {item('سقف کاربر بودجه', undefined, q.users?.max)}
      {tight && <Link href="/app/purchase" className="font-semibold" style={{ color: 'rgb(var(--accent))' }}><T>خرید سهمیهٔ بیشتر</T></Link>}
    </div>
  );
}

/** حالت بدون سرور (DATA_MODE=mock): یک خط اطلاع کوچک — بدون انتخابگر نقش. نقش بودجه‌ای از نقش کنسول
    می‌آید و کاربران همان کاربران سازمان‌اند (service.ts › withIdentity). */
function LocalModeNote() {
  return (
    <div className="text-xs text-muted mb-3 flex items-start gap-1.5">
      <Icon name="info" size={14} className="mt-0.5" />
      <T>نسخهٔ آفلاین — محاسبه‌ها از موتور سرویس بودجه‌اند؛ تغییرات تا اتصال به سرور فقط روی همین دستگاه می‌ماند.</T>
    </div>
  );
}

/* ── زمینهٔ بودجهٔ جاری (صفحه‌های [id]) ──────────────────── */
interface BudgetCtx { budget: BudgetView | null; loading: boolean; reload: () => Promise<void>; set: (b: BudgetView) => void }
const BCtx = createContext<BudgetCtx>({ budget: null, loading: true, reload: async () => {}, set: () => {} });
export const useBudget = () => useContext(BCtx);

export function BudgetProvider({ children }: { children: ReactNode }) {
  const params = useParams<{ id: string }>();
  const id = String(params?.id ?? '');
  const [budget, setBudget] = useState<BudgetView | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const reload = useCallback(async () => {
    try { setBudget(await budgetApi.budget(id)); setErr(null); } catch (e) { setErr(errText(e)); } finally { setLoading(false); }
  }, [id]);
  useEffect(() => { void reload(); }, [reload]);
  /* زیرمنوی «بودجهٔ سالانه» در منوی کناری به آخرین بودجهٔ بازشده اشاره می‌کند */
  useEffect(() => { if (budget) rememberBudget(budget.id, budget.title); }, [budget]);
  const value = useMemo(() => ({ budget, loading, reload, set: setBudget }), [budget, loading, reload]);
  if (err && !budget) return <Note tone="danger">{err}</Note>;
  return <BCtx.Provider value={value}>{children}</BCtx.Provider>;
}

/** نوار گام‌های افقیِ اسکرول‌شونده: آیتم data-state="now" را وسط می‌آورد (چرخهٔ عمر، گام‌های ویزارد). */
export function useScrollToNow<E extends HTMLElement>(dep: unknown) {
  const ref = useRef<E>(null);
  useEffect(() => {
    const el = ref.current; const now = el?.querySelector<HTMLElement>('[data-state="now"]');
    if (!el || !now || el.scrollWidth <= el.clientWidth) return;
    el.scrollLeft += now.getBoundingClientRect().left + now.offsetWidth / 2 - (el.getBoundingClientRect().left + el.clientWidth / 2);
  }, [dep]);
  return ref;
}

/* ── نوار چرخهٔ عمر (هفت وضعیت) ─────────────────────────── */
export function Lifecycle({ status }: { status: BudgetView['status'] }) {
  const idx = status === 'returned' ? 0 : LIFECYCLE.indexOf(status);
  /* در گوشی نوار افقی اسکرول می‌شود؛ وضعیت فعلی باید دیده شود نه سه گام اول */
  const ref = useScrollToNow<HTMLOListElement>(idx);
  return (
    <ol ref={ref} className="budget-flow" aria-label="چرخهٔ عمر بودجه">
      {LIFECYCLE.map((s, i) => (
        <li key={s} data-state={i < idx ? 'done' : i === idx ? 'now' : 'next'}>
          <span className="dot" aria-hidden="true">{i < idx ? <Icon name="check" size={12} /> : null}</span>
          <span className="lbl"><T>{STATUS_LABEL[s]}</T></span>
        </li>
      ))}
    </ol>
  );
}

export function StatusBadge({ status }: { status: BudgetView['status'] }) {
  return <Badge tone={STATUS_TONE[status]} dot>{STATUS_LABEL[status]}</Badge>;
}

/* ── قاب صفحه‌های یک بودجه ─────────────────────────────── */
const TABS = BUDGET_TABS;

export function BudgetFrame({ children, actions }: { children: ReactNode; actions?: ReactNode }) {
  const { budget } = useBudget();
  const pathname = usePathname() ?? '';
  const { lang } = useI18n();
  if (!budget) {
    return <div className="grid gap-3"><Skeleton h={68} /><Skeleton h={38} /><Skeleton h={320} /></div>;
  }
  const base = `/app/budget/${budget.id}`;
  return (
    <div className="grid gap-3 min-w-0">
      <Card className="animate-in">
        <div className="flex items-start justify-between gap-3 flex-wrap">
          <div className="flex items-center gap-2 min-w-0">
            <Link href="/app/budget" className="btn btn-ghost btn-icon btn-sm" aria-label="بازگشت به فهرست بودجه‌ها">
              <Icon name={lang === 'fa' ? 'chevronRight' : 'chevronLeft'} size={18} />
            </Link>
            <span className="grid place-items-center rounded-md shrink-0" style={{ width: 40, height: 40, background: 'rgb(var(--accent) / .14)', color: 'rgb(var(--accent-2))' }}>
              <Icon name="wallet" size={20} />
            </span>
            <div className="min-w-0">
              <h1 className="text-lg font-extrabold truncate">{budgetTitle(budget.title, lang)}</h1>
              <div className="text-xs text-muted flex items-center gap-2 flex-wrap">
                <span><T>سال مالی</T> <span className="num">{faNum(budget.fiscal_year, lang)}</span></span>
                <span>·</span>
                <span><T>نسخهٔ</T> <span className="num">{faNum(budget.version_no, lang)}</span></span>
                <StatusBadge status={budget.status} />
              </div>
            </div>
          </div>
          <div className="flex gap-2 flex-wrap">{actions}</div>
        </div>
        <div className="mt-3"><Lifecycle status={budget.status} /></div>
      </Card>
      <nav className="budget-tabs" aria-label="بخش‌های بودجه">
        {TABS.map((t) => {
          const href = t.seg ? `${base}/${t.seg}` : base;
          const active = t.seg ? pathname.startsWith(href) : pathname === base || pathname === `${base}/`;
          return (
            <Link key={t.seg} href={href} className={`btn btn-sm ${active ? 'btn-primary' : 'btn-ghost'}`} aria-current={active ? 'page' : undefined}>
              <Icon name={t.icon} size={14} /><span><T>{t.label}</T></span>
            </Link>
          );
        })}
      </nav>
      {children}
    </div>
  );
}

/* ── پنل قواعد ──────────────────────────────────────────── */
export function RulesPanel({ v, onPick }: { v: Validation | null; onPick?: (lineId: string) => void }) {
  const { lang } = useI18n();
  if (!v) return null;
  const order = (r: RuleResult) => (r.status === 'pass' ? 2 : r.severity === 'error' ? 0 : 1);
  const rows = [...v.results].sort((a, b) => order(a) - order(b) || a.code.localeCompare(b.code));
  const gap = Number(v.balance_gap || 0);
  return (
    <div className="grid gap-2">
      <div className={`balance-bar ${Math.abs(gap) <= 1 ? 'ok' : 'bad'}`}>
        <Icon name={Math.abs(gap) <= 1 ? 'check' : 'alert'} size={16} />
        <span className="flex-1">
          {Math.abs(gap) <= 1
            ? <T>منابع و مصارف نقدی تراز است</T>
            : <>{gap > 0 ? <T>مازاد منابع</T> : <T>کسری منابع</T>}: <MR v={Math.abs(gap)} /></>}
        </span>
        <span className="text-xs">
          <T>منابع</T> <MR v={v.totals.total_sources} /> · <T>مصارف</T> <MR v={v.totals.total_uses} />
        </span>
      </div>
      <ul className="rules-list">
        {rows.map((r) => {
          const tone = r.status === 'pass' ? 'success' : r.status === 'na' ? 'default' : r.severity === 'error' ? 'danger' : 'warning';
          return (
            <li key={r.code} data-tone={tone}>
              <div className="flex items-center gap-2">
                <Badge tone={tone === 'default' ? 'default' : tone}>{r.code}</Badge>
                <span className="font-semibold text-sm flex-1 min-w-0"><T>{r.title}</T></span>
                <span className="text-xs" style={{ color: tone === 'default' ? undefined : `rgb(var(--${tone}))` }}>
                  <T>{r.status === 'pass' ? 'قبول' : r.status === 'na' ? 'نامشخص' : r.severity === 'error' ? 'خطا' : 'هشدار'}</T>
                </span>
              </div>
              {r.status !== 'pass' && r.sides?.left && <RuleSides r={r} />}
              {r.offenders?.length ? (
                <div className="flex gap-1 flex-wrap mt-1">
                  {r.offenders.slice(0, 6).map((o, i) => (
                    <button key={i} type="button" className="badge" onClick={() => o.line_id && onPick?.(o.line_id)} title={o.message}>
                      {o.code ? faNum(o.code, lang) : o.title ?? '—'}
                    </button>
                  ))}
                </div>
              ) : null}
              {r.legal_ref && <div className="text-xs text-muted mt-1"><T>{r.legal_ref}</T></div>}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

/* دو طرف قاعدهٔ ردشده به زبان خوانا: «مقدار فعلی ۶۶٫۷٪ — باید ≤ ۶۰٪»؛ مبالغ بزرگ به میلیون ریال.
   (پیش‌تر عدد خام ریالی با شش رقم اعشار و همان عملگرِ برقرارنشده چاپ می‌شد: «۳۷۱۹۳۶۰۰۰۰۰۰.۰۰۰۰۰۰ = …») */
function RuleSides({ r }: { r: RuleResult }) {
  const { lang } = useI18n();
  const op = (r.expr.match(/(<=|>=|==|!=|<|>|=)\s*[^=<>]*$/)?.[1] ?? '').replace('==', '=');
  const sym: Record<string, string> = { '<=': '≤', '>=': '≥', '=': '=', '<': '<', '>': '>', '!=': '≠' };
  const ratio = r.expr.includes('/');
  const fmtSide = (v: string | null | undefined) => {
    if (v === null || v === undefined || v === '') return '—';
    const n = Number(v);
    if (ratio && Math.abs(n) < 10) return pctOf(n, lang);
    if (Math.abs(n) >= 1_000_000) return `${mr(n, lang)} ${unitLabel(lang)}`;
    return faNum(Number.isInteger(n) ? n : Number(n.toFixed(4)), lang);
  };
  return (
    <div className="text-xs text-muted mt-1 flex flex-wrap gap-x-2">
      <span><T>مقدار</T> <b className="num">{fmtSide(r.sides?.left)}</b></span>
      <span><T>باید</T> <span className="num">{sym[op] ?? op}</span> <b className="num">{fmtSide(r.sides?.right)}</b></span>
    </div>
  );
}

/* ── نمودار ماهانه (SVG سبک، بدون کتابخانه) ─────────────────
   «انتظار» به‌صورت خط، «عملکرد» میله. رنگ از متغیرهای CSS در style —
   نه attribute (تلهٔ CLAUDE.md دربارهٔ var() در attribute). */
export function MonthlyBars({ months, expected, actual, height = 170, xLabel, yLabel }: { months: string[]; expected: number[]; actual: number[]; height?: number; xLabel?: string; yLabel?: string }) {
  const { lang } = useI18n();
  const max = Math.max(1, ...expected, ...actual);
  const n = Math.max(1, months.length);
  const W = 100;
  const w = W / n;
  const y = (v: number) => height - (v / max) * (height - 10);
  const line = expected.map((v, i) => `${i === 0 ? 'M' : 'L'}${(i + 0.5) * w},${y(v)}`).join(' ');
  return (
    <div className="monthly-bars">
      {/* کورتکس پلاس — نام محور عمودی و بیشینهٔ مقیاس (خواستهٔ مالک: محورها نام‌گذاری شوند) */}
      <div className="flex justify-between text-xs text-muted mb-1">
        <span>{yLabel ?? `${lang === 'fa' ? 'مبلغ' : 'Amount'} (${unitLabel(lang)})`}</span>
        <span className="num">{lang === 'fa' ? 'بیشینه' : 'max'} {mr(displayToRialSafe(max), lang)}</span>
      </div>
      <svg viewBox={`0 0 ${W} ${height}`} preserveAspectRatio="none" width="100%" height={height} role="img" aria-label="انتظار و عملکرد ماهانه">
        {[0.25, 0.5, 0.75].map((g) => (
          <line key={g} x1={0} x2={W} y1={y(max * g)} y2={y(max * g)} style={{ stroke: 'rgb(var(--line))', strokeWidth: 1 }} vectorEffect="non-scaling-stroke" />
        ))}
        {actual.map((v, i) => (v > 0 ? (
          <rect key={i} x={i * w + w * 0.2} width={w * 0.6} y={y(v)} height={Math.max(0, height - y(v))}
            style={{ fill: v >= expected[i] * 0.85 ? 'rgb(var(--accent) / .8)' : 'rgb(var(--warning) / .85)' }} />
        ) : null))}
        <path d={line} fill="none" style={{ stroke: 'rgb(var(--text-1))', strokeWidth: 1.5, strokeDasharray: '4 3' }} vectorEffect="non-scaling-stroke" />
      </svg>
      {/* برچسب‌ها بیرون از SVG تا با کشیدن افقی نمودار له نشوند */}
      <div className="monthly-labels" style={{ gridTemplateColumns: `repeat(${n}, minmax(0, 1fr))` }}>
        {months.map((m) => <span key={m}>{m}</span>)}
      </div>
      <div className="text-xs text-muted text-center mt-1">{xLabel ?? (lang === 'fa' ? 'ماه سال مالی' : 'Fiscal month')}</div>
    </div>
  );
}

export function RatioBar({ value, warnBelow, label }: { value: number | null; warnBelow?: number; label?: string }) {
  const v = value ?? 0;
  const tone = warnBelow !== undefined && v < warnBelow ? 'warning' : v > 1 ? 'danger' : 'accent';
  return (
    <div className="ratio-bar" title={label}>
      <span style={{ width: `${Math.min(100, Math.max(0, v * 100))}%`, background: `rgb(var(--${tone}))` }} />
    </div>
  );
}
