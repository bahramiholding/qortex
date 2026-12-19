'use client';
/* فهرست کاربران، سازمان‌ها و طرح‌های پلتفرم — از سرور واقعی.

   ══ چرا این فایل ساخته شد ══

   صفحه‌های «مدیریت کاربران»، «سازمان‌ها» و «طرح‌ها» مستقیم از
   `useAppStore().db` می‌خواندند، یعنی از دادهٔ اولیهٔ محلی. هر کاربری
   که واقعاً ثبت‌نام می‌کرد یا هر سازمانی که
   `apps/api/app/tools/seed_load.py` می‌ساخت، در دیتابیس بود ولی در این
   فهرست‌ها *هرگز* دیده نمی‌شد. گزارش مالک دقیقاً همین بود: «۵۰ کاربر و
   ۵ سازمان و ۶ طرح ساختی، ولی در فهرست‌ها هیچ‌چیز تازه‌ای نیست».

   ══ الگو ══

   همان الگوی `ticket-service.ts`: یک امضا، دو پیاده‌سازی. در حالت
   `mock` هیچ درخواستی زده نمی‌شود و صفحه روی دادهٔ محلی می‌ماند (تا
   دمو و اجرای بدون بک‌اند نشکند). در حالت `api` از سرور می‌خواند.

   ⚠️ شکل snake_case سرور به کامپوننت نشت نمی‌کند؛ همه‌چیز همین‌جا به
   camelCase ترجمه می‌شود — مثل ticket-service. */
import { DATA_MODE, api } from './client';
import { listOf, orgsApi, proposalsApi, userMgmtApi, usersApi } from './endpoints';

export const directoryMode: 'api' | 'mock' = DATA_MODE;
export const directoryIsLive = directoryMode === 'api';

/* ── شکل‌های داخلی ──────────────────────────────────── */

export interface DirectoryUser {
  id: string;
  name: string;
  email: string;
  role: string;
  orgId: string | null;
  orgName: string | null;
  isActive: boolean;
  emailVerified: boolean;
  lastLoginISO: string | null;
  createdAtISO: string | null;
}

export interface DirectoryOrg {
  id: string;
  name: string;
  slug: string | null;
  licenseType: string | null;
  licenseExpiresISO: string | null;
  isActive: boolean;
  createdAtISO: string | null;
}

export interface DirectoryProposal {
  id: string;
  title: string;
  status: string;
  companyName: string | null;
  industry: string | null;
  orgId: string | null;
  orgName: string | null;
  npv: number | null;
  irr: number | null;
  payback: number | null;
  totalInvestment: number | null;
  createdAtISO: string | null;
  updatedAtISO: string | null;
}

export interface Page<T> { items: T[]; total: number }

/** جزئیات کامل یک کاربر — صفحهٔ فهرست فقط خلاصه دارد. */
export interface UserDetail extends DirectoryUser {
  phone: string | null;
  jobTitle: string | null;
  departmentName: string | null;
  twoFactor: boolean;
  organizations: { id: string; name: string; role: string | null }[];
}

/** تاریخ سرور گاهی با زمان می‌آید و گاهی بدون — فقط بخش تاریخ لازم است. */
const dayOf = (v: unknown): string | null => {
  const s = typeof v === 'string' ? v : '';
  return s ? s.slice(0, 10) : null;
};

const empty = <T,>(): Page<T> => ({ items: [], total: 0 });

/* ── کاربران ────────────────────────────────────────── */

export async function listUsers(opts: {
  page?: number; pageSize?: number; q?: string; role?: string; orgId?: string;
} = {}): Promise<Page<DirectoryUser>> {
  if (!directoryIsLive) return empty<DirectoryUser>();

  const query: Record<string, string | number> = {
    page: opts.page ?? 1,
    page_size: opts.pageSize ?? 100,
  };
  if (opts.q?.trim()) query.q = opts.q.trim();
  if (opts.role) query.role = opts.role;
  if (opts.orgId) query.org_id = opts.orgId;

  const res = await usersApi.list(query) as { total?: number };
  const rows = listOf<Record<string, unknown>>(res);
  return {
    total: res?.total ?? rows.length,
    items: rows.map((u) => ({
      id: String(u.id ?? ''),
      name: String(u.full_name ?? u.email ?? '—'),
      email: String(u.email ?? ''),
      role: String(u.role ?? 'viewer'),
      orgId: u.org_id ? String(u.org_id) : null,
      orgName: u.org_name ? String(u.org_name) : null,
      isActive: u.is_active !== false,
      emailVerified: u.is_email_verified === true,
      lastLoginISO: dayOf(u.last_login_at),
      createdAtISO: dayOf(u.created_at),
    })),
  };
}

