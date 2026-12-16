'use client';
/* سرویس تیکت — یک امضا، دو پیاده‌سازی (همان الگوی auth-service).

   حالت api: بک‌اند واقعی، `/api/v1/tickets`. پیوست فایل، نقش پاسخگو،
   یادداشت داخلی و تعیین کاربر پاسخگو فقط اینجا معنا دارند چون هر سه
   به جدول‌های سرور تکیه می‌کنند.

   حالت mock: همان رفتار قبلیِ صفحه روی دادهٔ محلی — فهرست، ساخت تیکت
   و پاسخ. این حالت برای دمو و اجرای بدون بک‌اند لازم است و تست‌های
   منطقی به آن تکیه دارند.

   تفاوت دو حالت واقعی است، نه جزئیات پیاده‌سازی، پس پنهانش نمی‌کنیم:
   `FEATURES.attachments` و `FEATURES.responders` می‌گویند کدام بخش
   رابط کاربری باید در این حالت اصلاً نمایش داده نشود. مخفی‌کردن
   دکمه‌ای که کلیکش قطعاً شکست می‌خورد، صادقانه‌تر از نشان‌دادن آن است.

   ⚠️ شکل رکورد سرور (snake_case) هرگز به کامپوننت‌ها نشت نمی‌کند —
   همه‌چیز اینجا به شکل داخلیِ camelCase ترجمه می‌شود. اگر بک‌اند
   نامی را عوض کند، فقط این فایل می‌شکند نه ده کامپوننت. */
import { ApiError, DATA_MODE } from './client';
import { listOf, ticketsApi } from './endpoints';

export type TicketMode = 'api' | 'mock';
export const ticketMode: TicketMode = DATA_MODE;

/** کدام بخش‌های تیکتینگ در حالت جاری واقعاً کار می‌کنند */
export const FEATURES = {
  /** پیوست فایل و تصویر — حالت سرور: فضای ذخیره‌سازی سرور؛ حالت محلی: dataURL در همین مرورگر
      (همان رفتار دمو، سقف ۲ مگابایت برای هر فایل). پیش‌تر در حالت محلی پنهان بود و کاربر
      گزارش داد «قابلیت ارسال تصاویر داشتیم». */
  attachments: true,
  /** نقش پاسخگو و انتخاب کاربر پاسخگو — به عضویت سازمانی سرور نیاز دارد */
  responders: ticketMode === 'api',
  /** یادداشت داخلی — سرور آن را از دید درخواست‌دهنده پنهان می‌کند */
  internalNotes: ticketMode === 'api',
} as const;

/* ── شکل‌های داخلی ──────────────────────────────────── */
export type TicketScope = 'platform' | 'organization' | 'peer';
export type TicketPriority = 'low' | 'medium' | 'high' | 'urgent';
export type TicketStatus = 'open' | 'pending' | 'in_progress' | 'resolved' | 'closed';
/** نقش سازمانی — «staff» همان پاسخگوی تیکت است */
export type OrgRole = 'org_admin' | 'staff' | 'member';

export interface TicketAttachment {
  id: string;
  filename: string;
  mimeType: string;
  sizeBytes: number;
  createdAtISO: string;
  /** فقط حالت محلی: محتوای فایل (data:) — نیازی به دریافت از سرور ندارد */
  dataUrl?: string;
}

/** پیوست ذخیره‌شده در دادهٔ محلی (حالت mock) */
export interface LocalAttachment { id: string; name: string; size: number; type: string; dataUrl: string; createdAtISO?: string }

/** سقف هر فایل در حالت محلی — همان دمو (localStorage جای کمی دارد) */
export const LOCAL_ATTACH_MAX_BYTES = 2 * 1024 * 1024;

/** فایل‌های انتخاب‌شده ← پیوست محلی (dataURL). خطا = پیام فارسی برای کاربر. */
export async function filesToLocalAttachments(files: File[]): Promise<LocalAttachment[]> {
  const out: LocalAttachment[] = [];
  for (const f of files) {
    if (f.size > LOCAL_ATTACH_MAX_BYTES) {
      throw new Error(`حجم «${f.name}» بیش از ۲ مگابایت است (سقف نسخهٔ محلی)`);
    }
    const dataUrl = await new Promise<string>((resolve, reject) => {
      const r = new FileReader();
      r.onload = () => resolve(String(r.result));
      r.onerror = () => reject(new Error(`خواندن «${f.name}» ممکن نشد`));
      r.readAsDataURL(f);
    });
    out.push({ id: `a${Date.now()}${out.length}`, name: f.name, size: f.size, type: f.type || 'application/octet-stream', dataUrl, createdAtISO: new Date().toISOString() });
  }
  return out;
}

