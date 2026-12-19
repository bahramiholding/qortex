'use client';
/* دپارتمان و لینک دعوت — بند ۱۶٫۲ ROADMAP.

   ══ مشکلی که حل می‌کند ══

   لینک دعوت و دپارتمان تا امروز دو کار جدا بودند: مدیر سازمان اول لینک
   می‌ساخت، بعد وقتی عضو جدید می‌آمد دستی دپارتمانش را ست می‌کرد — و
   معمولاً یادش می‌رفت. سرور از همان اول `default_department_id` را روی
   لینک داشت، ولی نه در پاسخ برمی‌گرداندش و نه هیچ رابطی پرش می‌کرد.

   ══ الگو ══

   همان الگوی `ticket-service`: یک امضا، دو حالت. در `mock` هیچ
   درخواستی زده نمی‌شود و صفحه روی دادهٔ محلی می‌ماند؛ در `api` از سرور
   می‌خواند. شکل snake_case سرور همین‌جا به camelCase ترجمه می‌شود. */

import { DATA_MODE } from './client';
import { listOf, userMgmtApi } from './endpoints';

export const teamMode: 'api' | 'mock' = DATA_MODE;
export const teamIsLive = teamMode === 'api';

export interface Department { id: string; orgId: string; parentId: string | null; name: string }

export interface ReferralLink {
  id: string;
  orgId: string;
  code: string;
  label: string | null;
  defaultOrgRole: string;
  defaultDepartmentId: string | null;
  isActive: boolean;
  maxUses: number | null;
  usedCount: number;
  expiresAtISO: string | null;
  createdAtISO: string | null;
}

const str = (v: unknown): string | null => (v == null || v === '' ? null : String(v));

function toDepartment(d: Record<string, unknown>): Department {
  return {
    id: String(d.id ?? ''),
    orgId: String(d.org_id ?? ''),
    parentId: d.parent_id ? String(d.parent_id) : null,
    name: String(d.name ?? '—'),
  };
}

function toLink(l: Record<string, unknown>): ReferralLink {
  return {
    id: String(l.id ?? ''),
    orgId: String(l.org_id ?? ''),
    code: String(l.code ?? ''),
    label: str(l.label),
    defaultOrgRole: String(l.default_org_role ?? 'member'),
    defaultDepartmentId: l.default_department_id ? String(l.default_department_id) : null,
    isActive: l.is_active !== false,
    maxUses: typeof l.max_uses === 'number' ? l.max_uses : null,
    usedCount: Number(l.used_count ?? 0),
    expiresAtISO: str(l.expires_at),
    createdAtISO: str(l.created_at),
  };
}

/* ── دپارتمان ────────────────────────────────────────── */

export async function listDepartments(orgId: string): Promise<Department[]> {
  if (!teamIsLive || !orgId) return [];
  return listOf<Record<string, unknown>>(await userMgmtApi.departments(orgId)).map(toDepartment);
}

export async function createDepartment(orgId: string, name: string): Promise<Department> {
  return toDepartment(await userMgmtApi.createDepartment(orgId, { name, parent_id: null }) as Record<string, unknown>);
}

export async function renameDepartment(orgId: string, id: string, name: string): Promise<Department> {
  return toDepartment(await userMgmtApi.updateDepartment(orgId, id, { name, parent_id: null }) as Record<string, unknown>);
}

export async function deleteDepartment(orgId: string, id: string): Promise<void> {
  await userMgmtApi.removeDepartment(orgId, id);
}

/** دپارتمان یک عضو. `null` یعنی «بدون دپارتمان» — نه «تغییر نده». */
export async function setUserDepartment(
  userId: string, orgId: string, departmentId: string | null,
): Promise<void> {
  await userMgmtApi.setDepartment(userId, {
    org_id: orgId,
    ...(departmentId ? { department_id: departmentId } : {}),
  });
}

/* ── لینک دعوت ───────────────────────────────────────── */

export async function listReferralLinks(orgId: string): Promise<ReferralLink[]> {
  if (!teamIsLive || !orgId) return [];
  return listOf<Record<string, unknown>>(await userMgmtApi.referralLinks(orgId)).map(toLink);
}

export async function createReferralLink(input: {
  orgId: string;
  label?: string;
  defaultOrgRole: string;
  defaultDepartmentId?: string | null;
  maxUses?: number | null;
}): Promise<ReferralLink> {
  return toLink(await userMgmtApi.createReferralLink({
    org_id: input.orgId,
    label: input.label?.trim() || null,
    default_org_role: input.defaultOrgRole,
    default_department_id: input.defaultDepartmentId || null,
    max_uses: input.maxUses ?? null,
  }) as Record<string, unknown>);
}

export async function setReferralLinkActive(id: string, isActive: boolean): Promise<void> {
  await userMgmtApi.toggleReferralLink(id, isActive);
}

export async function deleteReferralLink(id: string): Promise<void> {
  await userMgmtApi.removeReferralLink(id);
}

/* ── v8.4.1: پیوستن با لینک دعوت برای کسی که حساب دارد ─────────────
   پیش‌تر لینک فقط در فرم ثبت‌نام کار می‌کرد؛ کاربرِ از قبل ثبت‌نام‌کرده «این ایمیل قبلاً ثبت شده است»
   می‌گرفت و هیچ راهی برای پیوستن نداشت (مدیر هم نمی‌توانست اضافه‌اش کند). */

/** کد دعوت از خودِ کد یا از نشانیِ کامل لینک (…/register?ref=کد) */
export function inviteCodeFrom(input: string): string {
  const raw = (input ?? '').trim();
  if (!raw) return '';
  const m = raw.match(/[?&]ref=([A-Za-z0-9]+)/);
  const code = m ? m[1] : raw;
  return /^[A-Za-z0-9]{4,64}$/.test(code) ? code : '';
}

export interface JoinResult { orgId: string; orgName: string | null; orgRole: string; becamePrimary: boolean }

export async function joinWithInvite(code: string): Promise<JoinResult> {
  const r = await userMgmtApi.joinWithReferralLink(code) as Record<string, unknown>;
  return {
    orgId: String(r.org_id ?? ''),
    orgName: str(r.org_name),
    orgRole: String(r.org_role ?? 'member'),
    becamePrimary: r.became_primary === true,
  };
}

/** نشانی کاملی که مدیر سازمان کپی می‌کند و می‌فرستد. */
export function inviteUrl(code: string): string {
  const origin = typeof window === 'undefined' ? '' : window.location.origin;
  return `${origin}/register?ref=${code}`;
}
