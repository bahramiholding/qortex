'use client';
/* پنل «مدیریت لایسنس‌ها» در حالت api — پل بین صفحه و سرور.

   ══ باگی که این فایل می‌بندد ══
   پلن‌ها، لایسنس‌ها، دسته‌ها و کدهای تخفیفِ این صفحه فقط در حافظهٔ مرورگرِ سوپرادمین
   ساخته می‌شدند. سرور از پلنِ تازه خبر نداشت، پس صفحهٔ خرید مدیر سازمان «پلنی تعریف
   نشده» می‌دید و هیچ سازمانی نمی‌توانست لایسنس بگیرد. حالا در حالت api:
     • با بازشدن صفحه، دادهٔ سرور جای دادهٔ محلی را می‌گیرد (pullLicensingAdmin)
     • ذخیرهٔ پلن، اعطا، فعال/غیرفعال و تعدیل لایسنس اول روی سرور انجام و بعد دوباره خوانده می‌شود
   در حالت نمایشی هیچ‌کدام از این توابع صدا زده نمی‌شود. */
import { api } from './client';
import { useAppStore } from '@/lib/store/app-store';

const STATUS_FA: Record<string, string> = { active: 'فعال', inactive: 'غیرفعال', expired: 'فعال' };
const arr = (x: unknown): Record<string, any>[] => (Array.isArray(x) ? x : Array.isArray((x as any)?.items) ? (x as any).items : []);

export async function pullLicensingAdmin(): Promise<void> {
  const [plans, lics, cats, codes] = await Promise.all([
    api.get('/licensing/plans/all'),
    api.get('/licensing/admin/licenses?page_size=200'),
    api.get('/licensing/admin/plan-categories').catch(() => []),
    api.get('/licensing/admin/discount-codes').catch(() => []),
  ]);
  useAppStore.getState().commit((d) => {
    d.licensePlans = arr(plans).map((p) => ({
      id: String(p.id), name: p.name, licenseType: p.license_type ?? 'org', categoryId: p.category_id ?? '',
      durationDays: Number(p.duration_days ?? 365), priceRial: Number(p.price_rial ?? 0),
      maxUsers: Number(p.max_users ?? 0), maxProposals: Number(p.max_proposals ?? 0),
      freeProposalCount: Number(p.free_proposal_count ?? 0), maxBudgets: Number(p.max_budgets ?? 1),
      subjectType: p.subject_type ?? 'both', workflowEnabled: p.workflow_enabled !== false,
      features: (p.features && typeof p.features === 'object' && !Array.isArray(p.features)) ? p.features
        : Object.fromEntries((Array.isArray(p.features) ? p.features : []).map((k: string) => [k, true])),
      description: p.description ?? '', isActive: p.is_active !== false,
    }));
    d.licenses = arr(lics).map((l) => ({
      id: String(l.id), licenseNumber: l.license_number, subjectType: l.subject_type, subjectId: l.subject_id,
      subjectName: l.subject_name ?? '', planId: l.plan_id ?? '', planName: l.plan_name ?? '',
      status: STATUS_FA[l.status] ?? l.status, serverStatus: l.status, isFree: !!l.is_free,
      pricePaidRial: Number(l.price_paid_rial ?? 0),
      startsAtISO: String(l.starts_at ?? '').slice(0, 10), expiresAtISO: String(l.expires_at ?? '').slice(0, 10),
      maxProposals: Number(l.max_proposals ?? l.total_proposals ?? 0), freeProposalBonus: Number(l.free_proposal_bonus ?? 0),
      proposalsUsed: Number(l.proposals_used ?? 0), maxUsers: Number(l.max_users ?? 0),
      maxBudgets: Number(l.max_budgets ?? 1), extraFeatures: l.extra_features ?? [], fromServer: true,
    }));
    d.planCategories = arr(cats).map((c) => ({ id: String(c.id), name: c.name, description: c.description ?? '', isActive: c.is_active !== false }));
    d.discountCodes = arr(codes).map((c) => ({
      id: String(c.id), code: c.code, discountType: c.discount_type, value: Number(c.value ?? 0),
      maxUses: c.max_uses ?? null, usedCount: Number(c.used_count ?? 0),
      validUntilISO: c.valid_until ? String(c.valid_until).slice(0, 10) : '', isActive: c.is_active !== false,
    }));
  });
}

export async function savePlanServer(p: Record<string, any>): Promise<void> {
  const body = {
    name: p.name, license_type: p.licenseType && String(p.licenseType).length >= 2 ? p.licenseType : 'organization',
    category_id: p.categoryId || null, duration_days: Math.max(1, Number(p.durationDays) || 365),
    price_rial: Math.max(0, Number(p.priceRial) || 0), max_users: Math.max(1, Number(p.maxUsers) || 1),
    max_proposals: Math.max(0, Number(p.maxProposals) || 0), max_budgets: Math.max(0, Number(p.maxBudgets ?? 1) || 0),
    free_proposal_count: Math.max(0, Number(p.freeProposalCount) || 0), subject_type: p.subjectType ?? 'both',
    workflow_enabled: p.workflowEnabled !== false, features: p.features ?? {}, description: p.description || null,
    is_active: p.isActive !== false,
  };
  if (p.id) await api.put(`/licensing/plans/${encodeURIComponent(p.id)}`, body);
  else await api.post('/licensing/plans', body);
  await pullLicensingAdmin();
}

export async function grantServer(g: { subjectType: string; subjectId: string; planId: string; free: boolean; discountCode?: string }): Promise<void> {
  await api.post('/licensing/admin/licenses/grant', {
    subject_type: g.subjectType, subject_id: g.subjectId, plan_id: g.planId, is_free: !!g.free,
    discount_code: g.discountCode?.trim() || null,
  });
  await pullLicensingAdmin();
}

export async function setLicenseActiveServer(id: string, active: boolean): Promise<void> {
  await api.patch(`/licensing/admin/licenses/${encodeURIComponent(id)}/status`, { active });
  await pullLicensingAdmin();
}

export async function adjustLicenseServer(id: string, a: { deltaFree?: number; maxUsers?: number; maxProposals?: number; maxBudgets?: number }): Promise<void> {
  await api.patch(`/licensing/admin/licenses/${encodeURIComponent(id)}/adjust`, {
    delta_free_proposals: a.deltaFree ?? 0,
    new_max_users: a.maxUsers ?? null, new_max_proposals: a.maxProposals ?? null, new_max_budgets: a.maxBudgets ?? null,
  });
  await pullLicensingAdmin();
}

export async function addCategoryServer(name: string, description?: string): Promise<void> {
  await api.post('/licensing/admin/plan-categories', { name, description: description || null, is_active: true });
  await pullLicensingAdmin();
}

export async function addDiscountServer(c: Record<string, any>): Promise<void> {
  await api.post('/licensing/admin/discount-codes', {
    code: String(c.code ?? '').trim().toUpperCase(), discount_type: c.discountType ?? 'percent', value: Number(c.value) || 0,
    max_uses: c.maxUses === '' || c.maxUses == null ? null : Number(c.maxUses),
    valid_until: c.validUntilISO ? `${c.validUntilISO}T23:59:59Z` : null, is_active: c.isActive !== false,
  });
  await pullLicensingAdmin();
}