export interface TicketMessage {
  id: string;
  senderId: string;
  senderName: string;
  body: string;
  isInternalNote: boolean;
  createdAtISO: string;
  attachments: TicketAttachment[];
}

export interface TicketSummary {
  id: string;
  number: string;
  subject: string;
  categoryId: string | null;
  scope: TicketScope;
  orgId: string | null;
  targetUserId: string | null;
  createdBy: string;
  createdByName: string;
  assignedTo: string | null;
  assignedToName: string | null;
  priority: TicketPriority;
  status: TicketStatus;
  color: string;
  lastMessageAtISO: string;
  createdAtISO: string;
  reopenedCount: number;
}

export interface TicketDetail extends TicketSummary {
  messages: TicketMessage[];
  /** آیا کاربر جاری پاسخگوی این تیکت است (تغییر وضعیت/اولویت/تخصیص) */
  canManage: boolean;
  /** آیا می‌تواند پیام جدید بفرستد — تیکت بسته یا عضویت لغوشده یعنی نه */
  canReply: boolean;
}

export interface TicketCategory {
  id: string;
  orgId: string | null;
  name: string;
  colorHex: string;
  isActive: boolean;
}

export interface Membership {
  id: string;
  userId: string;
  orgId: string;
  orgName: string;
  orgRole: OrgRole;
  canTicketOrg: boolean;
  canTicketPeers: boolean;
  status: string;
  fullName: string;
  email: string;
  /* بند ۱۶٫۲ — دپارتمان روی همین عضویت می‌نشیند، نه روی حساب کاربری.
     صفحهٔ «کاربران و دسترسی‌ها» از همین می‌خواند و می‌نویسد. */
  departmentId: string | null;
  departmentName: string | null;
  /** v8.3.1 — نقش و وضعیت «حساب» کاربر (نه نقش پاسخگو) */
  userRole: string | null;
  userActive: boolean;
}

export interface AssignableUser {
  userId: string;
  fullName: string;
  email: string;
  responderRole: string;
}

export interface SupportAgent {
  id: string;
  userId: string;
  fullName: string;
  email: string;
  note: string | null;
  isActive: boolean;
}

export interface OrgTicketSettings {
  orgId: string;
  allowMemberToMember: boolean;
  requireCategory: boolean;
  autoAssignToOrgAdmin: boolean;
}

/* ── ترجمهٔ شکل سرور ────────────────────────────────── */
export type Raw = Record<string, unknown>;
const str = (v: unknown): string => (typeof v === 'string' ? v : '');
const strOrNull = (v: unknown): string | null => (typeof v === 'string' && v ? v : null);
const num = (v: unknown): number => (typeof v === 'number' && Number.isFinite(v) ? v : 0);
const bool = (v: unknown): boolean => v === true;

function toAttachment(r: Raw): TicketAttachment {
  return {
    id: str(r.id),
    filename: str(r.filename) || 'file',
    mimeType: str(r.mime_type) || 'application/octet-stream',
    sizeBytes: num(r.size_bytes),
    createdAtISO: str(r.created_at),
  };
}

function toMessage(r: Raw): TicketMessage {
  return {
    id: str(r.id),
    senderId: str(r.sender_id),
    // sender_name را بک‌اند پر می‌کند؛ اگر روزی خالی برگردد، UUID
    // نشان‌دادن بدتر از «کاربر» است.
    senderName: str(r.sender_name) || 'کاربر',
    body: str(r.body),
    isInternalNote: bool(r.is_internal_note),
    createdAtISO: str(r.created_at),
    attachments: (Array.isArray(r.attachments) ? r.attachments : []).map((a) => toAttachment(a as Raw)),
  };
}

/** رکورد خام سرور → خلاصهٔ تیکت. صادر شده تا آزمون بتواند
    شکل‌شناسی را مستقل از شبکه بسنجد — همان نقشی که
    `lib/selectors.ts` برای رکورد لایسنس دارد. */
