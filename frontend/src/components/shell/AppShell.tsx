'use client';
/* پوستهٔ کنسول — سایدبار + تاپ‌بار + سوییچر سازمان.
   سایدبار روی موبایل کشویی است و با کلیک روی پس‌زمینه یا Esc بسته می‌شود. */
import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { Icon } from '@/components/ui/Icon';
import { Avatar, Badge } from '@/components/ui';
import { hasAcceptedCurrentTerms } from '@/lib/selectors';
import { resetTermsSync, useServerTerms, useServerTermsAcceptances } from '@/lib/api/terms-service';
import { signOut } from '@/lib/api/auth-service';
import { resetAvatarCache, useAvatarUrl } from '@/lib/api/avatar-store';
import { resetAttachmentCache } from '@/lib/api/attachment-store';
import { clearBudgetOfflineCache } from '@/lib/budget/service';
import { errText, pullWorkspace, resetWorkspaceSync, startWorkspaceSync, syncIsLive } from '@/lib/api/workspace-sync';
import { configureMoneyDisplay } from '@/lib/money-display';
import { BUDGET_GENERAL, BUDGET_TABS, budgetIdFromPath, lastBudget } from '@/lib/budget/nav';
import { useAppStore, useAppearance, useGrants, useLocalScope } from '@/lib/store/app-store';
import { navFor } from '@/lib/rbac';
import { featureUnlocked } from '@/lib/api/entitlement-service';
import { LICENSE_FREE_NAV, useEntitlement } from '@/lib/api/use-entitlement';
import { ROLE_LABEL } from '@/lib/generated/features';
import { useI18n } from '@/lib/i18n';
import { isMfaRequiredError, onMfaSatisfied, setMfaRequiredHandler } from '@/lib/api/client';
import { toFaDigits } from '@/lib/format';