/* ── سازمان‌ها ──────────────────────────────────────── */

export async function listOrgs(): Promise<Page<DirectoryOrg>> {
  if (!directoryIsLive) return empty<DirectoryOrg>();

  const res = await orgsApi.list({ page_size: 100 }) as { total?: number };
  const rows = listOf<Record<string, unknown>>(res);
  return {
    total: res?.total ?? rows.length,
    items: rows.map((o) => ({
      id: String(o.id ?? ''),
      name: String(o.name ?? '—'),
      slug: o.slug ? String(o.slug) : null,
      licenseType: o.license_type ? String(o.license_type) : null,
      licenseExpiresISO: dayOf(o.license_expires_at),
      isActive: o.is_active !== false,
      createdAtISO: dayOf(o.created_at),
    })),
  };
}

/* ── طرح‌ها ─────────────────────────────────────────── */

export async function listProposals(opts: {
  page?: number; pageSize?: number; orgId?: string; status?: string; q?: string; signal?: AbortSignal;
} = {}): Promise<Page<DirectoryProposal>> {
  if (!directoryIsLive) return empty<DirectoryProposal>();

  const query: Record<string, string | number> = {
    page: opts.page ?? 1,
    page_size: opts.pageSize ?? 100,
  };
  if (opts.orgId) query.org_id = opts.orgId;
  if (opts.status) query.status = opts.status;
  if (opts.q?.trim()) query.q = opts.q.trim();

  const res = await proposalsApi.list(query, opts.signal) as { total?: number };
  const rows = listOf<Record<string, unknown>>(res);
  const numOrNull = (v: unknown) => (typeof v === 'number' ? v : null);
  return {
    total: res?.total ?? rows.length,
    items: rows.map((p) => ({
      id: String(p.id ?? ''),
      title: String(p.title ?? '—'),
      status: String(p.status ?? ''),
      companyName: p.company_name ? String(p.company_name) : null,
      industry: p.industry ? String(p.industry) : null,
      orgId: p.org_id ? String(p.org_id) : null,
      orgName: p.org_name ? String(p.org_name) : null,
      npv: numOrNull(p.kpi_npv),
      irr: numOrNull(p.kpi_irr),
      payback: numOrNull(p.kpi_payback),
      totalInvestment: numOrNull(p.kpi_total_investment),
      createdAtISO: dayOf(p.created_at),
      updatedAtISO: dayOf(p.updated_at),
    })),
  };
}


/* ── جزئیات و ابزارهای یک کاربر ─────────────────────── */

const str = (v: unknown): string | null => (v == null || v === '' ? null : String(v));

/** جزئیات کاربر + سازمان‌هایش. سازمان‌ها اندپوینت جداست، پس موازی
    خوانده می‌شوند؛ اگر آن یکی شکست بخورد، جزئیات نباید از دست برود. */
export async function getUserDetail(id: string): Promise<UserDetail | null> {
  if (!directoryIsLive) return null;
  const [d, orgsRes] = await Promise.all([
    userMgmtApi.detail(id) as Promise<Record<string, unknown>>,
    userMgmtApi.organizations(id).catch(() => null),
  ]);
  if (!d) return null;
  const orgRows = orgsRes ? listOf<Record<string, unknown>>(orgsRes) : [];
  return {
    id: String(d.id ?? id),
    name: String(d.full_name ?? d.email ?? '—'),
    email: String(d.email ?? ''),
    role: String(d.role ?? 'viewer'),
    orgId: d.org_id ? String(d.org_id) : null,
    orgName: str(d.org_name),
    isActive: d.is_active !== false,
    emailVerified: d.is_email_verified === true,
    lastLoginISO: dayOf(d.last_login_at),
    createdAtISO: dayOf(d.created_at),
    phone: str(d.phone ?? d.mobile),
    jobTitle: str(d.job_title ?? d.title),
    departmentName: str(d.department_name ?? d.department),
    twoFactor: d.is_2fa_enabled === true || d.two_factor_enabled === true,
    organizations: orgRows.map((o) => ({
      id: String(o.id ?? o.org_id ?? ''),
      name: String(o.name ?? o.org_name ?? '—'),
      role: str(o.role ?? o.org_role),
    })),
  };
}

/** فعال/غیرفعال‌کردن حساب. سرور منبع حقیقت است — خروجی را همان‌جا
    بخوان، نه از حدسِ کلاینت. */
export async function setUserActive(id: string, active: boolean): Promise<void> {
  if (!directoryIsLive) return;
  if (active) await userMgmtApi.activate(id);
  else await userMgmtApi.deactivate(id);
}

