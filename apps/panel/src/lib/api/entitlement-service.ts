'use client';
/* حق‌استفاده — «این سازمان چه چیزی خریده؟»

   ══ نقش این فایل ══

   فقط **نمایش**. تصمیم واقعی روی سرور گرفته می‌شود
   (`apps/api/app/services/entitlement_guard.py`) و هر مسیر پولی آنجا
   گارد دارد. اینجا فقط برای این است که کاربر قفل را *ببیند* به‌جای
   اینکه کلیک کند و خطای مبهم بگیرد.

   ⚠️ اگر کسی پاسخ این درخواست را در مرورگر دستکاری کند، فقط منوی خودش
   را باز می‌بیند؛ اولین درخواست واقعی ۴۰۲ می‌گیرد. مخفی‌کردن آیتم منو
   امنیت نیست — همان قاعده‌ای که CLAUDE.md دربارهٔ نقش‌ها می‌گوید،
   اینجا هم برقرار است. */

import { DATA_MODE, api } from './client';

export const entitlementIsLive = DATA_MODE === 'api';

/** دلیل ۴۰۲ — فرانت با این می‌فهمد کاربر را کجا ببرد. */
export type LockReason =
  | 'no_license' | 'expired' | 'inactive'
  | 'feature_not_in_plan' | 'proposal_quota' | 'user_quota'
  | 'budget_calc_quota' | 'budget_export_quota' | 'budget_user_quota' | 'budget_count_quota';

/** کورتکس پلاس — سهمیهٔ مؤثر ماژول بودجه (همراهِ فعال‌سازی + خریداری‌شده). max=null یعنی نامحدود. */
export interface BudgetQuota {
  unlimited: boolean;
  /** تعداد بودجه (هر بودجه = یک سال مالی) — سقف از لایسنس */
  budgets?: { max: number | null };
  users: { max: number | null };
  calcs: { max: number | null; used: number; left: number | null };
  exports: { max: number | null; used: number; left: number | null };
}

export interface Entitlement {
  hasLicense: boolean;
  /** شناسهٔ لایسنس فعال — افزودنی روی همین ثبت می‌شود */
  licenseId: string | null;
  status: 'none' | 'active' | 'expired' | 'inactive';
  active: boolean;
  unlimited: boolean;
  planName: string;
  maxProposals: number;
  proposalsUsed: number;
  proposalsLeft: number | null;
  maxUsers: number;
  usersCount: number;
  seatsLeft: number | null;
  /** سقف تعداد بودجه (سال مالی)؛ null یعنی نامحدود */
  maxBudgets: number | null;
  expiresAtISO: string | null;
  daysLeft: number | null;
  isFree: boolean;
  features: string[];
  lockedFeatures: string[];
  /** آنچه *در پلن* هست — با آنچه جداگانه خریده شده فرق دارد */
  planFeatures: string[];
  /** افزودنی‌هایی که جدا خریداری و تأیید شده‌اند */
  extraFeatures: string[];
  budget: BudgetQuota | null;
}

/** وقتی سرور نیست — همه‌چیز باز، چون دادهٔ محلی مدل فروش ندارد. */
export const OPEN_ENTITLEMENT: Entitlement = {
  hasLicense: true, licenseId: null, status: 'active', active: true, unlimited: true,
  planName: '', maxProposals: 0, proposalsUsed: 0, proposalsLeft: null,
  maxUsers: 0, usersCount: 0, seatsLeft: null, maxBudgets: null,
  expiresAtISO: null, daysLeft: null, isFree: false,
  features: [], lockedFeatures: [], planFeatures: [], extraFeatures: [], budget: null,
};