export function parseTicket(r: Raw): TicketSummary {
  return {
    id: str(r.id),
    number: str(r.ticket_number),
    subject: str(r.subject),
    categoryId: strOrNull(r.category_id),
    scope: (str(r.target_scope) || 'platform') as TicketScope,
    orgId: strOrNull(r.target_org_id),
    targetUserId: strOrNull(r.target_user_id),
    createdBy: str(r.created_by),
    createdByName: str(r.created_by_name) || 'کاربر',
    assignedTo: strOrNull(r.assigned_to),
    assignedToName: strOrNull(r.assigned_to_name),
    priority: (str(r.priority) || 'medium') as TicketPriority,
    status: (str(r.status) || 'open') as TicketStatus,
    color: str(r.color) || '#64748b',
    lastMessageAtISO: str(r.last_message_at) || str(r.created_at),
    createdAtISO: str(r.created_at),
    reopenedCount: num(r.reopened_count),
  };
}

/** رکورد خام سرور → تیکت کامل با گفتگو و مجوزهای کاربر جاری */
export function parseTicketDetail(r: Raw): TicketDetail {
  return {
    ...parseTicket(r),
    messages: (Array.isArray(r.messages) ? r.messages : []).map((m) => toMessage(m as Raw)),
    canManage: bool(r.can_manage),
    canReply: bool(r.can_reply),
  };
}

function toCategory(r: Raw): TicketCategory {
  return {
    id: str(r.id),
    orgId: strOrNull(r.org_id),
    name: str(r.name),
    colorHex: str(r.color_hex) || '#64748b',
    isActive: r.is_active !== false,
  };
}

function toMembership(r: Raw): Membership {
  return {
    id: str(r.id),
    userId: str(r.user_id),
    orgId: str(r.org_id),
    orgName: str(r.org_name) || 'سازمان',
    orgRole: (str(r.org_role) || 'member') as OrgRole,
    canTicketOrg: r.can_ticket_org !== false,
    canTicketPeers: bool(r.can_ticket_peers),
    status: str(r.status) || 'active',
    fullName: str(r.full_name) || str(r.email) || 'کاربر',
    email: str(r.email),
    departmentId: str(r.department_id) || null,
    departmentName: str(r.department_name) || null,
    userRole: str(r.user_role) || null,
    userActive: r.user_is_active !== false,
  };
}

/* ── حالت mock: دادهٔ محلی ─────────────────────────────
   شکل رکورد محلی از seed می‌آید (`db.tickets`) و با شکل سرور یکی
   نیست. اینجا به همان شکل داخلی ترجمه می‌شود تا صفحه‌ها فقط یک
   شکل بشناسند. */
export interface LocalTicket {
  id: string;
  ticketNumber?: string;
  subject?: string;
  categoryId?: string | null;
  priority?: string;
  status?: string;
  orgId?: string | null;
  createdByUserId?: string;
  createdByName?: string;
  createdAtISO?: string;
  lastMessageAtISO?: string;
  messages?: {
    id: string; authorName?: string; authorIsAgent?: boolean;
    content?: string; createdAtISO?: string;
    attachments?: LocalAttachment[];
  }[];
}

/** وضعیت‌های قدیمیِ دادهٔ محلی به واژگان سرور نگاشت می‌شوند */
const LOCAL_STATUS: Record<string, TicketStatus> = {
  open: 'open',
  answered: 'in_progress',
  pending: 'pending',
  closed: 'closed',
  resolved: 'resolved',
};

export function fromLocal(t: LocalTicket): TicketDetail {
  const messages = (t.messages ?? []).map((m) => ({
    id: m.id,
    senderId: m.authorIsAgent ? 'agent' : (t.createdByUserId ?? ''),
    senderName: m.authorName ?? 'کاربر',
    body: m.content ?? '',
    isInternalNote: false,
    createdAtISO: m.createdAtISO ?? '',
    attachments: (m.attachments ?? []).map((a): TicketAttachment => ({
      id: a.id, filename: a.name, mimeType: a.type, sizeBytes: a.size,
      createdAtISO: a.createdAtISO ?? m.createdAtISO ?? '', dataUrl: a.dataUrl,
    })),
  }));
  const status = LOCAL_STATUS[t.status ?? 'open'] ?? 'open';
  return {
    id: t.id,
    number: t.ticketNumber ?? t.id,
    subject: t.subject ?? '',
    categoryId: t.categoryId ?? null,
    scope: 'organization',
    orgId: t.orgId ?? null,
    targetUserId: null,
    createdBy: t.createdByUserId ?? '',
    createdByName: t.createdByName ?? 'کاربر',
    assignedTo: null,
    assignedToName: null,
    priority: (t.priority ?? 'medium') as TicketPriority,
    status,
    color: '#64748b',
    lastMessageAtISO: t.lastMessageAtISO ?? t.createdAtISO ?? '',
    createdAtISO: t.createdAtISO ?? '',
    reopenedCount: 0,
    messages,
    canManage: false,
    canReply: status !== 'closed',
  };
}

