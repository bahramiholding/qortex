'use client';
import { useT } from '@/lib/i18n';
/* خرید و ارتقا — دو مسیر:
   ۱) پلن کامل (ارتقای سطح لایسنس)
   ۲) «بستهٔ ارتقا» — طرح/کاربر/ویژگیِ اضافه به هر تعداد، با محاسبهٔ زنده

   مسیر دوم چیزی است که مشتری واقعاً می‌خواهد: نه پرش به پلن گران‌تر،
   بلکه دقیقاً همان سه کاربری که کم دارد.

   ══ باگی که مالک گزارش داد و اینجا رفع شد ══

   «دپارتمان و دعوت و API در منو قفل بود، ولی در صفحهٔ خرید نوشته بود
   فعال است.» علتش یک اشتباهِ ساده ولی پرهزینه بود:

     • **منو** قفل را از سرور می‌خواند (`/entitlements/me`).
     • **صفحهٔ خرید** حالِ قابلیت را از روی *قیمت* حدس می‌زد:
       `price === 0` ⇒ برچسب «رایگان · با پلن فعلی در دسترس».
       و چون نرخِ هیچ قابلیتی هنوز تعریف نشده بود، قیمتِ **همه** صفر
       بود — یعنی هر یازده قابلیت پولی «در دسترس» نشان داده می‌شدند،
       حتی آن‌هایی که سرور قفلشان کرده بود.
     • بدتر: «پرداخت و اعمال فوری» فقط استور مرورگر را عوض می‌کرد.
       سرور هیچ خبری نداشت، پس قفل سرِ جایش می‌ماند.

   حالا هر سه از یک منبع می‌آیند: **سرور**. وضعیت هر قابلیت با
   `featureState()` از پاسخ `/entitlements/me` می‌آید (در پلن /
   خریداری‌شده / قفل)، قیمت‌ها از `/entitlements/rates`، جمع فاکتور از
   `POST /entitlements/quote`، و خرید یک درخواست واقعی می‌سازد که تا
   پرداخت و تأیید سوپرادمین اعمال نمی‌شود.

   ⚠️ قاعده‌ای که نباید بشکند: **هیچ قابلیتی «فعال» نشان داده نمی‌شود
   مگر سرور گفته باشد.** قیمتِ صفر یعنی «نرخش تعریف نشده»، نه «رایگان
   است». */
import { T } from '@/components/ui/T';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { Badge, Button, Card, Empty, Field, Icon, Input, Note, SectionTitle, Switch, Table, Tabs, Money } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore } from '@/lib/store/app-store';
import { toEnDigits, fmt, fmtDec, toFaDigits, toJalali } from '@/lib/format';
import { budgetRates, DEFAULT_RATES, emptyCart, priceCart, sellableFeatures, type AddOnRates, type CartSelection, type CartTotals } from '@/lib/entitlements';

/** بدنهٔ پیش‌فاکتور/خرید — فقط «انتخاب»، هرگز مبلغ */
const cartPayload = (c: CartSelection) => ({
  proposals: c.proposals, users: c.users, features: c.features,
  budgetUsers: c.budgetUsers ?? 0, budgetCalcPacks: c.budgetCalcPacks ?? 0, budgetExportPacks: c.budgetExportPacks ?? 0,
  budgetBudgets: c.budgetBudgets ?? 0,
});
import {
  entitlementIsLive, featureState, getRates, quoteCart,
  type PurchaseRequestRow, type ServerPlan,
} from '@/lib/api/entitlement-service';
import { useEntitlement } from '@/lib/api/use-entitlement';
import { cancelAny, listPlans, myRequestsAny, payAny, requestAddonsAny, requestPlanAny } from '@/lib/api/purchase-flow';

/** وضعیت درخواست خرید روی سرور — همان واژگان `PurchaseRequest.status`. */
const REQ_STATUS_FA: Record<string, string> = {
  awaiting_payment: 'در انتظار پرداخت',
  awaiting_approval: 'در انتظار تأیید پشتیبانی',
  approved: 'تأیید و اعمال شد',
  rejected: 'رد شد',
  cancelled: 'لغو شد',
};