export async function getEntitlement(): Promise<Entitlement> {
  if (!entitlementIsLive) return OPEN_ENTITLEMENT;
  const d = (await api.get('/entitlements/me')) as Record<string, unknown>;
  return {
    hasLicense: d.hasLicense === true,
    licenseId: d.licenseId ? String(d.licenseId) : null,
    status: (d.status as Entitlement['status']) ?? 'none',
    active: d.active === true,
    unlimited: d.unlimited === true,
    planName: String(d.planName ?? ''),
    maxProposals: Number(d.maxProposals ?? 0),
    proposalsUsed: Number(d.proposalsUsed ?? 0),
    proposalsLeft: d.proposalsLeft === null || d.proposalsLeft === undefined
      ? null : Number(d.proposalsLeft),
    maxUsers: Number(d.maxUsers ?? 0),
    usersCount: Number(d.usersCount ?? 0),
    seatsLeft: d.seatsLeft === null || d.seatsLeft === undefined ? null : Number(d.seatsLeft),
    maxBudgets: d.maxBudgets === null || d.maxBudgets === undefined ? null : Number(d.maxBudgets),
    expiresAtISO: d.expiresAt ? String(d.expiresAt) : null,
    daysLeft: d.daysLeft === null || d.daysLeft === undefined ? null : Number(d.daysLeft),
    isFree: d.isFree === true,
    features: Array.isArray(d.features) ? (d.features as string[]) : [],
    lockedFeatures: Array.isArray(d.lockedFeatures) ? (d.lockedFeatures as string[]) : [],
    planFeatures: Array.isArray(d.planFeatures) ? (d.planFeatures as string[]) : [],
    extraFeatures: Array.isArray(d.extraFeatures) ? (d.extraFeatures as string[]) : [],
    budget: d.budget && typeof d.budget === 'object' ? (d.budget as BudgetQuota) : null,
  };
}

/* ── خرید: نرخ، پیش‌فاکتور، افزودنی، پلن ──────────────
   ══ چرا این بخش اضافه شد ══

   صفحهٔ «خرید و ارتقا» تا امروز کاملاً محلی بود: پلن‌ها از دادهٔ
   نمونه می‌آمدند، قیمت در مرورگر حساب می‌شد، و «پرداخت و اعمال فوری»
   فقط استور مرورگر را عوض می‌کرد. نتیجه‌اش دقیقاً همان چیزی بود که
   مالک گزارش داد: قابلیتی در صفحهٔ خرید «فعال» نشان داده می‌شد و در
   منو قفل بود — چون منو از سرور می‌خواند و خرید از حافظهٔ مرورگر.

   ⚠️ قیمت را **سرور** حساب می‌کند (`POST /entitlements/quote`)؛
   محاسبهٔ مرورگر فقط برای حالت دادهٔ محلی است. اعتماد به مبلغِ کلاینت
   همان الگویی است که CLAUDE.md صریحاً ممنوع کرده. */

export interface ServerPlan {
  id: string;
  name: string;
  licenseType: string;
  durationDays: number;
  priceRial: number;
  maxUsers: number;
  maxProposals: number;
  freeProposalCount: number;
  maxBudgets: number;
  /** کلیدهای قابلیت‌هایی که این پلن باز می‌کند — از خودِ سرور */
  features: string[];
  description: string | null;
}

export interface PurchaseRequestRow {
  id: string;
  status: string;
  requestType: string;
  planName: string | null;
  priceRial: number | null;
  createdAtISO: string;
}

/** صف تأیید سوپرادمین — سبد «بستهٔ ارتقا» همراه درخواست است تا پیش از تأیید دیده شود. */
export interface AdminPurchaseRow extends PurchaseRequestRow {
  orgName: string;
  orgId: string;
  cart: { selection: Record<string, unknown>; units: Record<string, number>; total: number | null } | null;
}