/* ── عملیات ─────────────────────────────────────────── */
export interface TicketFilters {
  status?: TicketStatus | '';
  priority?: TicketPriority | '';
  scope?: TicketScope | '';
  search?: string;
  page?: number;
  pageSize?: number;
}

export interface TicketPage {
  items: TicketSummary[];
  total: number;
  page: number;
  pageSize: number;
}

export async function listTickets(f: TicketFilters = {}, signal?: AbortSignal): Promise<TicketPage> {
  const res = await ticketsApi.list({
    status: f.status || undefined,
    priority: f.priority || undefined,
    target_scope: f.scope || undefined,
    search: f.search || undefined,
    page: f.page ?? 1,
    page_size: f.pageSize ?? 50,
  }, signal) as Raw;
  return {
    items: listOf<Raw>(res).map(parseTicket),
    total: num(res?.total),
    page: num(res?.page) || 1,
    pageSize: num(res?.page_size) || 50,
  };
}

export async function getTicket(id: string): Promise<TicketDetail> {
  return parseTicketDetail(await ticketsApi.get(id) as Raw);
}

export interface NewTicket {
  subject: string;
  body: string;
  scope: TicketScope;
  orgId?: string | null;
  targetUserId?: string | null;
  categoryId?: string | null;
  priority: TicketPriority;
}

export async function createTicket(input: NewTicket): Promise<TicketDetail> {
  return parseTicketDetail(await ticketsApi.create({
    subject: input.subject.trim(),
    body: input.body.trim(),
    target_scope: input.scope,
    target_org_id: input.orgId || null,
    target_user_id: input.targetUserId || null,
    category_id: input.categoryId || null,
    priority: input.priority,
  }) as Raw);
}

export async function replyToTicket(
  id: string, body: string, isInternalNote = false,
): Promise<TicketMessage> {
  return toMessage(await ticketsApi.reply(id, {
    body: body.trim(), is_internal_note: isInternalNote,
  }) as Raw);
}

/** آپلود پیوست روی یک پیام موجود. سرور نام فیلد را «files» می‌خواهد. */
export async function uploadAttachments(
  ticketId: string, messageId: string, files: File[],
): Promise<TicketAttachment[]> {
  if (!files.length) return [];
  const form = new FormData();
  for (const f of files) form.append('files', f, f.name);
  const res = await ticketsApi.attach(ticketId, messageId, form);
  return listOf<Raw>(res).map(toAttachment);
}

export async function setStatus(id: string, status: TicketStatus, note?: string): Promise<TicketSummary> {
  return parseTicket(await ticketsApi.changeStatus(id, status, note) as Raw);
}

export async function assignTicket(id: string, userId: string): Promise<TicketSummary> {
  return parseTicket(await ticketsApi.update(id, { assigned_to: userId }) as Raw);
}

export async function setPriority(id: string, priority: TicketPriority): Promise<TicketSummary> {
  return parseTicket(await ticketsApi.update(id, { priority }) as Raw);
}

export async function listAssignableUsers(id: string): Promise<AssignableUser[]> {
  return listOf<Raw>(await ticketsApi.assignableUsers(id)).map((r) => ({
    userId: str(r.user_id),
    fullName: str(r.full_name) || str(r.email),
    email: str(r.email),
    responderRole: str(r.responder_role) || 'member',
  }));
}

export async function listCategories(orgId?: string | null): Promise<TicketCategory[]> {
  return listOf<Raw>(await ticketsApi.categories(orgId ? { org_id: orgId } : undefined))
    .map(toCategory)
    .filter((c) => c.isActive);
}

export async function myOrganizations(): Promise<Membership[]> {
  return listOf<Raw>(await ticketsApi.myOrganizations()).map(toMembership);
}

