'use client';
/* چرخهٔ خرید لایسنس — یک رابط برای هر دو حالت.

     مدیر سازمان پلن یا بستهٔ ارتقا را «درخواست» می‌کند
       → پرداخت آنلاین (اگر درگاه فعال باشد) یا پرداخت دستی (کارت‌به‌کارت/فاکتور)
       → سوپرادمین تأیید می‌کند → لایسنس با سقف طرح، بودجه، کاربر، زمان و قابلیت‌ها فعال می‌شود.

   حالت api همان مسیرهای سرور است. حالت نمایشی همین چرخه را روی دادهٔ مرورگر
   شبیه‌سازی می‌کند (پیش‌تر «خرید پلن» در دمو فوراً و بی‌تأیید فعال می‌شد).
   ⚠️ تصمیم واقعی همیشه روی سرور است؛ این فایل فقط رابط را یکی می‌کند. */
import { useAppStore } from '@/lib/store/app-store';
import { applyPurchase, DEFAULT_RATES, priceCart, type AddOnRates, type CartSelection } from '@/lib/entitlements';
import { ORG_FEATURES } from '@/lib/generated/features';
import {
  allPurchaseRequests, buyAddons, cancelPurchase, decidePurchase, entitlementIsLive, initiatePayment,
  myPurchaseRequests, requestPlan, serverPlans,
  type AdminPurchaseRow, type PurchaseRequestRow, type ServerPlan,
} from './entitlement-service';
import { latestLicense } from './local-entitlement';

const PAID = ORG_FEATURES.filter((f) => f.grantable).map((f) => f.key);
const st = () => useAppStore.getState();
const today = () => new Date().toISOString().slice(0, 10);

function localPlan(p: any): ServerPlan {
  const features = p.features === undefined ? PAID
    : Array.isArray(p.features) ? p.features : Object.entries(p.features ?? {}).filter(([, v]) => v === true).map(([k]) => k);
  return {
    id: p.id, name: p.name, licenseType: p.licenseType ?? 'org', durationDays: Number(p.durationDays ?? 365),
    priceRial: Number(p.priceRial ?? p.price ?? 0), maxUsers: Number(p.maxUsers ?? 0),
    maxProposals: Number(p.maxProposals ?? 0), freeProposalCount: Number(p.freeProposalCount ?? 0),
    maxBudgets: Number(p.maxBudgets ?? 1), features: [...features].sort(), description: p.description ?? null,
  };
}

export async function listPlans(): Promise<ServerPlan[]> {
  if (entitlementIsLive) return serverPlans();
  return (st().db.licensePlans ?? []).filter((p: any) => p.isActive !== false && p.buyableBy !== 'user').map(localPlan)
    .sort((a: ServerPlan, b: ServerPlan) => a.priceRial - b.priceRial);
}

function sessionOrg(): { orgId: string | null; userId: string } {
  const s = st().session;
  return { orgId: s?.localOrgId ?? s?.orgId ?? null, userId: s?.localUserId ?? s?.userId ?? '' };
}

function pendingFor(orgId: string | null) {
  return (st().db.purchaseRequests ?? []).find((r: any) => r.orgId === orgId && ['awaiting_payment', 'awaiting_approval'].includes(r.status));
}

export async function requestPlanAny(planId: string, renewal: boolean): Promise<void> {
  if (entitlementIsLive) { await requestPlan(planId, renewal); return; }
  const { orgId, userId } = sessionOrg();
  if (!orgId) throw new Error('شما عضو هیچ سازمانی نیستید.');
  if (pendingFor(orgId)) throw new Error('یک درخواست خرید فعال دیگر برای سازمان شما وجود دارد.');
  const plan = (st().db.licensePlans ?? []).find((p: any) => p.id === planId);
  if (!plan) throw new Error('پلن یافت نشد یا غیرفعال است.');
  const price = Number(plan.priceRial ?? plan.price ?? 0);
  st().commit((d) => {
    d.purchaseRequests = [{
      id: `pr${Date.now()}`, orgId, planId, planName: plan.name, requestType: renewal ? 'renewal' : 'new',
      priceRial: price, status: price > 0 ? 'awaiting_payment' : 'awaiting_approval',
      requestedBy: userId, createdAtISO: new Date().toISOString(),
    }, ...(d.purchaseRequests ?? [])];
  });
}