export default function PurchasePage() {
  const db = useAppStore((s) => s.db);
  const toast = useAppStore((s) => s.toast);

  const [tab, setTab] = useState<'upgrade' | 'plans' | 'history'>('upgrade');
  const [cart, setCart] = useState<CartSelection>(emptyCart);
  const [code, setCode] = useState('');
  const [applied, setApplied] = useState<any>(null);

  /* ── وضعیت لایسنس: سرور (api) یا محاسبهٔ محلی با همان قواعد (نمایشی) ── */
  const { ent, reload: reloadEnt } = useEntitlement();
  const [serverRates, setServerRates] = useState<AddOnRates | null>(null);
  const [plansLive, setPlansLive] = useState<ServerPlan[]>([]);
  const [requests, setRequests] = useState<PurchaseRequestRow[]>([]);
  /* پاسخ سرور همان شکل `CartTotals` را دارد (موتور قیمت در دو جا
     نوشته شده و آزمون تطابق نگهش می‌دارد)، پس تایپ یکی می‌ماند. */
  const [serverTotals, setServerTotals] = useState<CartTotals | null>(null);
  const [busy, setBusy] = useState('');

  const reloadServer = useCallback(() => {
    reloadEnt();
    void listPlans().then(setPlansLive).catch(() => setPlansLive([]));
    void myRequestsAny().then(setRequests).catch(() => setRequests([]));
    if (!entitlementIsLive) return;
    void getRates().then((r) => setServerRates(r as AddOnRates | null)).catch(() => setServerRates(null));
  }, []);
  useEffect(() => { reloadServer(); }, [reloadServer, db.purchaseRequests, db.licenses]);
  const pending = requests.find((r) => r.status === 'awaiting_payment' || r.status === 'awaiting_approval');
  /* سازمانِ بی‌لایسنس اول باید پلن بگیرد — صفحه مستقیم روی «پلن‌ها» باز می‌شود (یا هر زبانه‌ای که در نشانی آمده) */
  const [tabChosen, setTabChosen] = useState(false);
  useEffect(() => {
    if (tabChosen || !ent) return;
    setTabChosen(true);
    const q = typeof window !== 'undefined' ? new URLSearchParams(window.location.search).get('tab') : null;
    if (q === 'plans' || q === 'history' || q === 'upgrade') setTab(q);
    else if (!ent.active) setTab(pending ? 'history' : 'plans');
  }, [ent, pending, tabChosen]);

  const rates: AddOnRates = entitlementIsLive && serverRates
    ? { ...DEFAULT_RATES, ...serverRates }
    : { ...DEFAULT_RATES, ...(db.addOnRates ?? {}) };

  /* محاسبهٔ زنده — با هر کلیک روی +/− دوباره اجرا می‌شود.

     در حالت اتصال به سرور، عددِ نهایی از خودِ سرور می‌آید
     (`POST /entitlements/quote`) و محاسبهٔ مرورگر فقط تا رسیدن پاسخ
     نشان داده می‌شود. اعتماد به مبلغِ کلاینت الگوی ممنوع این پروژه
     است — سرور هنگام خرید هم دوباره خودش قیمت را حساب می‌کند. */
  const localTotals = useMemo(() => priceCart(cart, rates), [cart, rates]);
  const totals = (entitlementIsLive && serverTotals) ? serverTotals : localTotals;

  useEffect(() => {
    if (!entitlementIsLive) return;
    if (!priceCart(cart, rates).hasAnything && !cart.features.length) { setServerTotals(null); return; }
    let alive = true;
    const timer = setTimeout(() => {
      void quoteCart(cartPayload(cart))
        .then((t) => { if (alive) setServerTotals(t as unknown as CartTotals); })
        .catch(() => { if (alive) setServerTotals(null); });
    }, 250);   // ضربه‌گیر: هر کلیک +/− یک درخواست نزند
    return () => { alive = false; clearTimeout(timer); };
  }, [cart]);
  const codeDiscount = useMemo(() => {
    if (!applied) return 0;
    return applied.kind === 'percent'
      ? Math.round(totals.taxable * (applied.value / 100) * 100) / 100
      : Math.min(totals.taxable, applied.value);
  }, [applied, totals.taxable]);
  const payable = Math.max(0, Math.round((totals.total - codeDiscount) * 100) / 100);


  /* کورتکس پلاس — ماژول بودجه: سهمیه فقط وقتی معنا دارد که خودِ ماژول باز باشد یا همین سبد بخردش */
  const br = budgetRates(rates);
  const budgetOwned = ent ? featureState(ent, 'budget') !== 'locked' : false;
  const budgetInCart = cart.features.includes('budget');
  const bq = ent?.budget ?? null;
  const stepB = (key: 'budgetUsers' | 'budgetCalcPacks' | 'budgetExportPacks' | 'budgetBudgets', delta: number) =>
    setCart((c) => ({ ...c, [key]: Math.max(0, (c[key] ?? 0) + delta) }));

  const step = (key: 'proposals' | 'users', delta: number) =>
    setCart((c) => ({ ...c, [key]: Math.max(0, (c[key] as number) + delta) }));

  const toggleFeature = (key: string) =>
    setCart((c) => ({ ...c, features: c.features.includes(key) ? c.features.filter((x) => x !== key) : [...c.features, key] }));

  /* خرید — در هر دو حالت چیزی فوراً اعمال نمی‌شود: درخواست ساخته می‌شود،
     پرداخت (آنلاین یا دستی) و سپس تأیید پشتیبانی آن را روی لایسنس می‌نشاند. */
  const checkout = async () => {
    if (!totals.hasAnything && !cart.features.length) return;
    if (!ent?.licenseId || !ent.active) {
      toast('لایسنس فعالی برای سازمان شما پیدا نشد — اول یک پلن تهیه کنید.', 'error');
      setTab('plans');
      return;
    }
    setBusy('addons');
    try {
      await requestAddonsAny(ent.licenseId, cart, cartPayload(cart));
      setCart(emptyCart()); setApplied(null); setCode(''); setServerTotals(null);
      reloadServer();
      setTab('history');
      toast('درخواست خرید ثبت شد — پس از پرداخت و تأیید، روی لایسنس اعمال می‌شود.', 'success');
    } catch (e) {
      toast((e as Error)?.message || 'ثبت درخواست خرید انجام نشد.', 'error');
    } finally {
      setBusy('');
    }
  };

  const buyPlan = async (planId: string, name: string) => {
    setBusy(planId);
    try {
      await requestPlanAny(planId, ent?.hasLicense === true);
      reloadServer();
      setTab('history');
      toast(`درخواست پلن «${name}» ثبت شد — پس از پرداخت و تأیید فعال می‌شود.`, 'success');
    } catch (e) {
      toast((e as Error)?.message || 'ثبت درخواست پلن انجام نشد.', 'error');
    } finally {
      setBusy('');
    }
  };

  const pay = async (id: string) => {
    setBusy(id);
    try {
      await payAny(id);
      reloadServer();
      if (!entitlementIsLive) toast('پرداخت انجام شد — درخواست در صف تأیید پشتیبانی است.', 'success');
    } catch (e) {
      const st = (e as { status?: number })?.status;
      toast(st === 503 ? 'پرداخت آنلاین فعلاً فعال نیست؛ پس از پرداخت دستی، پشتیبانی درخواست را تأیید می‌کند.'
        : (e as Error)?.message || 'پرداخت آغاز نشد.', st === 503 ? 'info' : 'error');
    } finally {
      setBusy('');
    }
  };

  const cancel = async (id: string) => {
    setBusy(id);
    try { await cancelAny(id); reloadServer(); toast('درخواست لغو شد.', 'info'); }
    catch (e) { toast((e as Error)?.message || 'لغو انجام نشد.', 'error'); }
    finally { setBusy(''); }
  };

  return (
    <div className="grid gap-3">
      <PageHeader icon="card" title="خرید و ارتقا" sub="سهمیهٔ لایسنس خود را دقیقاً به اندازهٔ نیاز بالا ببرید" />

      {/* ── وضعیت واقعی از سرور ──
          این کارت همان چیزی را نشان می‌دهد که گاردِ سرور می‌بیند؛ اگر
          با منو فرق داشت، یکی از این دو دروغ می‌گوید. */}
      {ent && (
        <Card>
          <SectionTitle icon="key" title="وضعیت لایسنس شما"
            sub={ent.hasLicense ? `پلن ${ent.planName}` : 'بدون لایسنس فعال'} />
          {pending && (
            <Note tone="info">
              {pending.status === 'awaiting_payment'
                ? <T>درخواست شما ثبت شده و در انتظار پرداخت است — از تب «تاریخچه» پرداخت کنید.</T>
                : <T>پرداخت ثبت شد؛ درخواست در صف تأیید پشتیبانی است و پس از تأیید فعال می‌شود.</T>}
            </Note>
          )}
          {!ent.hasLicense || !ent.active ? (
            <Note tone="warning">
              {ent.status === 'expired'
                ? <T>لایسنس سازمان منقضی شده است — برای ادامه، از تب «پلن‌ها» تمدید کنید.</T>
                : <T>سازمان شما لایسنس فعالی ندارد. از تب «پلن‌ها» یکی را درخواست کنید؛ پس از تأیید، ثبت طرح، بودجه و دعوت اعضا باز می‌شود.</T>}
            </Note>
          ) : (
            <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))' }}>
              <QuotaBox icon="file" label="طرح" used={ent.proposalsUsed} total={ent.maxProposals} />
              <QuotaBox icon="users" label="کاربر" used={ent.usersCount} total={ent.maxUsers} />
              {budgetOwned && (
                <QuotaBox icon="wallet" label="بودجهٔ سالانه (سال مالی)" used={0} total={ent.maxBudgets ?? 0} hideUsed />
              )}
              <div className="glass-sm p-2">
                <div className="text-xs text-muted mb-1"><T>باز در پلن شما</T></div>
                <div className="flex gap-1 flex-wrap">
                  {ent.planFeatures.length
                    ? ent.planFeatures.map((k) => (
                      <Badge key={k} tone="success" dot>{labelOf(k)}</Badge>))
                    : <span className="text-sm text-muted">—</span>}
                </div>
                {ent.extraFeatures.length > 0 && (
                  <>
                    <div className="text-xs text-muted mt-2 mb-1"><T>افزودنیِ خریداری‌شده</T></div>
                    <div className="flex gap-1 flex-wrap">
                      {ent.extraFeatures.map((k) => <Badge key={k} tone="accent">{labelOf(k)}</Badge>)}
                    </div>
                  </>
                )}
              </div>
              <div className="glass-sm p-2">
                <div className="text-xs text-muted mb-1"><T>انقضا</T></div>
                <div className="num font-bold">{ent.expiresAtISO ? toJalali(ent.expiresAtISO) : '—'}</div>
                {ent.daysLeft !== null && (
                  <div className="text-xs text-muted mt-1">
                    <span className="num">{toFaDigits(ent.daysLeft)}</span> <T>روز مانده</T>
                  </div>
                )}
              </div>
            </div>
          )}
        </Card>
      )}

      <Tabs active={tab} onChange={(k) => setTab(k as any)} tabs={[
        { key: 'upgrade', label: 'بستهٔ ارتقا', icon: 'plus' },
        { key: 'plans', label: 'پلن‌ها', icon: 'card' },
        { key: 'history', label: 'تاریخچه', icon: 'clock' },
      ]} />

      {/* دو ستون فقط در عرض پهن؛ روی گوشی فاکتور زیر سبد می‌آید (پیش‌تر دو ستون باریک و فاکتورِ
          چسبان روی کارت‌ها می‌افتاد — گزارش مالک) */}
      {tab === 'upgrade' && (
        <div className="purchase-layout">
          <div className="grid gap-3 min-w-0">
            <Card>
              <SectionTitle icon="file" title="طرح و کاربر اضافه" sub="هر تعداد که لازم دارید" />
              <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))' }}>
                <Stepper icon="file" label="طرح اضافه" unit={rates.proposal} value={cart.proposals}
                  onStep={(d) => step('proposals', d)} onSet={(v) => setCart((c) => ({ ...c, proposals: v }))} />
                <Stepper icon="users" label="کاربر اضافه" unit={rates.user} value={cart.users}
                  onStep={(d) => step('users', d)} onSet={(v) => setCart((c) => ({ ...c, users: v }))} />
              </div>
              {(rates.volumeTiers ?? []).length > 0 && (
                <div className="mt-2 text-xs text-muted">
                  تخفیف پلکانی: {(rates.volumeTiers ?? []).map((t) => `از ${toFaDigits(t.minQty)} عدد ${toFaDigits(t.discountPct)}٪`).join(' · ')}
                </div>
              )}
            </Card>

            <Card>
              <SectionTitle icon="wallet" title="ماژول بودجهٔ سالانه"
                sub={budgetOwned ? 'ماژول فعال است — سهمیهٔ بیشتر به اندازهٔ نیاز' : 'ماژول را فعال کنید؛ سهمیهٔ همراه با آن می‌آید'} />
              {budgetOwned && bq && !bq.unlimited && (
                <div className="grid gap-2 mb-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))' }}>
                  <QuotaBox icon="wallet" label="تعداد بودجه" used={0} total={bq.budgets?.max ?? ent?.maxBudgets ?? 0} hideUsed />
                  <QuotaBox icon="users" label="کاربر بودجه" used={0} total={bq.users.max ?? 0} hideUsed />
                  <QuotaBox icon="refresh" label="محاسبه" used={bq.calcs.used} total={bq.calcs.max ?? 0} />
                  <QuotaBox icon="download" label="خروجی PDF/اکسل" used={bq.exports.used} total={bq.exports.max ?? 0} />
                </div>
              )}
              {!budgetOwned && (
                <div className="glass-sm p-2 flex items-center gap-2 mb-2" style={budgetInCart ? { borderColor: 'rgb(var(--accent))' } : undefined}>
                  <Icon name="wallet" size={16} className="text-accent" />
                  <div className="flex-1 min-w-0">
                    <div className="font-semibold text-sm"><T>فعال‌سازی ماژول بودجه</T></div>
                    <div className="text-xs text-muted">
                      {(rates.features?.budget ?? 0) > 0 ? <Money value={toFaDigits(fmtDec(rates.features?.budget ?? 0, 2))} /> : <T>نرخ هنوز تعریف نشده</T>}
                      {' · '}<T>همراه با</T> {toFaDigits(br.included.users)} <T>کاربر</T>، {toFaDigits(br.included.calcs)} <T>محاسبه</T>، {toFaDigits(br.included.exports)} <T>خروجی</T>
                    </div>
                  </div>
                  <Switch checked={budgetInCart} onChange={() => toggleFeature('budget')} ariaLabel="افزودن ماژول بودجه به سبد" />
                </div>
              )}
              <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', opacity: budgetOwned || budgetInCart ? 1 : 0.55 }}>
                <Stepper icon="wallet" label="بودجهٔ سالانهٔ اضافه (سال مالی)" unit={br.budget} value={cart.budgetBudgets ?? 0}
                  onStep={(d) => stepB('budgetBudgets', d)} onSet={(v) => setCart((c) => ({ ...c, budgetBudgets: v }))} disabled={!budgetOwned && !budgetInCart} />
                <Stepper icon="users" label="کاربر بودجهٔ اضافه" unit={br.user} value={cart.budgetUsers ?? 0}
                  onStep={(d) => stepB('budgetUsers', d)} onSet={(v) => setCart((c) => ({ ...c, budgetUsers: v }))} disabled={!budgetOwned && !budgetInCart} />
                <Stepper icon="refresh" label={`بستهٔ ${toFaDigits(br.calcPackSize)} محاسبه`} unit={br.calcPack} value={cart.budgetCalcPacks ?? 0}
                  onStep={(d) => stepB('budgetCalcPacks', d)} onSet={(v) => setCart((c) => ({ ...c, budgetCalcPacks: v }))} disabled={!budgetOwned && !budgetInCart} />
                <Stepper icon="download" label={`بستهٔ ${toFaDigits(br.exportPackSize)} خروجی`} unit={br.exportPack} value={cart.budgetExportPacks ?? 0}
                  onStep={(d) => stepB('budgetExportPacks', d)} onSet={(v) => setCart((c) => ({ ...c, budgetExportPacks: v }))} disabled={!budgetOwned && !budgetInCart} />
              </div>
            </Card>

            <Card>
              <SectionTitle icon="lock" title="همهٔ قابلیت‌ها"
                sub="آنچه دارید «فعال» است؛ بقیه را با کلید کنارشان به سبد اضافه کنید" />
              <div className="grid gap-1" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(250px, 1fr))' }}>
                {sellableFeatures().map((f) => {
                  const price = rates.features?.[f.key] ?? 0;
                  /* ⚠️ وضعیت **فقط** از سرور می‌آید. قبلاً از روی
                     `price === 0` نتیجه می‌گرفت «با پلن فعلی در دسترس»
                     — که هیچ ربطی به لایسنس نداشت و باعث همان تناقضِ
                     «در خرید فعال، در منو قفل» شد. */
                  const state = featureState(ent, f.key);
                  const already = state === 'in_plan' || state === 'purchased';
                  const priced = price > 0;
                  const on = cart.features.includes(f.key);
                  return (
                    <div key={f.key} className="glass-sm p-2 flex items-center gap-2"
                      style={on ? { borderColor: 'rgb(var(--accent))' } : already ? { opacity: .6 } : undefined}>
                      <Icon name={f.icon} size={16} className="text-accent" />
                      <div className="flex-1 min-w-0">
                        <div className="font-semibold text-sm truncate">{f.label}</div>
                        {/* واحد باید سمت *چپ* عدد بنشیند («۱۵ میلیون ریال»).
                            رشتهٔ «عدد + واحد» داخل عنصری با کلاس .num — که
                            direction: ltr دارد — واحد را به راستِ عدد می‌انداخت.
                            Money عدد و واحد را دو عنصر جدا نگه می‌دارد. */}
                        <div className="text-xs text-muted">
                          {already
                            ? (state === 'purchased'
                              ? <T>جداگانه خریداری شده</T>
                              : <T>در پلن فعلی شما باز است</T>)
                            : priced
                              ? <Money value={toFaDigits(fmtDec(price, 2))} />
                              : <T>نرخ این قابلیت هنوز تعریف نشده — هنگام تأیید قیمت‌گذاری می‌شود</T>}
                        </div>
                      </div>
                      {/* خریده‌شده → «فعال». نخریده → کلید افزودن به سبد.
                          ⚠️ کلید برای قابلیتِ بدون نرخ هم باز می‌ماند:
                          پنهان‌کردنش یعنی مشتری راهی برای درخواستش ندارد.
                          قیمت را سرور هنگام پیش‌فاکتور و تأیید حساب می‌کند. */}
                      {already
                        ? <Badge tone="success" dot><T>فعال</T></Badge>
                        : <Switch checked={on} onChange={() => toggleFeature(f.key)}
                            ariaLabel={`افزودن ${f.label} به سبد`} />}
                    </div>
                  );
                })}
              </div>
            </Card>
          </div>

          {/* فاکتور زنده */}
          <div>
            <Card className="purchase-invoice">
              <SectionTitle icon="card" title="فاکتور" sub="با هر تغییر، همین‌جا محاسبه می‌شود" />
              {!totals.hasAnything ? (
                <Empty icon="card" title="سبد خالی است" hint="طرح، کاربر یا ویژگی اضافه کنید تا مبلغ محاسبه شود." />
              ) : (
                <>
                  {/* اقلام به‌صورت فهرست، نه جدول سه‌ستونه: در ستون باریک فاکتور، ستون‌های «تعداد» و «مبلغ»
                      بیرون می‌افتادند و فقط نام اقلام دیده می‌شد (آزمون سرتاسری ۱٫۲). */}
                  <div className="grid gap-1">
                    {totals.lines.map((l) => (
                      <div key={l.kind + l.key} className="flex items-start gap-2 py-1" style={{ borderBottom: '1px solid rgb(var(--line))' }}>
                        <div className="flex-1 min-w-0">
                          <div className="font-semibold text-sm">{toFaDigits(l.label)}</div>
                          <div className="text-xs text-muted">
                            <span className="num">{toFaDigits(l.qty)}</span> × <span className="num">{toFaDigits(fmtDec(l.unitPrice, 2))}</span>
                            {l.discountPct > 0 && <span style={{ color: 'rgb(var(--success))' }}> · تخفیف {toFaDigits(l.discountPct)}٪</span>}
                          </div>
                        </div>
                        <div className="num font-semibold shrink-0">{toFaDigits(fmtDec(l.net, 2))}</div>
                      </div>
                    ))}
                  </div>
                  <div className="grid gap-1 mt-3 text-sm">
                    <Row label="جمع" value={fmtDec(totals.subtotal, 2)} />
                    {totals.discount > 0 && <Row label="تخفیف حجمی" value={`− ${fmtDec(totals.discount, 2)}`} tone="success" />}
                    {codeDiscount > 0 && <Row label={`کد ${applied?.code}`} value={`− ${fmtDec(codeDiscount, 2)}`} tone="success" />}
                    <Row label={`مالیات ${toFaDigits(totals.vatPct)}٪`} value={fmtDec(totals.vat, 2)} />
                    <hr className="divider" style={{ margin: '4px 0' }} />
                    <div className="flex items-center justify-between">
                      <span className="font-bold"><T>مبلغ قابل پرداخت</T></span>
                      <span className="num font-extrabold" style={{ fontSize: 'var(--fs-num-sm)', color: 'rgb(var(--accent-2))' }}>
                        <Money value={toFaDigits(fmtDec(payable, 2))} />
                      </span>
                    </div>
                  </div>

                  <div className="flex gap-1 items-end mt-3">
                    <Field label="کد تخفیف"><Input ltr value={code} onChange={(e) => setCode(e.target.value)} style={{ padding: '6px 9px' }} /></Field>
                    <Button size="sm" variant="soft" onClick={() => {
                      const d = (db.discountCodes ?? []).find((x: any) => x.code?.toLowerCase() === code.trim().toLowerCase() && x.isActive !== false);
                      if (!d) { setApplied(null); return toast('کد تخفیف معتبر نیست.', 'error'); }
                      setApplied(d); toast(`کد «${d.code}» اعمال شد.`, 'success');
                    }}><T>اعمال</T></Button>
                  </div>

                  {/* متن دکمه باید همان کاری را بگوید که واقعاً می‌کند:
                      روی سرور یک *درخواست* ساخته می‌شود، نه اعمال فوری. */}
                  <Button variant="primary" icon="card" className="w-full mt-3"
                    disabled={busy === 'addons' || !!pending} onClick={() => void checkout()}>
                    <T>ثبت درخواست خرید</T>
                  </Button>
                  <div className="text-xs text-muted mt-1">
                    {pending ? <T>یک درخواست باز دارید؛ پس از نتیجهٔ آن، درخواست تازه ثبت کنید.</T>
                      : <T>پس از پرداخت و تأیید پشتیبانی، روی لایسنس اعمال می‌شود.</T>}
                  </div>
                  <Button variant="ghost" size="sm" className="w-full mt-1" onClick={() => { setCart(emptyCart()); setApplied(null); }}><T>خالی‌کردن سبد</T></Button>
                </>
              )}
            </Card>
          </div>
        </div>
      )}

      {tab === 'plans' && (
        <div className="grid gap-3">
          <Note tone="info">
            <T>این فهرست از سرور می‌آید و دقیقاً همان چیزی است که گاردِ لایسنس می‌بیند. تیکِ سبز یعنی آن پلن این قابلیت را باز می‌کند.</T>
          </Note>
          <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(280px, 100%), 1fr))' }}>
            {plansLive.map((p) => {
              const current = ent?.planName === p.name;
              return (
                <Card key={p.id} className="flex flex-col gap-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-md">{p.name}</span>
                    {current && <Badge tone="success" dot><T>پلن فعلی شما</T></Badge>}
                  </div>
                  <Money className="font-extrabold" style={{ fontSize: 'var(--fs-num-sm)' }}
                    value={toFaDigits(fmt(p.priceRial))} />
                  {p.description && <div className="text-xs text-muted">{p.description}</div>}
                  <ul className="text-sm grid gap-1 text-muted">
                    <li><T>سقف طرح:</T> <span className="num">{toFaDigits(fmt(p.maxProposals + p.freeProposalCount))}</span></li>
                    {p.features.includes('budget') && (
                      <li><T>تعداد بودجهٔ سالانه:</T> <span className="num">{toFaDigits(fmt(p.maxBudgets))}</span></li>
                    )}
                    <li><T>سقف کاربر:</T> <span className="num">{toFaDigits(fmt(p.maxUsers))}</span></li>
                    <li><T>مدت:</T> <span className="num">{toFaDigits(fmt(p.durationDays))}</span> <T>روز</T></li>
                  </ul>

                  {/* چه چیزی باز می‌شود — همان کلیدهایی که گارد می‌سنجد */}
                  <div className="grid gap-1">
                    {sellableFeatures().map((f) => {
                      const included = p.features.includes(f.key);
                      return (
                        <div key={f.key} className="flex items-center gap-1 text-xs"
                          style={included ? undefined : { opacity: .45 }}>
                          <Icon name={included ? 'check' : 'x'} size={13}
                            style={{ color: included ? 'rgb(var(--success))' : 'rgb(var(--text-2))' }} />
                          <span className="truncate">{f.label}</span>
                        </div>
                      );
                    })}
                  </div>

                  <Button variant="primary" icon="card" className="mt-auto"
                    disabled={busy === p.id || !!pending || (current && ent?.active)}
                    onClick={() => void buyPlan(p.id, p.name)}>
                    {current && ent?.active ? <T>همین پلن را دارید</T> : current ? <T>تمدید این پلن</T> : <T>درخواست این پلن</T>}
                  </Button>
                </Card>
              );
            })}
          </div>
          {plansLive.length === 0 && <Empty icon="card" title="پلنی روی سرور تعریف نشده" />}
        </div>
      )}

      {tab === 'history' && (
        <Card>
          <SectionTitle icon="clock" title="درخواست‌های خرید"
            sub="وضعیت واقعی روی سرور — تا تأیید نشود روی لایسنس اعمال نمی‌شود" />
          <Table nowrapHead head={['تاریخ', 'نوع', 'پلن', 'مبلغ (ریال)', 'وضعیت', '']}
            empty={<Empty icon="card" title="درخواستی ثبت نشده" />}>
            {requests.map((r) => (
              <tr key={r.id}>
                <td className="num">{r.createdAtISO ? toJalali(r.createdAtISO.slice(0, 10)) : '—'}</td>
                <td>
                  <Badge tone={r.requestType === 'addon' ? 'accent' : 'default'}>
                    {r.requestType === 'addon' ? 'بستهٔ ارتقا' : r.requestType === 'renewal' ? 'تمدید' : 'پلن'}
                  </Badge>
                </td>
                <td>{r.planName ?? '—'}</td>
                <td className="num">{r.priceRial === null ? '—' : toFaDigits(fmt(r.priceRial))}</td>
                <td>
                  <Badge dot tone={r.status === 'approved' ? 'success'
                    : r.status === 'rejected' || r.status === 'cancelled' ? 'danger' : 'warning'}>
                    {REQ_STATUS_FA[r.status] ?? r.status}
                  </Badge>
                </td>
                <td>
                  {r.status === 'awaiting_payment' && (
                    <div className="flex gap-1">
                      <Button size="sm" icon="card" disabled={busy === r.id} onClick={() => void pay(r.id)}><T>پرداخت آنلاین</T></Button>
                      <Button size="sm" variant="ghost" disabled={busy === r.id} onClick={() => void cancel(r.id)}><T>لغو</T></Button>
                    </div>
                  )}
                  {r.status === 'awaiting_approval' && <span className="text-xs text-muted"><T>در صف تأیید</T></span>}
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}

    </div>
  );
}

/** برچسب فارسی یک کلید قابلیت — از همان فهرستی که منو و گارد می‌شناسند. */
function labelOf(key: string): string {
  return sellableFeatures().find((f) => f.key === key)?.label ?? key;
}

function Row({ label, value, tone }: { label: string; value: string; tone?: 'success' }) {
  return (
    <div className="flex items-center justify-between">
      <span className="text-muted">{label}</span>
      <span className="num" style={tone ? { color: 'rgb(var(--success))' } : undefined}>{toFaDigits(value)}</span>
    </div>
  );
}

function QuotaBox({ icon, label, used, total, hideUsed }: { icon: string; label: string; used: number; total: number; hideUsed?: boolean }) {
  if (hideUsed) {
    return (
      <div className="glass-sm p-2">
        <div className="flex items-center gap-1 text-xs text-muted mb-1"><Icon name={icon} size={13} />{label}</div>
        <div className="num font-bold">{toFaDigits(total)} <span className="text-muted font-normal text-xs"><T>سقف</T></span></div>
      </div>
    );
  }
  const pct = total > 0 ? Math.min(100, (used / total) * 100) : 0;
  const tight = pct >= 85;
  return (
    <div className="glass-sm p-2">
      <div className="flex items-center gap-1 text-xs text-muted mb-1"><Icon name={icon} size={13} />{label}</div>
      <div className="num font-bold">{toFaDigits(used)} <span className="text-muted font-normal">/ {toFaDigits(total)}</span></div>
      <div style={{ height: 6, borderRadius: 99, background: 'rgb(var(--text-2) / .2)', overflow: 'hidden', marginTop: 4 }}>
        <div style={{ width: `${pct}%`, height: '100%', background: tight ? 'rgb(var(--danger))' : 'rgb(var(--accent))' }} />
      </div>
      {tight && <div className="text-xs mt-1" style={{ color: 'rgb(var(--danger))' }}><T>نزدیک سقف — ارتقا بدهید</T></div>}
    </div>
  );
}

/* شمارندهٔ +/− با ورودی دستی — کاربر هم می‌تواند بکشد هم عدد بزند */
function Stepper({ icon, label, unit, value, onStep, onSet, disabled }: {
  icon: string; label: string; unit: number; value: number; onStep: (d: number) => void; onSet: (v: number) => void; disabled?: boolean;
}) {
  const t = useT();
  return (
    <div className="glass-sm p-2">
      <div className="flex items-center gap-1 mb-2">
        <Icon name={icon} size={15} className="text-accent" />
        <span className="font-semibold text-sm">{label}</span>
        <div className="flex-1" />
        <span className="text-xs text-muted">
          <Money value={toFaDigits(fmtDec(unit, 2))} unitClassName="text-xs" /> / واحد
        </span>
      </div>
      {/* v1.4.1 — خانهٔ عدد در کارت‌های باریک (افزودنی‌های بودجه) تا عرض صفر جمع می‌شد و عدد دیده نمی‌شد:
          حداقل عرض ثابت و قلم درشت؛ دکمه‌های سریع در صورت کمبود جا به سطر بعد می‌روند. */}
      <div className="flex items-center gap-1 flex-wrap">
        <div className="flex items-center gap-1" style={{ flex: '1 1 150px' }}>
          <Button size="sm" variant="soft" onClick={() => onStep(-1)} disabled={disabled || value <= 0} aria-label="کاهش">
            <span style={{ fontSize: 18, lineHeight: 1, fontWeight: 700 }}>−</span>
          </Button>
          <Input inputMode="numeric" className="num text-center stepper-value" value={toFaDigits(value)} disabled={disabled}
            aria-label={`${t('تعداد')} ${t(label)}`}
            style={{ flex: '1 1 72px', minWidth: 72, height: 40, padding: '4px 6px', fontSize: 18, fontWeight: 800, textAlign: 'center' }}
            onChange={(e) => onSet(Math.max(0, Math.floor(Number(toEnDigits(e.target.value).replace(/[^\d]/g, '')) || 0)))} />
          <Button size="sm" variant="soft" onClick={() => onStep(1)} disabled={disabled} aria-label="افزایش"><Icon name="plus" size={13} /></Button>
        </div>
        <div className="flex items-center gap-1">
          <Button size="sm" variant="ghost" onClick={() => onStep(5)} disabled={disabled}><span dir="ltr">+۵</span></Button>
          <Button size="sm" variant="ghost" onClick={() => onStep(10)} disabled={disabled}><span dir="ltr">+۱۰</span></Button>
        </div>
      </div>
      {value > 0 && (
        <div className="text-xs text-muted mt-1">جمع این قلم: <Money value={toFaDigits(fmtDec(value * unit, 2))} unitClassName="text-xs" /></div>
      )}
    </div>
  );
}
