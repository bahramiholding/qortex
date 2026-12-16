/* بسته‌های ارتقا و نرخ‌گذاری افزودنی‌ها.
   مدل ذهنی: لایسنس یک «سبد سهمیه» است — طرح، کاربر و ویژگی. سوپرادمین
   نرخ هر واحدِ اضافه را تعیین می‌کند؛ مشتری هر ترکیبی می‌خرد و قیمت
   همان لحظه محاسبه می‌شود.

   چرا محاسبه اینجاست و نه در کامپوننت: همین تابع باید در سرور هم اجرا
   شود (هیچ‌وقت به قیمتی که مرورگر فرستاده اعتماد نکن). */
import { ORG_FEATURES, type Feature } from '@/lib/generated/features';

export type AddOnKind = 'proposal' | 'user' | 'feature' | 'budget_user' | 'budget_calc' | 'budget_export' | 'budget_count';

export interface AddOnRates {
  /** نرخ هر طرح اضافه (میلیون ریال) */
  proposal: number;
  /** نرخ هر کاربر اضافه (میلیون ریال) */
  user: number;
  /** نرخ هر ویژگی، به تفکیک کلید قابلیت (میلیون ریال، دورهٔ لایسنس) */
  features: Record<string, number>;
  /** تخفیف پلکانی: از این تعداد به بالا، این درصد تخفیف روی همان قلم */
  volumeTiers?: { minQty: number; discountPct: number }[];
  /** مالیات بر ارزش افزوده به درصد */
  vatPct?: number;
  /** کورتکس پلاس — نرخ ماژول بودجه (میلیون ریال). فعال‌سازی ماژول = features.budget */
  budget?: BudgetRates;
}
export interface BudgetRates {
  /** هر کاربرِ بودجهٔ اضافه */
  user: number;
  /** هر بودجهٔ سالانهٔ اضافه (یک سال مالی) */
  budget: number;
  /** هر بستهٔ محاسبه / اندازهٔ بسته */
  calcPack: number; calcPackSize: number;
  /** هر بستهٔ خروجی (PDF/اکسل) / اندازهٔ بسته */
  exportPack: number; exportPackSize: number;
  /** سهمیهٔ همراهِ فعال‌سازی ماژول */
  included: { users: number; calcs: number; exports: number };
}
export const DEFAULT_BUDGET_RATES: BudgetRates = {
  user: 3, budget: 8, calcPack: 1.5, calcPackSize: 100, exportPack: 1, exportPackSize: 20,
  included: { users: 5, calcs: 500, exports: 50 },
};
/** نرخ‌نامهٔ بودجه با پیش‌فرض برای کلیدهای جاافتاده — همتای entitlements.budget_rates در پایتون */
export function budgetRates(rates: AddOnRates): BudgetRates {
  const got = rates.budget ?? ({} as Partial<BudgetRates>);
  const out = { ...DEFAULT_BUDGET_RATES, ...got, included: { ...DEFAULT_BUDGET_RATES.included, ...(got.included ?? {}) } };
  out.calcPackSize = Math.max(1, Math.floor(out.calcPackSize || 1));
  out.exportPackSize = Math.max(1, Math.floor(out.exportPackSize || 1));
  return out;
}

export const DEFAULT_RATES: AddOnRates = {
  proposal: 2.5,
  user: 4,
  features: {},
  volumeTiers: [{ minQty: 10, discountPct: 5 }, { minQty: 25, discountPct: 10 }, { minQty: 50, discountPct: 15 }],
  vatPct: 10,
};

export interface CartSelection {
  proposals: number;
  users: number;
  /** کلید قابلیت‌هایی که تیک خورده‌اند */
  features: string[];
  /** کورتکس پلاس — ماژول بودجه: کاربر، بستهٔ محاسبه، بستهٔ خروجی */
  budgetUsers?: number;
  budgetCalcPacks?: number;
  budgetExportPacks?: number;
  /** تعداد بودجهٔ سالانهٔ اضافه (هر بودجه = یک سال مالی) */
  budgetBudgets?: number;
}

export interface CartLine {
  kind: AddOnKind; key: string; label: string;
  qty: number; unitPrice: number; gross: number;
  discountPct: number; discount: number; net: number;
}

export interface CartTotals {
  lines: CartLine[];
  subtotal: number; discount: number; taxable: number;
  vatPct: number; vat: number; total: number;
  hasAnything: boolean;
}

/** قابلیت‌هایی که می‌شود جداگانه فروخت — پایه‌ها فروشی نیستند */
export function sellableFeatures(): Feature[] {
  return ORG_FEATURES.filter((f) => f.grantable);
}

function tierDiscount(rates: AddOnRates, qty: number): number {
  const tiers = [...(rates.volumeTiers ?? [])].sort((a, b) => b.minQty - a.minQty);
  return tiers.find((t) => qty >= t.minQty)?.discountPct ?? 0;
}

const round2 = (n: number) => Math.round(n * 100) / 100;