export async function requestAddonsAny(licenseId: string, selection: CartSelection, payload: Record<string, unknown>): Promise<void> {
  if (entitlementIsLive) { await buyAddons(licenseId, payload as any); return; }
  const { orgId, userId } = sessionOrg();
  if (pendingFor(orgId)) throw new Error('یک درخواست خرید فعال دیگر برای سازمان شما وجود دارد.');
  const rates: AddOnRates = { ...DEFAULT_RATES, ...(st().db.addOnRates ?? {}) };
  const totals = priceCart(selection, rates);
  if (!totals.hasAnything && !selection.features.length) throw new Error('سبد خالی است.');
  st().commit((d) => {
    d.purchaseRequests = [{
      id: `pr${Date.now()}`, orgId, licenseId, planName: 'بستهٔ ارتقا', requestType: 'addon',
      selection, priceRial: Math.round(totals.total * 1_000_000), status: 'awaiting_payment',
      requestedBy: userId, createdAtISO: new Date().toISOString(),
    }, ...(d.purchaseRequests ?? [])];
  });
}

const toRow = (r: any): PurchaseRequestRow => ({
  id: r.id, status: r.status, requestType: r.requestType, planName: r.planName ?? null,
  priceRial: r.priceRial ?? null, createdAtISO: r.createdAtISO ?? '',
});

export async function myRequestsAny(): Promise<PurchaseRequestRow[]> {
  if (entitlementIsLive) return myPurchaseRequests();
  const { orgId } = sessionOrg();
  return (st().db.purchaseRequests ?? []).filter((r: any) => r.orgId === orgId).map(toRow);
}

/** پرداخت آنلاین. حالت api به درگاه می‌رود؛ اگر درگاهی فعال نباشد خطای روشن می‌دهد. */
export async function payAny(id: string): Promise<void> {
  if (entitlementIsLive) {
    const { redirectUrl } = await initiatePayment(id);
    if (redirectUrl) window.location.assign(redirectUrl);
    return;
  }
  st().commit((d) => {
    const r = (d.purchaseRequests ?? []).find((x: any) => x.id === id);
    if (!r || r.status !== 'awaiting_payment') return;
    r.status = 'awaiting_approval';
    d.billingTransactions = [{
      id: `tx${Date.now()}`, orgId: r.orgId, planId: r.planId ?? null, kind: r.requestType === 'addon' ? 'addon' : 'plan',
      amount: (r.priceRial ?? 0) / 1_000_000, status: 'موفق', createdAtISO: new Date().toISOString(), gateway: 'درگاه آزمایشی',
    }, ...(d.billingTransactions ?? [])];
  });
}

export async function cancelAny(id: string): Promise<void> {
  if (entitlementIsLive) { await cancelPurchase(id); return; }
  st().commit((d) => {
    const r = (d.purchaseRequests ?? []).find((x: any) => x.id === id);
    if (r && ['awaiting_payment', 'awaiting_approval'].includes(r.status)) r.status = 'cancelled';
  });
}

/* ── سوپرادمین ── */
export async function adminRequestsAny(status?: string): Promise<AdminPurchaseRow[]> {
  if (entitlementIsLive) return allPurchaseRequests(status);
  const orgs = st().db.orgs ?? [];
  return (st().db.purchaseRequests ?? []).filter((r: any) => !status || r.status === status).map((r: any) => ({
    ...toRow(r), orgId: r.orgId, orgName: orgs.find((o: any) => o.id === r.orgId)?.name ?? '—',
    cart: r.selection ? { selection: r.selection, units: {}, total: (r.priceRial ?? 0) / 1_000_000 } : null,
  }));
}

