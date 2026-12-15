'use client';
/* حریم خصوصی و بازبینی دسترسی — SECURITY.md بندهای ۱.۱۳، ۸.۵ و ۸.۶.

   ══ چه چیزی را به رابط می‌آورد ══

   سه حقِ تا امروز فقط-روی-کاغذ:
     • «همهٔ دادهٔ من را بده»            → دانلود یک فایل JSON
     • «حساب من را برای همیشه پاک کن»    → درخواست، تأیید مدیر، اجرا
     • «چه کسی چه دسترسی‌ای دارد؟»       → فهرست + تأیید دوره‌ای

   ══ الگو ══

   همان الگوی `ticket-service` و `team-service`: یک امضا، دو حالت. در
   `mock` هیچ درخواستی زده نمی‌شود و رابط صادقانه می‌گوید این بخش به
   سرور نیاز دارد — به‌جای نشان‌دادن دکمه‌ای که کلیکش قطعاً شکست
   می‌خورد.

   شکل پاسخِ سرور camelCase است (روتر جدید با alias می‌فرستد)، ولی
   ترجمه اینجا هم انجام می‌شود تا اگر روزی نامی عوض شد فقط این فایل
   بشکند، نه صفحه‌ها. */

import { ApiError, DATA_MODE } from './client';
import { accessReviewApi, listOf, privacyApi } from './endpoints';

export const privacyMode: 'api' | 'mock' = DATA_MODE;
export const privacyIsLive = privacyMode === 'api';

/* ── شکل‌های داخلی ──────────────────────────────────── */
export interface AccessReviewMember {
  membershipId: string;
  userId: string;
  email: string;
  fullName: string;
  isActive: boolean;
  platformRole: string;
  orgRole: string;
  status: string;
  roleAssignments: number;
  activeApiKeys: number;
  lastLoginAtISO: string | null;
  lastReviewedAtISO: string | null;
  reviewDue: boolean;
}

export interface AccessReviewReport {
  orgId: string;
  orgName: string | null;
  intervalDays: number;
  totalMembers: number;
  dueMembers: number;
  members: AccessReviewMember[];
}

export type ErasureStatus = 'pending' | 'approved' | 'rejected' | 'cancelled' | 'completed';

export interface ErasureRequest {
  id: string;
  userId: string;
  status: ErasureStatus;
  reason: string | null;
  scheduledForISO: string | null;
  completedAtISO: string | null;
  createdAtISO: string | null;
}

const str = (v: unknown): string | null => (v == null || v === '' ? null : String(v));

/** پاسخ سرور camelCase است؛ snake_case هم پذیرفته می‌شود تا اگر روزی
    روتر بدون alias پاسخ داد، رابط بی‌صدا خالی نشود. */
const pick = (o: Record<string, unknown>, camel: string, snake: string): unknown =>
  o[camel] !== undefined ? o[camel] : o[snake];

function toMember(m: Record<string, unknown>): AccessReviewMember {
  return {
    membershipId: String(pick(m, 'membershipId', 'membership_id') ?? ''),
    userId: String(pick(m, 'userId', 'user_id') ?? ''),
    email: String(m.email ?? ''),
    fullName: String(pick(m, 'fullName', 'full_name') ?? '—'),
    isActive: pick(m, 'isActive', 'is_active') !== false,
    platformRole: String(pick(m, 'platformRole', 'platform_role') ?? 'viewer'),
    orgRole: String(pick(m, 'orgRole', 'org_role') ?? 'member'),
    status: String(m.status ?? 'active'),
    roleAssignments: Number(pick(m, 'roleAssignments', 'role_assignments') ?? 0),
    activeApiKeys: Number(pick(m, 'activeApiKeys', 'active_api_keys') ?? 0),
    lastLoginAtISO: str(pick(m, 'lastLoginAt', 'last_login_at')),
    lastReviewedAtISO: str(pick(m, 'lastReviewedAt', 'last_reviewed_at')),
    reviewDue: pick(m, 'reviewDue', 'review_due') === true,
  };
}

