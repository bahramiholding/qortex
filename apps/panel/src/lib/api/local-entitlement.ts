'use client';
/* حق‌استفاده در حالت نمایشی (mock) — همان شکل پاسخ `/entitlements/me` سرور.

   ══ چرا لازم شد ══
   پیش از این، حالت نمایشی همه‌چیز را باز می‌گرفت (OPEN_ENTITLEMENT). پس مسیر
   «ثبت‌نام → ساخت سازمان → درخواست لایسنس → تأیید سوپرادمین → طرح/بودجه/دعوت»
   در دمو اصلاً دیده نمی‌شد و کاربرِ بی‌لایسنس هم طرح ثبت می‌کرد. حالا همان
   قواعد `entitlement_guard.py` اینجا هم اجرا می‌شود:
     • بدون لایسنس فعال: فقط بخش‌های پایه، بدون ثبت طرح/بودجه/دعوت
     • سقف طرح، کاربر، تعداد بودجه و تاریخ انقضا از خودِ لایسنس
     • قابلیت‌ها = قابلیت‌های پلن + افزودنی‌های خریداری‌شده

   پلن‌های قدیمیِ دادهٔ نمونه فیلد `features` ندارند؛ آن‌ها مثل قبل همهٔ قابلیت‌ها
   را باز نگه می‌دارند تا دمو نشکند. هر پلنی که سوپرادمین بسازد یا ویرایش کند
   `features` دارد و سخت‌گیرانه سنجیده می‌شود. */
import { useMemo } from 'react';
import { ORG_FEATURES } from '@/lib/generated/features';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { budgetRates, DEFAULT_RATES, type AddOnRates } from '@/lib/entitlements';
import { licenseOrgId, type License } from '@/lib/selectors';
import type { Entitlement } from './entitlement-service';

const BASE_KEYS = new Set(['dashboard', 'proposals', 'compare', 'tickets', 'profile', 'notifications', 'currency', 'settings', 'validation']);
const PAID_KEYS = ORG_FEATURES.filter((f) => f.grantable).map((f) => f.key);

const UNLIMITED: Entitlement = {
  hasLicense: true, licenseId: null, status: 'active', active: true, unlimited: true,
  planName: 'مدیر پلتفرم', maxProposals: 0, proposalsUsed: 0, proposalsLeft: null,
  maxUsers: 0, usersCount: 0, seatsLeft: null, maxBudgets: null,
  expiresAtISO: null, daysLeft: null, isFree: false,
  features: ORG_FEATURES.map((f) => f.key), lockedFeatures: [], planFeatures: [], extraFeatures: [], budget: null,
};

/** آخرین لایسنسِ سازمان (مثل `load_entitlement`: مرتب بر انقضا) */
export function latestLicense(licenses: License[] | undefined, orgId: string | null): License | undefined {
  return (licenses ?? []).filter((l) => licenseOrgId(l) === orgId)
    .sort((a, b) => String(b.expiresAtISO ?? '').localeCompare(String(a.expiresAtISO ?? '')))[0];
}

export function localEntitlement(db: Record<string, any>, orgId: string | null, role: string, now = new Date()): Entitlement {
  if (role === 'super_admin') return UNLIMITED;
  const usersCount = orgId ? (db.users ?? []).filter((u: any) => u.orgId === orgId && u.active !== false).length : 0;
  const none: Entitlement = {
    ...UNLIMITED, unlimited: false, hasLicense: false, status: 'none', active: false, planName: '',
    usersCount, seatsLeft: 0, proposalsLeft: 0, maxBudgets: 0,
    features: [...BASE_KEYS], lockedFeatures: PAID_KEYS, budget: null,
  };
  if (!orgId) return none;
  const lic = latestLicense(db.licenses, orgId);
  if (!lic) return none;

  const plan = (db.licensePlans ?? []).find((p: any) => p.id === lic.planId);
  const today = now.toISOString().slice(0, 10);
  const status: Entitlement['status'] = !['فعال', 'active', undefined].includes(lic.status as any)
    ? 'inactive' : (lic.expiresAtISO && lic.expiresAtISO < today ? 'expired' : 'active');
  const active = status === 'active';

  const legacyPlan = !plan || plan.features === undefined;
  const planFeatures: string[] = legacyPlan ? PAID_KEYS
    : Array.isArray(plan.features) ? plan.features : Object.entries(plan.features ?? {}).filter(([, v]) => v === true).map(([k]) => k);
  const extra = (lic as any).extraFeatures ?? [];
  const allows = (k: string) => BASE_KEYS.has(k) || !PAID_KEYS.includes(k) || (active && (planFeatures.includes(k) || extra.includes(k)));

  const maxProposals = (lic.maxProposals ?? 0) + (lic.freeProposalBonus ?? 0);
  const proposalsUsed = lic.proposalsUsed ?? 0;
  const maxUsers = lic.maxUsers ?? 0;
  const maxBudgets = Number((lic as any).maxBudgets ?? plan?.maxBudgets ?? 1);
  const rates: AddOnRates = { ...DEFAULT_RATES, ...(db.addOnRates ?? {}) };
  const inc = budgetRates(rates).included;
  const budgetOn = allows('budget');
  const days = lic.expiresAtISO ? Math.floor((Date.parse(lic.expiresAtISO) - now.getTime()) / 86_400_000) : null;

  return {
    hasLicense: true, licenseId: lic.id, status, active, unlimited: false,
    planName: plan?.name ?? '', maxProposals, proposalsUsed, proposalsLeft: Math.max(0, maxProposals - proposalsUsed),
    maxUsers, usersCount, seatsLeft: Math.max(0, maxUsers - usersCount), maxBudgets,
    expiresAtISO: lic.expiresAtISO ?? null, daysLeft: days, isFree: !!lic.isFree,
    features: ORG_FEATURES.map((f) => f.key).filter(allows),
    lockedFeatures: PAID_KEYS.filter((k) => !allows(k)),
    planFeatures, extraFeatures: extra,
    budget: budgetOn ? {
      unlimited: false,
      budgets: { max: maxBudgets },
      users: { max: inc.users + ((lic as any).budgetMaxUsers ?? 0) },
      calcs: { max: inc.calcs + ((lic as any).budgetMaxCalcs ?? 0), used: 0, left: null },
      exports: { max: inc.exports + ((lic as any).budgetMaxExports ?? 0), used: 0, left: null },
    } : null,
  };
}

/** هوک واکنشی حالت نمایشی — با هر تغییر لایسنس/پلن دوباره محاسبه می‌شود. */
export function useLocalEntitlement(): Entitlement {
  const db = useAppStore((s) => s.db);
  const role = useAppStore((s) => s.session?.role ?? 'viewer');
  const scope = useLocalScope();
  return useMemo(() => localEntitlement(db, scope.orgId, role), [db, scope.orgId, role]);
}