export function priceCart(selection: CartSelection, rates: AddOnRates): CartTotals {
  const lines: CartLine[] = [];

  const push = (kind: AddOnKind, key: string, label: string, qty: number, unitPrice: number, discountPct: number) => {
    if (qty <= 0 || unitPrice <= 0) return;
    const gross = round2(qty * unitPrice);
    const discount = round2((gross * discountPct) / 100);
    lines.push({ kind, key, label, qty, unitPrice, gross, discountPct, discount, net: round2(gross - discount) });
  };

  push('proposal', 'proposal', 'طرح اضافه', Math.max(0, Math.floor(selection.proposals)), rates.proposal, tierDiscount(rates, selection.proposals));
  push('user', 'user', 'کاربر اضافه', Math.max(0, Math.floor(selection.users)), rates.user, tierDiscount(rates, selection.users));
  const br = budgetRates(rates);
  const bb = Math.max(0, Math.floor(selection.budgetBudgets ?? 0));
  push('budget_count', 'budget_count', 'بودجهٔ سالانهٔ اضافه (یک سال مالی)', bb, br.budget, tierDiscount(rates, bb));
  const bu = Math.max(0, Math.floor(selection.budgetUsers ?? 0));
  const bc = Math.max(0, Math.floor(selection.budgetCalcPacks ?? 0));
  const be = Math.max(0, Math.floor(selection.budgetExportPacks ?? 0));
  push('budget_user', 'budget_user', 'کاربر ماژول بودجه', bu, br.user, tierDiscount(rates, bu));
  push('budget_calc', 'budget_calc', `بستهٔ ${br.calcPackSize} محاسبهٔ بودجه`, bc, br.calcPack, tierDiscount(rates, bc));
  push('budget_export', 'budget_export', `بستهٔ ${br.exportPackSize} خروجی بودجه`, be, br.exportPack, tierDiscount(rates, be));

  const byKey = Object.fromEntries(sellableFeatures().map((f) => [f.key, f]));
  for (const key of selection.features) {
    const f = byKey[key];
    if (!f) continue;                       // ویژگی ناشناخته = صفر، نه خطا
    push('feature', key, f.label, 1, rates.features[key] ?? 0, 0);
  }

  const subtotal = round2(lines.reduce((a, l) => a + l.gross, 0));
  const discount = round2(lines.reduce((a, l) => a + l.discount, 0));
  const taxable = round2(subtotal - discount);
  const vatPct = rates.vatPct ?? 0;
  const vat = round2((taxable * vatPct) / 100);

  return { lines, subtotal, discount, taxable, vatPct, vat, total: round2(taxable + vat), hasAnything: lines.length > 0 };
}

/** اعمال خرید روی لایسنس — همان تابعی که سرور هم باید اجرا کند */
export function applyPurchase<T extends Record<string, any>>(license: T, selection: CartSelection, rates?: AddOnRates): T {
  const next: any = { ...license };
  next.maxProposals = (next.maxProposals ?? 0) + Math.max(0, Math.floor(selection.proposals));
  next.maxUsers = (next.maxUsers ?? 0) + Math.max(0, Math.floor(selection.users));
  next.extraFeatures = [...new Set([...(next.extraFeatures ?? []), ...selection.features])];
  const br = budgetRates(rates ?? { proposal: 0, user: 0, features: {} });
  next.maxBudgets = (next.maxBudgets ?? 1) + Math.max(0, Math.floor(selection.budgetBudgets ?? 0));
  next.budgetMaxUsers = (next.budgetMaxUsers ?? 0) + Math.max(0, Math.floor(selection.budgetUsers ?? 0));
  next.budgetMaxCalcs = (next.budgetMaxCalcs ?? 0) + Math.max(0, Math.floor(selection.budgetCalcPacks ?? 0)) * br.calcPackSize;
  next.budgetMaxExports = (next.budgetMaxExports ?? 0) + Math.max(0, Math.floor(selection.budgetExportPacks ?? 0)) * br.exportPackSize;
  return next;
}

/** قابلیت‌هایی که خودِ پلن همراه دارد — معادل `LicensePlan.features`
    (JSONB) در `apps/api/app/models/licensing.py`.

    پیش‌فرض عمداً *بسته* است: قابلیت قابل‌اعطا فقط اگر سوپرادمین در
    ویرایشگر پلن روشنش کند با پلن می‌آید. اگر پیش‌فرض را باز می‌گرفتیم،
    هر پلنِ موجود (که `features` خالی دارد) یک‌شبه همهٔ قابلیت‌های
    فروشی را رایگان می‌کرد — یعنی بی‌صدا دسترسی را گشاد می‌کرد. */
export function planFeatureOn(plan: { features?: Record<string, boolean> } | undefined, featureKey: string): boolean {
  const f = ORG_FEATURES.find((x) => x.key === featureKey);
  if (!f) return false;
  if (!f.grantable) return true;                    // قابلیت پایه با هر پلنی باز است
  return plan?.features?.[featureKey] === true;
}

/** آیا این قابلیت با لایسنس سازمان باز شده؟ لایهٔ دوم کنار نقش و اعطا.

    `plan` اختیاری است تا فراخوانی‌های دوآرگومانیِ قبلی دقیقاً همان
    رفتار را داشته باشند؛ با پاس‌دادنش، قابلیت‌هایی که *در خودِ پلن*
    روشن‌اند هم باز می‌شوند، نه فقط آنچه جداگانه خریده شده. */
export function licenseAllowsFeature(
  license: { extraFeatures?: string[] } | undefined,
  featureKey: string,
  plan?: { features?: Record<string, boolean> },
): boolean {
  const f = ORG_FEATURES.find((x) => x.key === featureKey);
  if (!f) return false;
  if (!f.grantable) return true;                    // قابلیت پایه، همیشه در دسترس
  if (plan && planFeatureOn(plan, featureKey)) return true;
  return (license?.extraFeatures ?? []).includes(featureKey);
}

export const emptyCart = (): CartSelection => ({ proposals: 0, users: 0, features: [], budgetUsers: 0, budgetCalcPacks: 0, budgetExportPacks: 0, budgetBudgets: 0 });