function toErasure(r: Record<string, unknown>): ErasureRequest {
  return {
    id: String(r.id ?? ''),
    userId: String(pick(r, 'userId', 'user_id') ?? ''),
    status: String(r.status ?? 'pending') as ErasureStatus,
    reason: str(r.reason),
    scheduledForISO: str(pick(r, 'scheduledFor', 'scheduled_for')),
    completedAtISO: str(pick(r, 'completedAt', 'completed_at')),
    createdAtISO: str(pick(r, 'createdAt', 'created_at')),
  };
}

/* ── بازبینی دسترسی (بند ۱.۱۳) ─────────────────────── */
export async function accessReview(orgId: string): Promise<AccessReviewReport | null> {
  if (!privacyIsLive || !orgId) return null;
  const raw = (await accessReviewApi.report(orgId)) as Record<string, unknown>;
  return {
    orgId: String(pick(raw, 'orgId', 'org_id') ?? orgId),
    orgName: str(pick(raw, 'orgName', 'org_name')),
    intervalDays: Number(pick(raw, 'intervalDays', 'interval_days') ?? 90),
    totalMembers: Number(pick(raw, 'totalMembers', 'total_members') ?? 0),
    dueMembers: Number(pick(raw, 'dueMembers', 'due_members') ?? 0),
    members: (Array.isArray(raw.members) ? raw.members : []).map(
      (m) => toMember(m as Record<string, unknown>),
    ),
  };
}

/** «این دسترسی‌ها را دیدم و تأیید می‌کنم» — خروجی: تعداد عضویتِ ثبت‌شده */
export async function confirmAccessReview(
  orgId: string, membershipIds?: string[],
): Promise<number> {
  if (!privacyIsLive || !orgId) return 0;
  const res = (await accessReviewApi.confirm(orgId, membershipIds)) as Record<string, unknown>;
  return Number(res.reviewed ?? 0);
}

/* ── دادهٔ شخصی (بندهای ۸.۵ و ۸.۶) ──────────────────── */
export function myDataExport(): Promise<Record<string, unknown>> {
  return privacyApi.myExport();
}

export async function myErasureRequests(): Promise<ErasureRequest[]> {
  if (!privacyIsLive) return [];
  const res = await privacyApi.listErasureRequests();
  return listOf<Record<string, unknown>>(res).map(toErasure);
}

export async function requestMyErasure(reason: string): Promise<ErasureRequest> {
  const res = (await privacyApi.requestErasure({ reason })) as Record<string, unknown>;
  return toErasure(res);
}

/** صف بررسی برای مدیر سازمان و سوپرادمین — دامنه‌اش را سرور می‌بندد. */
export async function pendingErasureRequests(): Promise<ErasureRequest[]> {
  if (!privacyIsLive) return [];
  const res = await privacyApi.listErasureRequests('pending');
  return listOf<Record<string, unknown>>(res).map(toErasure);
}

/**
 * تأیید یا رد یک درخواست حذف.
 *
 * ⚠️ سرور اجازه نمی‌دهد صاحبِ داده درخواست خودش را تأیید کند (تفکیک
 * وظایف). رابط هم همان دکمه را نشان نمی‌دهد، ولی گاردِ واقعی سرور است.
 */
export async function reviewErasure(
  id: string, approve: boolean, note?: string,
): Promise<ErasureRequest> {
  const res = (await privacyApi.reviewErasure(id, { approve, note })) as Record<string, unknown>;
  return toErasure(res);
}

export async function cancelErasure(id: string): Promise<ErasureRequest> {
  const res = (await privacyApi.cancelErasure(id)) as Record<string, unknown>;
  return toErasure(res);
}

/** پیام خطای قابل نمایش — همان قرارداد `ticketError` */
export function privacyError(e: unknown, fallback: string): string {
  return e instanceof ApiError ? e.message : fallback;
}