/** ارسال کد بازیابی رمز با پیامک. */
/** «ارسال کد بازیابی رمز» از پنل سوپرادمین — سرور خودش کانال را انتخاب می‌کند: پیامک اگر فعال است و کاربر
    شماره دارد، وگرنه ایمیل (apps/api/app/routers/user_management.py › send_password_reset). پیش‌تر فقط پیامک بود
    و بدون درگاه پیامک یا شمارهٔ موبایل همیشه شکست می‌خورد. */
export async function sendPasswordReset(userId: string): Promise<{ channel: 'sms' | 'email'; to: string } | null> {
  if (!directoryIsLive) return null;
  return api.post<{ channel: 'sms' | 'email'; to: string }>(`/user-mgmt/users/${userId}/send-password-reset`);
}

/** آمار یک سازمان برای صفحهٔ جزئیات. شکلش روی سرور ثابت نیست، پس
    خام برمی‌گردد و صفحه هرچه را می‌شناسد نشان می‌دهد. */
export async function getOrgAnalytics(orgId: string): Promise<Record<string, unknown> | null> {
  if (!directoryIsLive) return null;
  try { return (await userMgmtApi.orgAnalytics(orgId)) as Record<string, unknown>; }
  catch { return null; }
}

/** شکلِ آمار سازمان، همان‌طور که `/user-mgmt/analytics/orgs/{id}`
    می‌دهد — با openapi و پاسخ واقعی سنجیده شد. */
export interface OrgAnalytics {
  memberCount: number;
  activeMembers: number;
  suspended: number;
  roleDistribution: { name: string; value: number }[];
  registrations: { name: string; value: number }[];
}

const bucket = (v: unknown): { name: string; value: number }[] =>
  Array.isArray(v)
    ? v.map((x) => ({ name: String((x as any)?.label ?? '—'), value: Number((x as any)?.value ?? 0) }))
    : [];

export async function getOrgStats(orgId: string): Promise<OrgAnalytics | null> {
  const d = await getOrgAnalytics(orgId);
  if (!d) return null;
  return {
    memberCount: Number(d.member_count ?? 0),
    activeMembers: Number(d.active_members ?? 0),
    suspended: Number(d.suspended_or_left ?? 0),
    roleDistribution: bucket(d.role_distribution),
    registrations: bucket(d.registrations_last_30_days),
  };
}

/** رویدادهای حسابرسی یک سازمان. */
export interface OrgEvent { id: string; action: string; resource: string | null; success: boolean; atISO: string | null }

export async function listOrgActivity(orgId: string): Promise<OrgEvent[]> {
  if (!directoryIsLive) return [];
  try {
    const res = await orgsApi.orgActivity(orgId);
    return listOf<Record<string, unknown>>(res).map((e) => ({
      id: String(e.id ?? ''),
      action: String(e.action ?? '—'),
      resource: str(e.resource_type),
      success: e.success !== false,
      atISO: dayOf(e.created_at),
    }));
  } catch { return []; }
}

/** یک سازمان از فهرست — سرور اندپوینت «یک سازمان» ندارد، پس از همان
    فهرست برداشته می‌شود. با ۶ سازمان ارزان است؛ اگر روزی صدها شد،
    باید اندپوینت اختصاصی اضافه شود. */
export async function getOrg(orgId: string): Promise<DirectoryOrg | null> {
  const page = await listOrgs();
  return page.items.find((o) => o.id === orgId) ?? null;
}

/* ── آمار پلتفرم برای داشبورد سوپرادمین ─────────────── */

export interface PlatformOverview {
  totalUsers: number;
  activeUsers: number;
  inactiveUsers: number;
  usersByRole: { name: string; value: number }[];
  usersByOrg: { name: string; value: number }[];
  registrations: { name: string; value: number }[];
}

/** `GET /user-mgmt/analytics/overview` — شمارش‌های واقعیِ سرور.

    چرا لازم شد: داشبورد سوپرادمین از `db.users` و `db.orgs` محلی
    می‌خواند، پس همیشه اعداد دادهٔ اولیه را نشان می‌داد نه واقعیت.
    گزارش مالک: «آمار داشبورد به‌روز نیست». */
export async function getPlatformOverview(): Promise<PlatformOverview | null> {
  if (!directoryIsLive) return null;
  try {
    const d = (await userMgmtApi.overview()) as Record<string, unknown>;
    return {
      totalUsers: Number(d.total_users ?? 0),
      activeUsers: Number(d.active_users ?? 0),
      inactiveUsers: Number(d.inactive_users ?? 0),
      usersByRole: bucket(d.users_by_role),
      usersByOrg: bucket(d.users_by_org),
      registrations: bucket(d.registrations_last_30_days),
    };
  } catch { return null; }
}