export function AppShell({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const [menu, setMenu] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const pathname = usePathname();
  const router = useRouter();
  const { t, lang } = useI18n();

  const session = useAppStore((s) => s.session);
  const db = useAppStore((s) => s.db);
  const grants = useGrants();
  const setAppearance = useAppStore((s) => s.setAppearance);
  const appearance = useAppearance();
  const logout = useAppStore((s) => s.logout);
  const commit = useAppStore((s) => s.commit);

  /* جمع‌بودن منو ترجیح کاربر است و باید بین رفرش‌ها بماند. خواندنش در
     effect انجام می‌شود نه در مقدار اولیه، تا رندر سرور و کلاینت یکی
     بمانند و hydration mismatch ندهد. */
  useEffect(() => {
    try { setCollapsed(localStorage.getItem('qortex_sidebar_collapsed') === '1'); } catch { /* حالت خصوصی */ }
  }, []);
  const toggleCollapsed = () => setCollapsed((v) => {
    const next = !v;
    try { localStorage.setItem('qortex_sidebar_collapsed', next ? '1' : '0'); } catch { /* بی‌اهمیت */ }
    return next;
  });

  useEffect(() => { setOpen(false); setMenu(false); }, [pathname]);

  /* ── دکمهٔ بازگشت (همهٔ صفحه‌ها جز داشبورد) ─────────────────
     پشتهٔ مسیرهای بازدیدشده در همین نشست؛ اگر خالی بود (ورود مستقیم با پیوند)، به صفحهٔ
     والد منطقی می‌رود — نه بیرون از برنامه. */
  const trail = useRef<string[]>([]);
  const goingBack = useRef(false);
  useEffect(() => {
    if (!pathname) return;
    if (goingBack.current) { goingBack.current = false; return; }
    const tr = trail.current;
    if (tr[tr.length - 1] !== pathname) tr.push(pathname);
    if (tr.length > 50) tr.shift();
  }, [pathname]);
  const goBack = () => {
    const tr = trail.current;
    tr.pop();
    goingBack.current = true;
    router.push(tr.length ? tr[tr.length - 1] : parentPath(pathname ?? ''));
  };
  /* زیرمنوی بودجه برای همه (سوپرادمین هم) بسته شروع می‌شود و فقط با کلیک کاربر —
     روی خودِ «بودجهٔ سالانه» یا فلش کنارش — باز می‌شود. */
  const [budgetOpen, setBudgetOpen] = useState(false);

  /* v8.3.9: مدیر پلتفرمِ بی ورود دومرحله‌ای — هر درخواستِ غیرِ حساب ۴۰۳ با «X-Qortex-Mfa» می‌گیرد؛
     پوسته بی بارگذاری دوبارهٔ صفحه به «پروفایل ← امنیت» می‌رود (روی خود پروفایل دوباره نه، تا حلقه نشود). */
  const pathRef = useRef(pathname);
  pathRef.current = pathname;
  useEffect(() => {
    setMfaRequiredHandler((reason) => {
      if ((pathRef.current ?? '').startsWith('/app/profile')) return;
      router.push(`/app/profile?tab=security&mfa=${reason === 'org' ? 'org' : 'required'}`);
    });
    return () => setMfaRequiredHandler(null);
  }, [router]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') { setOpen(false); setMenu(false); } };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, []);

  /* قفل اسکرول بدنه وقتی منوی موبایل باز است. بدون این، اسکرول‌کردن منو
     صفحهٔ پشتش را هم می‌برد — همان «تداخل اسکرول» که گزارش شد. پاک‌سازی
     در همهٔ مسیرهای خروج انجام می‌شود تا صفحه قفل نماند. */
  useEffect(() => {
    if (!open) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => { document.body.style.overflow = prev; };
  }, [open]);

  /* هوک باید *پیش از* هر return زودهنگام صدا زده شود، وگرنه ترتیب
     هوک‌ها بین رندرها عوض می‌شود و React می‌شکند. برای همین اینجاست و
     نه پایین‌تر کنار بقیهٔ محاسبات.

     آواتار از کش مشترک می‌آید نه db محلی: عکس روی سرور ذخیره می‌شود و
     دادهٔ محلی هرگز از آن خبردار نمی‌شد — برای همین تصویر هدر و منو
     بعد از آپلود عوض نمی‌شد. */
  const avatarUrl = useAvatarUrl(session?.userId ?? null);
  /* همین قاعده برای دامنهٔ محلی هم هست — پیش از return زودهنگام. */
  const scope = useLocalScope();   // شناسهٔ محلی، نه شناسهٔ سرور
  useServerTermsAcceptances();   // پذیرش قوانین از سرور (حالت api) — نه فقط localStorage
  useServerTerms();              // نسخه و متن جاری قوانین از CMS سرور، نه seed فرانت

  /* وضعیت حق‌استفاده — برای نشان‌دادن قفل روی قابلیت‌های نخریده.
     هوک قبل از هر return زودهنگام می‌آید (تلهٔ ترتیب هوک). */
  const { ent: entitlement } = useEntitlement();

  /* کورتکس پلاس — در حالت api فضای کاری سازمان (طرح‌ها، گردش‌کار، خطوط نظارت…) از سرور
     خوانده و هر تغییر به سرور فرستاده می‌شود (lib/api/workspace-sync.ts). */
  useEffect(() => {
    if (!syncIsLive || !session?.userId) return;
    startWorkspaceSync();
    const pull = () => pullWorkspace().catch((e) => {
      if (isMfaRequiredError(e)) return;   // v8.3.9: راهنمای «پروفایل ← امنیت» کافی است؛ خطای قرمز گمراه‌کننده است
      useAppStore.getState().toast(`بارگذاری فضای کاری از سرور ناموفق بود: ${errText(e)}`, 'error');
    });
    pull();
    return onMfaSatisfied(pull);   // پس از روشن شدن ۲FA همان‌جا دوباره، بی نیاز به بارگذاری دوبارهٔ صفحه
  }, [session?.userId, session?.orgId]);

  /* کورتکس پلاس — ارز و واحد نمایش مبالغِ همین کاربر (lib/money-display.ts) */
  const moneyPref = session ? db.moneyDisplay?.[session.userId] : undefined;
  useEffect(() => { configureMoneyDisplay(moneyPref, db.currencies); }, [moneyPref, db.currencies]);

  if (!session) return null;
  /* ── منو فقط چیزهایی را نشان می‌دهد که واقعاً باز است ──
     خواستهٔ مالک: «مواردی را که هنوز نخریده اصلاً در منو نشان نده».
     پیش از این، آیتم قفل‌دار در منو می‌ماند تا کاربر بداند با ارتقا چه
     چیزی باز می‌شود؛ حالا آن نقش را کاملاً صفحهٔ «خرید و ارتقا» بازی
     می‌کند که همهٔ قابلیت‌ها را با کلید افزودن به سبد نشان می‌دهد.

     دو استثنا که عمدی‌اند:
       • تا وقتی پاسخ سرور نرسیده (`entitlement === null`) چیزی حذف
         نمی‌شود، وگرنه منو یک لحظه خالی می‌پرد و بعد پر می‌شود.
       • «خرید و ارتقا» هرگز حذف نمی‌شود. اگر پلنِ سازمان شامل خودِ
         `purchase` نباشد و آن را هم پنهان کنیم، مشتری در بن‌بست
         می‌ماند: نه قابلیت دارد، نه راهی برای خریدنش. */
  const allItems = navFor(session.role, scope.userId, grants);
  /* بدون لایسنس فعال (هنوز نخریده، در انتظار تأیید، یا منقضی): فقط داشبورد، خرید، پشتیبانی و
     حساب کاربری. طرح، بودجه، اعضا و دعوت پس از تأیید سوپرادمین و به اندازهٔ همان لایسنس باز می‌شوند. */
  const licensed = !entitlement || entitlement.unlimited || entitlement.active;
  const items = !entitlement
    ? allItems
    : allItems.filter((it) => !it.key || it.key === 'purchase'
      || (licensed ? featureUnlocked(entitlement, it.key) : LICENSE_FREE_NAV.has(it.key)));
  const memberships = (db.memberships ?? []).filter((m: any) => m.userId === scope.userId && m.status === 'active');
  const orgs = db.orgs ?? [];
  const org = orgs.find((o: any) => o.id === scope.orgId);
  const unread = (db.notifications ?? []).filter((n: any) => !n.read).length;

  // سوپرادمین سند سازمانی امضا نمی‌کند — مثل دمو مستثناست
  const termsSigned = session.role === 'super_admin'
    || hasAcceptedCurrentTerms(db.terms, db.termsAcceptances, scope.userId);

  /* یک مسیر خروج، دو نقطهٔ فراخوانی (پایین منو و منوی آواتار) — تا رفتار
     این دو هرگز از هم واگرا نشود. */
  const doLogout = () => {
    /* توکن‌های API هم باید پاک شوند، وگرنه ورود بعدی با توکن کاربر
       قبلی بالا می‌آید — نشست ظاهراً عوض شده ولی درخواست‌ها هنوز با
       هویت قبلی می‌روند. signOut را منتظر نمی‌مانیم: خروج نباید به
       در دسترس بودن سرور گره بخورد. */
    void signOut();
    // کش آواتار و پیوست کاربر قبلی نباید به نشست بعدی برسد
    resetAvatarCache();
    resetAttachmentCache();
    // کش آفلاین بودجه (سرویس‌ورکر) دادهٔ مالی است و نباید برای کاربر بعدیِ همین دستگاه بماند
    clearBudgetOfflineCache();
    resetWorkspaceSync();
    resetTermsSync();
    commit((d) => { d.route = '/login'; });
    logout();
    router.push('/login');
  };

  /* سوییچ سازمان نقش را هم عوض می‌کند (تصمیم ۳.۵ — نقش خاصیت عضویت است) */
  const switchOrg = (orgId: string) => {
    const m = memberships.find((x: any) => x.orgId === orgId);
    if (!m) return;
    /* نقش از خودِ عضویت می‌آید (orgRole)، نه از حساب کاربر.
       سازمان در `localOrgId` می‌نشیند نه `orgId`: عضویت‌ها دادهٔ محلی‌اند
       و `orgId` شناسهٔ سرور است — قاطی‌کردنشان یعنی درخواست‌های API با
       شناسهٔ «o1» بروند. */
    useAppStore.getState().setSession({ ...session, localOrgId: orgId, role: m.orgRole });
    router.refresh();
  };

  return (
    <div className="app-root min-h-dvh flex" data-collapsed={collapsed} style={{ flexDirection: 'row' }}>
      <div className="print-footer" aria-hidden>کورتکس پلاس — Qortex Plus · سامانهٔ طرح تجاری و بودجهٔ سالانه</div>
      {open && <div className="fixed inset-0 z-30 lg:hidden" style={{ background: 'rgb(var(--navy) / .4)' }} onClick={() => setOpen(false)} aria-hidden />}

      <aside data-open={open}
        className="sidebar glass fixed lg:sticky top-0 z-40 h-dvh flex flex-col gap-1 p-2 transition-transform"
        style={{ width: 'var(--sidebar-w)', flex: 'none', borderRadius: 0, insetInlineStart: 0 }}
        aria-label={t('منوی اصلی')}>
        {/* لوگوی واقعی و نه آیکون sparkles — فایل از قبل در public/icons
            بود ولی هیچ‌جا استفاده نمی‌شد، پس پنل بی‌لوگو بالا می‌آمد. */}
        <Link href="/app/dashboard" className="sidebar-brand flex items-center gap-2 p-2 mb-1">
          <img src="/icons/icon-256.png" alt="Qortex" width={38} height={38}
            style={{ width: 38, height: 38, objectFit: 'contain', flexShrink: 0 }} />
          <span className="sidebar-label min-w-0 flex-1">
            <span className="font-extrabold text-lg tracking-tight block leading-tight">Qortex <span style={{ color: 'rgb(var(--accent-2))' }}>Plus</span></span>
            <span className="text-faint block truncate" style={{ fontSize: 11 }}>{t(ROLE_LABEL[session.role])}</span>
          </span>
        </Link>

        {/* جمع/باز کردن منو — فقط دسکتاپ. روی موبایل منو کشویی است و
            دکمهٔ همبرگری در تاپ‌بار کارش را می‌کند. */}
        <button className="btn btn-ghost btn-icon hidden lg:grid self-end shrink-0 nav-tip"
          data-tip={t(collapsed ? 'باز کردن منو' : 'جمع کردن منو')}
          onClick={toggleCollapsed} aria-expanded={!collapsed}
          title={t(collapsed ? 'باز کردن منو' : 'جمع کردن منو')}
          aria-label={t(collapsed ? 'باز کردن منو' : 'جمع کردن منو')}>
          {/* منو افقی باز و بسته می‌شود، پس فلش هم باید افقی باشد.
              «chevron» رو به پایین است (m6 9 6 6 6-6) و جهت غلط را
              می‌رساند؛ chevronLeft/Right در extra-icons هستند.
              در راست‌چین، جمع‌کردن یعنی حرکت به راست. */}
          <Icon name={collapsed === (lang === 'fa') ? 'chevronLeft' : 'chevronRight'} size={16} />
        </button>

        <nav className="nav-scroll flex-1 flex flex-col gap-[2px]">
          {items.map((it) => {
            const active = pathname === it.path || pathname.startsWith(`${it.path}/`);
            /* قابلیتی که خریداری نشده، قفل نشان داده می‌شود ولی از منو
               حذف نمی‌شود — کاربر باید *ببیند* چه چیزی با ارتقا باز
               می‌شود، وگرنه هیچ‌وقت نمی‌خرد. کلیک هم بسته نیست: صفحه
               خودش پیام «برای بازکردن، ارتقا دهید» را نشان می‌دهد.

               ⚠️ این فقط نمایش است. گارد واقعی روی سرور است و هر مسیر
               پولی ۴۰۲ می‌دهد. */
            /* تنها آیتمی که ممکن است قفل باشد و همچنان دیده شود،
               «خرید و ارتقا» است — عمداً، تا راه خرید هیچ‌وقت بسته
               نشود. بقیه اصلاً به این حلقه نمی‌رسند. */
            /* راه خرید و بخش‌های آزادِ بی‌لایسنس هرگز قفل نشان داده نمی‌شوند */
            const locked = !!it.key && it.key !== 'purchase' && !(!licensed && LICENSE_FREE_NAV.has(it.key))
              && !featureUnlocked(entitlement, it.key);
            const isBudget = it.path === '/app/budget' && !locked;
            const link = (
              <Link key={it.path} href={it.path}
                onClick={it.path === '/app/budget' ? () => setBudgetOpen(true) : undefined}
                className="btn btn-ghost justify-start w-full nav-tip"
                data-tip={locked ? `${t(it.label)} — ${t('نیازمند ارتقا')}` : t(it.label)}
                style={active
                  ? { background: 'rgb(var(--accent) / .14)', color: 'rgb(var(--accent-2))', fontWeight: 700 }
                  : locked ? { opacity: 0.55 } : undefined}
                aria-current={active ? 'page' : undefined}>
                <Icon name={it.icon} size={17} /><span className="truncate">{t(it.label)}</span>
                {locked && (
                  <Icon name="lock" size={13} className="shrink-0"
                    style={{ marginInlineStart: 'auto', color: 'rgb(var(--warning))' }} />
                )}
              </Link>
            );
            if (!isBudget) return link;
            /* زیرصفحه‌های بودجه زیر همان آیتم (خواستهٔ مالک): فهرست، مقایسه، تازه، تنظیمات و
               زبانه‌های بودجهٔ جاری/آخرین بودجهٔ بازشده */
            const bid = budgetIdFromPath(pathname) ?? lastBudget()?.id ?? null;
            /* زیرمنو به اندازهٔ نقش: ساخت بودجه، خطوط نظارت و تنظیمات برای مدیر سازمان (و ساخت برای
               مدیر پروژه)؛ سوپرادمین فقط مشاهدهٔ پشتیبانی دارد. گارد واقعی در سرویس بودجه است. */
            const r = session.role;
            const allowSub = (p: string) => (p.endsWith('/new') ? r === 'org_admin' || r === 'project_manager'
              : p.endsWith('/settings') || p.endsWith('/pipelines') ? r === 'org_admin' : true);
            const sub = [
              ...BUDGET_GENERAL.filter((g) => allowSub(g.path)).map((g) => ({ href: g.path, label: g.label, icon: g.icon })),
              ...(bid ? BUDGET_TABS.map((tb) => ({ href: `/app/budget/${bid}${tb.seg ? `/${tb.seg}` : ''}`, label: tb.label, icon: tb.icon })) : []),
            ];
            return (
              <div key={it.path} className="nav-group">
                <div className="flex items-center">
                  <div className="flex-1 min-w-0">{link}</div>
                  <button type="button" className="btn btn-ghost btn-icon btn-sm sidebar-label shrink-0"
                    aria-label={budgetOpen ? t('بستن زیرمنو') : t('باز کردن زیرمنو')} aria-expanded={budgetOpen}
                    onClick={() => setBudgetOpen((v) => !v)}>
                    <Icon name="chevronDown" size={14} style={budgetOpen ? { transform: 'rotate(180deg)' } : undefined} />
                  </button>
                </div>
                {budgetOpen && (
                  <div className="nav-sub sidebar-label">
                    {sub.map((s, i) => {
                      const on = pathname === s.href;
                      return (
                        <Link key={s.href} href={s.href} className="btn btn-ghost btn-sm justify-start w-full"
                          style={on ? { color: 'rgb(var(--accent-2))', fontWeight: 700, background: 'rgb(var(--accent) / .08)' } : undefined}
                          aria-current={on ? 'page' : undefined}>
                          <Icon name={s.icon} size={14} /><span className="truncate">{t(s.label)}</span>
                          {i === BUDGET_GENERAL.length && <span className="sr-only">{t('بودجهٔ جاری')}</span>}
                        </Link>
                      );
                    })}
                  </div>
                )}
              </div>
            );
          })}
        </nav>

        {/* پایین منو — همان چیدمان دمو: قوانین، بعد کاربر و خروج.
            هیچ‌کدام قبلاً در فرانت نبود؛ خروج فقط داخل منوی آواتار در
            تاپ‌بار پنهان بود و لینک قوانین اصلاً وجود نداشت. */}
        <hr className="divider" style={{ margin: '6px 0' }} />

        <Link href="/app/terms" className="btn btn-ghost justify-start w-full nav-tip" data-tip={t('قوانین و مقررات')}
          style={{
            fontSize: 12.5,
            ...(pathname === '/app/terms'
              ? { background: 'rgb(var(--accent) / .14)', color: 'rgb(var(--accent-2))' }
              : { color: 'rgb(var(--text-2))' }),
          }}>
          <Icon name="file" size={15} />
          <span className="truncate">{t('قوانین و مقررات')}</span>
          {!termsSigned && <Badge tone="danger">{t('امضا نشده')}</Badge>}
        </Link>

        <div className="sidebar-user glass-sm p-2 flex items-center gap-2">
          <Avatar name={session.name} id={session.userId} size={34} src={avatarUrl} />
          <div className="sidebar-label flex-1 min-w-0">
            <div className="font-semibold truncate" style={{ fontSize: 13 }}>{session.name}</div>
            {org && <div className="text-faint truncate" style={{ fontSize: 11 }}>{org.name}</div>}
          </div>
          <button className="btn btn-ghost btn-icon shrink-0 nav-tip" data-tip={t('خروج')}
            title={t('خروج')} aria-label={t('خروج')}
            style={{ color: 'rgb(var(--danger))' }} onClick={doLogout}>
            <Icon name="logout" size={16} />
          </button>
        </div>
      </aside>

      <div className="flex-1 min-w-0 flex flex-col">
        {/* تاپ‌بار: دکمهٔ منو در یک سر، ابزارها در سر مقابل — روی یک خط.
            قبلاً ابزارها می‌شکستند و به خط دوم می‌رفتند (ارتفاع ثابت + wrap). */}
        <header className="topbar glass sticky top-0 z-20 flex items-center gap-1 px-2 flex-nowrap"
          style={{ height: 'var(--topbar-h)', borderRadius: 0, borderInline: 'none', borderTop: 'none' }}>
          <button className="btn btn-ghost btn-icon lg:hidden shrink-0" onClick={() => setOpen((v) => !v)} aria-label={t('منو')} aria-expanded={open}>
            <Icon name="menu" size={18} />
          </button>

          {memberships.length > 1 && (
            <select className="select shrink" style={{ maxWidth: 190, padding: '5px 9px', fontSize: 'var(--fs-xs)' }} value={scope.orgId ?? ''}
              onChange={(e) => switchOrg(e.target.value)} aria-label={t('سازمان جاری')}>
              {memberships.map((m: any) => {
                const o = orgs.find((x: any) => x.id === m.orgId);
                return <option key={m.orgId} value={m.orgId}>{o?.name ?? m.orgId}</option>;
              })}
            </select>
          )}

          <div className="flex-1 min-w-0" />

          {/* گروه ابزار — همیشه یک ردیف، بدون شکستن */}
          <div className="flex items-center gap-[2px] shrink-0">
            <button className="topbar-btn" onClick={() => setAppearance({ lang: lang === 'fa' ? 'en' : 'fa' })}
              title="Language / زبان" aria-label="Language">
              <span className="en font-bold" data-i18n-skip style={{ fontSize: 11 }}>{lang === 'fa' ? 'EN' : 'فا'}</span>
            </button>
            <button className="topbar-btn" aria-label={t('تغییر تم')}
              onClick={() => setAppearance({ theme: appearance.theme === 'dark' ? 'light' : 'dark' })}>
              <Icon name={appearance.theme === 'dark' ? 'sun' : 'moon'} size={17} />
            </button>
            <Link href="/app/notifications" className="topbar-btn relative" aria-label={t('نوتیفیکیشن‌ها')}>
              <Icon name="bell" size={17} />
              {unread > 0 && <span className="topbar-dot num">{toFaDigits(unread)}</span>}
            </Link>

          <div className="relative">
            <button className="btn btn-ghost gap-1 px-1" onClick={() => setMenu((v) => !v)} aria-haspopup="menu" aria-expanded={menu}>
              <Avatar name={session.name} id={session.userId} size={26} src={avatarUrl} />
              <span className="hidden lg:inline truncate max-w-[110px] text-xs">{session.name}</span>
            </button>
            {menu && (
              <div className="glass-strong absolute p-1 z-50 animate-in" style={{ insetInlineEnd: 0, top: 'calc(100% + 6px)', minWidth: 190 }} role="menu">
                <Link href="/app/profile" className="btn btn-ghost w-full justify-start"><Icon name="users" size={15} /><span>{t('پروفایل من')}</span></Link>
                <Link href="/app/settings" className="btn btn-ghost w-full justify-start"><Icon name="settings" size={15} /><span>{t('تنظیمات من')}</span></Link>
                <hr className="divider" style={{ margin: '4px 0' }} />
                <button className="btn btn-ghost w-full justify-start" style={{ color: 'rgb(var(--danger))' }}
                  onClick={doLogout}>
                  <Icon name="logout" size={15} /><span>{t('خروج')}</span>
                </button>
              </div>
            )}
          </div>
          </div>
        </header>

        <main className="flex-1 p-2 md:p-3 min-w-0" style={{ maxWidth: 1500, width: '100%', marginInline: 'auto' }}>
          {/* «بازگشت» بالای هر صفحه (جز داشبورد) — در نوار بالا جای انتخاب سازمان را روی گوشی می‌گرفت */}
          {pathname !== '/app/dashboard' && (
            <button type="button" className="btn btn-ghost btn-sm gap-1 mb-2 page-back" onClick={goBack}>
              <Icon name={lang === 'fa' ? 'chevronRight' : 'chevronLeft'} size={16} />
              <span>{t('بازگشت')}</span>
            </button>
          )}
          {children}
        </main>
      </div>
    </div>
  );
}

/** والد منطقی هر صفحه برای «بازگشت» وقتی تاریخچه‌ای در نشست نیست */
export function parentPath(p: string): string {
  const m = /^\/app\/budget\/([^/]+)\/[^/]+/.exec(p);
  if (m) return `/app/budget/${m[1]}`;
  if (/^\/app\/budget\/[^/]+$/.test(p)) return '/app/budget';
  if (/^\/app\/proposal\/[^/]+/.test(p) || p === '/app/proposals/new') return '/app/proposals';
  const up = p.replace(/\/[^/]+$/, '');
  return up && up !== '/app' ? up : '/app/dashboard';
}