/** `withSuspended`: عضوهای تعلیق‌شده هم بیایند تا مدیر بتواند دوباره فعالشان کند (صفحهٔ کاربران). */
export async function listMembers(orgId: string, withSuspended = false): Promise<Membership[]> {
  if (!withSuspended) return listOf<Raw>(await ticketsApi.members(orgId)).map(toMembership);
  return listOf<Raw>(await ticketsApi.members(orgId, { status: 'all' })).map(toMembership)
    .filter((m) => m.status === 'active' || m.status === 'suspended');
}

export async function setMemberRole(
  orgId: string, userId: string, patch: { orgRole?: OrgRole; canTicketOrg?: boolean; canTicketPeers?: boolean },
): Promise<Membership> {
  return toMembership(await ticketsApi.updateMember(orgId, userId, {
    org_role: patch.orgRole,
    can_ticket_org: patch.canTicketOrg,
    can_ticket_peers: patch.canTicketPeers,
  }) as Raw);
}

export async function getOrgSettings(orgId: string): Promise<OrgTicketSettings> {
  const r = await ticketsApi.orgSettings(orgId) as Raw;
  return {
    orgId: str(r.org_id),
    allowMemberToMember: bool(r.allow_member_to_member),
    requireCategory: r.require_category !== false,
    autoAssignToOrgAdmin: r.auto_assign_to_org_admin !== false,
  };
}

export async function saveOrgSettings(
  orgId: string, patch: Partial<Omit<OrgTicketSettings, 'orgId'>>,
): Promise<OrgTicketSettings> {
  const r = await ticketsApi.updateOrgSettings(orgId, {
    allow_member_to_member: patch.allowMemberToMember,
    require_category: patch.requireCategory,
    auto_assign_to_org_admin: patch.autoAssignToOrgAdmin,
  }) as Raw;
  return {
    orgId: str(r.org_id),
    allowMemberToMember: bool(r.allow_member_to_member),
    requireCategory: r.require_category !== false,
    autoAssignToOrgAdmin: r.auto_assign_to_org_admin !== false,
  };
}

export async function listSupportAgents(): Promise<SupportAgent[]> {
  return listOf<Raw>(await ticketsApi.supportAgents()).map((r) => ({
    id: str(r.id),
    userId: str(r.user_id),
    fullName: str(r.full_name) || str(r.email) || 'کاربر',
    email: str(r.email),
    note: strOrNull(r.note),
    isActive: r.is_active !== false,
  }));
}

export async function addSupportAgent(userId: string, note?: string): Promise<void> {
  await ticketsApi.addSupportAgent({ user_id: userId, note: note || null });
}

export async function removeSupportAgent(userId: string): Promise<void> {
  await ticketsApi.removeSupportAgent(userId);
}

/* ── پیام خطای قابل نمایش ───────────────────────────── */
export function ticketError(e: unknown, fallback = 'انجام نشد.'): string {
  if (e instanceof ApiError) return e.message || fallback;
  return fallback;
}

/* ── اعتبارسنجی پیوست ─────────────────────────────────
   اعداد و whitelist از `lib/upload-limits.ts` می‌آیند — قرینهٔ
   `apps/api/app/core/upload_limits.py`. قبلاً همین‌جا ۲۰MB و ۹ فرمت
   هاردکد بود، در حالی که سرور عدد دیگری داشت. */
import {
  acceptOf, extensionsOf, uploadHint, uploadProfile, validateUpload,
} from '@/lib/upload-limits';

const TICKET_PROFILE = uploadProfile('ticket');

export const ATTACH_MAX_BYTES = TICKET_PROFILE.maxBytes;
export const ATTACH_MAX_FILES = TICKET_PROFILE.maxFiles;
export const ATTACH_TYPES: Record<string, string> = TICKET_PROFILE.types;
export const ATTACH_ACCEPT = acceptOf(TICKET_PROFILE);
export const ATTACH_EXTENSIONS = extensionsOf(TICKET_PROFILE);
export const ATTACH_HINT = uploadHint('ticket');

export function isImage(mimeType: string): boolean {
  return mimeType.startsWith('image/');
}

/** خطای فارسی، یا رشتهٔ خالی اگر فایل قابل قبول است */
export function validateAttachment(file: File, alreadyPicked = 0): string {
  return validateUpload(file, 'ticket', alreadyPicked);
}