/** تأیید یا رد. `manual` = تأیید پرداختِ خارج از درگاه برای درخواستِ «در انتظار پرداخت» (یادداشت رسید لازم). */
export async function decideAny(id: string, approve: boolean, note?: string, manual = false): Promise<void> {
  if (entitlementIsLive) { await decidePurchase(id, approve, note, manual); return; }
  const r = (st().db.purchaseRequests ?? []).find((x: any) => x.id === id);
  if (!r) throw new Error('درخواست یافت نشد.');
  if (!approve) {
    if (!['awaiting_approval', 'awaiting_payment'].includes(r.status)) throw new Error('این درخواست قابل رد نیست.');
    if (!note?.trim()) throw new Error('دلیل رد الزامی است.');
    st().commit((d) => { const x = d.purchaseRequests.find((y: any) => y.id === id); x.status = 'rejected'; x.decisionNote = note; });
    return;
  }
  if (r.status === 'awaiting_payment') {
    if (!manual) throw new Error('این درخواست هنوز پرداخت نشده است.');
    if (!note?.trim()) throw new Error('برای تأیید پرداخت دستی، شمارهٔ رسید یا توضیح پرداخت را بنویسید.');
  } else if (r.status !== 'awaiting_approval') {
    throw new Error('این درخواست در انتظار تأیید نیست.');
  }
  const decidedBy = sessionOrg().userId;
  st().commit((d) => {
    const x = d.purchaseRequests.find((y: any) => y.id === id);
    x.status = 'approved'; x.decidedBy = decidedBy; x.decidedAtISO = new Date().toISOString();
    x.decisionNote = note ?? null; x.manualPayment = manual;
    const rates: AddOnRates = { ...DEFAULT_RATES, ...(d.addOnRates ?? {}) };
    if (x.requestType === 'addon') {
      const idx = (d.licenses ?? []).findIndex((l: any) => l.id === x.licenseId);
      if (idx >= 0) d.licenses[idx] = applyPurchase(d.licenses[idx], x.selection, rates);
      return;
    }
    const plan = (d.licensePlans ?? []).find((p: any) => p.id === x.planId);
    const org = (d.orgs ?? []).find((o: any) => o.id === x.orgId);
    const prev = latestLicense(d.licenses, x.orgId);
    const base = prev?.expiresAtISO && prev.expiresAtISO > today() ? new Date(prev.expiresAtISO) : new Date();
    base.setDate(base.getDate() + Number(plan?.durationDays ?? 365));
    const n = (d.licenseCounter ?? 1000) + 1;
    d.licenseCounter = n;
    const price = Number(plan?.priceRial ?? plan?.price ?? 0);
    d.licenses = [...(d.licenses ?? []), {
      id: `l${Date.now()}`, licenseNumber: `QTX-${new Date().getFullYear() - 621}-${String(n).padStart(6, '0')}`,
      subjectType: 'organization', subjectId: x.orgId, subjectName: org?.name ?? '', planId: x.planId,
      status: 'فعال', isFree: price <= 0, pricePaidRial: price, startsAtISO: today(), expiresAtISO: base.toISOString().slice(0, 10),
      maxProposals: Number(plan?.maxProposals ?? 0), freeProposalBonus: Number(plan?.freeProposalCount ?? 0), proposalsUsed: 0,
      maxUsers: Number(plan?.maxUsers ?? 1), maxBudgets: Number(plan?.maxBudgets ?? 1), extraFeatures: [],
    }];
    d.notifications = [{
      id: `n${Date.now()}`, type: 'license_activated', title: 'لایسنس فعال شد',
      message: `پلن «${plan?.name ?? ''}» برای سازمان شما فعال شد.`, isRead: false, read: false,
      createdAtISO: new Date().toISOString(), userId: x.requestedBy,
    }, ...(d.notifications ?? [])];
  });
}

export const REQ_STATUS_FA: Record<string, string> = {
  awaiting_payment: 'در انتظار پرداخت',
  awaiting_approval: 'در انتظار تأیید پشتیبانی',
  approved: 'تأیید و فعال شد',
  rejected: 'رد شد',
  cancelled: 'لغو شد',
};