export async function allPurchaseRequests(status?: string): Promise<AdminPurchaseRow[]> {
  if (!entitlementIsLive) return [];
  const rows = (await api.get(`/licensing/purchase-requests${status ? `?status=${encodeURIComponent(status)}` : ''}`)) as Record<string, unknown>[];
  return (Array.isArray(rows) ? rows : []).map((r) => ({
    id: String(r.id ?? ''),
    status: String(r.status ?? ''),
    requestType: String(r.request_type ?? ''),
    planName: r.plan_name ? String(r.plan_name) : null,
    priceRial: r.price_rial === null || r.price_rial === undefined ? null : Number(r.price_rial),
    createdAtISO: String(r.created_at ?? ''),
    orgName: String(r.org_name ?? ''),
    orgId: String(r.org_id ?? ''),
    cart: (r.cart as AdminPurchaseRow['cart']) ?? null,
  }));
}

export async function decidePurchase(id: string, approve: boolean, note?: string, manualPayment = false): Promise<void> {
  await api.post(`/licensing/purchase-requests/${encodeURIComponent(id)}/${approve ? 'approve' : 'reject'}`,
    { note: note ?? null, ...(approve && manualPayment ? { manual_payment: true } : {}) });
}

/** پرداخت آنلاین یک درخواست «در انتظار پرداخت» — نشانی درگاه را برمی‌گرداند. */
export async function initiatePayment(id: string): Promise<{ redirectUrl: string }> {
  const r = (await api.post(`/licensing/payments/${encodeURIComponent(id)}/initiate`, {})) as Record<string, unknown>;
  return { redirectUrl: String(r.redirect_url ?? '') };
}

export async function cancelPurchase(id: string): Promise<void> {
  await api.post(`/licensing/purchase-requests/${encodeURIComponent(id)}/cancel`, {});
}

export interface CartSelectionInput {
  proposals: number;
  users: number;
  features: string[];
  /** کورتکس پلاس — ماژول بودجه */
  budgetUsers?: number;
  budgetCalcPacks?: number;
  budgetExportPacks?: number;
  budgetBudgets?: number;
}

export async function getRates(): Promise<Record<string, unknown> | null> {
  if (!entitlementIsLive) return null;
  return (await api.get('/entitlements/rates')) as Record<string, unknown>;
}

/**
 * ذخیرهٔ نرخ‌ها روی سرور — فقط سوپرادمین.
 *
 * ⚠️ بدون این، پنل «نرخ افزودنی‌ها» فقط حافظهٔ مرورگرِ خودِ سوپرادمین
 * را عوض می‌کرد و مشتری همچنان «نرخ تعریف نشده» می‌دید — یعنی
 * قیمت‌نامه‌ای که هیچ‌کس نمی‌دیدش.
 */
export async function putRates(rates: Record<string, unknown>): Promise<Record<string, unknown>> {
  return (await api.put('/entitlements/rates', rates)) as Record<string, unknown>;
}

/** پیش‌فاکتور از سرور — همان موتوری که هنگام خرید هم اجرا می‌شود. */
export async function quoteCart(selection: CartSelectionInput): Promise<Record<string, unknown> | null> {
  if (!entitlementIsLive) return null;
  return (await api.post('/entitlements/quote', selection)) as Record<string, unknown>;
}

/**
 * ثبت درخواست خرید افزودنی.
 *
 * ⚠️ چیزی **فوراً اعمال نمی‌شود**: سرور یک درخواست `awaiting_payment`
 * می‌سازد که بعد از پرداخت و تأیید سوپرادمین روی لایسنس می‌نشیند.
 * هر رابطی که خلاف این بگوید، دروغ می‌گوید.
 */
export async function buyAddons(
  licenseId: string, selection: CartSelectionInput,
): Promise<Record<string, unknown>> {
  return (await api.post(
    `/entitlements/licenses/${licenseId}/addons`, selection,
  )) as Record<string, unknown>;
}

export async function serverPlans(): Promise<ServerPlan[]> {
  if (!entitlementIsLive) return [];
  const rows = (await api.get('/licensing/plans')) as Record<string, unknown>[];
  return (Array.isArray(rows) ? rows : []).map((p) => {
    const raw = p.features;
    const features = Array.isArray(raw)
      ? (raw as string[])
      : Object.entries((raw ?? {}) as Record<string, unknown>)
        .filter(([, v]) => v === true).map(([k]) => k);
    return {
      id: String(p.id ?? ''),
      name: String(p.name ?? ''),
      licenseType: String(p.license_type ?? ''),
      durationDays: Number(p.duration_days ?? 0),
      priceRial: Number(p.price_rial ?? 0),
      maxUsers: Number(p.max_users ?? 0),
      maxProposals: Number(p.max_proposals ?? 0),
      freeProposalCount: Number(p.free_proposal_count ?? 0),
      maxBudgets: Number(p.max_budgets ?? 1),
      features: features.sort(),
      description: p.description ? String(p.description) : null,
    };
  });
}

export async function requestPlan(planId: string, renewal = false): Promise<Record<string, unknown>> {
  return (await api.post('/licensing/purchase-requests', {
    plan_id: planId, request_type: renewal ? 'renewal' : 'new',
  })) as Record<string, unknown>;
}

export async function myPurchaseRequests(): Promise<PurchaseRequestRow[]> {
  if (!entitlementIsLive) return [];
  const rows = (await api.get('/licensing/purchase-requests/mine')) as Record<string, unknown>[];
  return (Array.isArray(rows) ? rows : []).map((r) => ({
    id: String(r.id ?? ''),
    status: String(r.status ?? ''),
    requestType: String(r.request_type ?? ''),
    planName: r.plan_name ? String(r.plan_name) : null,
    priceRial: r.price_rial === null || r.price_rial === undefined ? null : Number(r.price_rial),
    createdAtISO: String(r.created_at ?? ''),
  }));
}

/** وضعیت یک قابلیت برای *نمایش* — تنها منبعش پاسخ سرور است. */
export type FeatureState = 'in_plan' | 'purchased' | 'locked' | 'base';

export function featureState(ent: Entitlement | null, key: string): FeatureState {
  if (!ent || ent.unlimited) return 'in_plan';
  if (ent.extraFeatures.includes(key)) return 'purchased';
  if (ent.planFeatures.includes(key)) return 'in_plan';
  if (ent.lockedFeatures.includes(key)) return 'locked';
  /* سرورِ قدیمی‌تر `planFeatures` نمی‌فرستد. در آن حالت «باز بودن» را
     از `features` می‌گیریم — که همیشه بوده. بدون این، رابط قابلیتِ
     بازِ سرور را «قفل» نشان می‌داد؛ یعنی همان باگ گزارش‌شده، فقط از
     سمت مقابل. */
  if (ent.features.includes(key)) return 'in_plan';
  return 'base';
}

/** آیا این قابلیت با لایسنس فعلی باز است؟ */
export function featureUnlocked(ent: Entitlement | null, key: string): boolean {
  if (!ent || ent.unlimited) return true;
  return !ent.lockedFeatures.includes(key);
}

/** پیام قفل — چرا بسته است و کاربر باید چه کند. */
export function lockMessage(ent: Entitlement | null, label: string): string {
  if (!ent) return '';
  if (!ent.hasLicense) return `«${label}» بخشی از پلن پولی است. برای بازکردنش یک لایسنس تهیه کنید.`;
  if (ent.status === 'expired') return `لایسنس شما منقضی شده است؛ «${label}» تا تمدید بسته می‌ماند.`;
  if (ent.status === 'inactive') return `لایسنس شما غیرفعال است؛ «${label}» بسته است.`;
  return `«${label}» در پلن فعلی شما نیست. می‌توانید جداگانه به لایسنس اضافه‌اش کنید.`;
}

/** خطای ۴۰۲ سرور — بدنه‌اش `reason` دارد. */
export function paymentReason(err: unknown): LockReason | null {
  const e = err as { status?: number; detail?: unknown };
  if (e?.status !== 402) return null;
  const d = e.detail as { reason?: string } | undefined;
  return (d?.reason as LockReason) ?? 'no_license';
}
