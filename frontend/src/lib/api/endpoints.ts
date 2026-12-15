/* نقشهٔ نقاط پایانی — تایپ‌شده و منطبق بر openapi.json بک‌اند.

   چرا اینجا و نه پراکنده در صفحه‌ها: نام مسیر و شکل بدنه دو چیزی‌اند
   که بی‌صدا واگرا می‌شوند. اگر بک‌اند مسیری را عوض کند، می‌خواهیم یک
   جا بشکند نه ده صفحه.

   ⚠️ مسیر فهرست طرح‌ها «/proposals/» با اسلش پایانی است. بدون آن
   FastAPI یک ریدایرکت ۳۰۷ می‌دهد که در درخواست‌های دارای هدر
   Authorization گاهی هدر را نگه نمی‌دارد. */
import { api, type RequestOptions } from './client';

/* ── شکل‌های مشترک ─────────────────────────────────── */
export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type?: string;
}

export interface MeResponse {
  user_id: string;
  email: string;
  full_name: string;
  role: string;
  org_id: string | null;
  is_2fa_enabled: boolean;
}

export interface Paged<T> {
  items?: T[];
  total?: number;
  page?: number;
  size?: number;
}

/** پاسخ فهرست گاهی آرایهٔ خام است و گاهی {items,total} — هر دو را بپذیر */
export function listOf<T>(res: unknown): T[] {
  if (Array.isArray(res)) return res as T[];
  const o = res as { items?: T[]; results?: T[]; data?: T[] } | null;
  return o?.items ?? o?.results ?? o?.data ?? [];
}

/* ── احراز هویت ─────────────────────────────────────── */
export const authApi = {
  login: (email: string, password: string, totp_code?: string, captcha?: { token: string; answer: string }, recovery_code?: string) =>
    api.post<TokenResponse>('/auth/login', {
      email, password, totp_code: totp_code || null, recovery_code: recovery_code || null,
      captcha_token: captcha?.token ?? null, captcha_answer: captcha?.answer ?? null,
    }, { anonymous: true }),

  refresh: (refresh_token: string) =>
    api.post<TokenResponse>('/auth/refresh', { refresh_token }, { anonymous: true }),

  me: () => api.get<MeResponse>('/auth/me'),

  logout: () => api.post<void>('/auth/logout').catch(() => undefined),
};

/* ── کاربر جاری ─────────────────────────────────────── */
/* ── مدیریت کاربران (سوپرادمین / مدیر سازمان) ─────────
   این مسیرها از قبل روی سرور بودند و هیچ رابطی نداشتند — بند ۲
   ROADMAP.md. با openapi.json سنجیده شده‌اند. */
export const userMgmtApi = {
  /** نسخه‌های «قوانین و مقررات» که کاربر روی سرور پذیرفته (ثبت‌نام و پذیرش دوباره) */
  termsAcceptances: () =>
    api.get<{ version: string; terms_id: string | null; via: string; accepted_at: string }[]>('/user-mgmt/me/terms-acceptances'),
  acceptTerms: (body: { version: string; terms_id?: string | null }) =>
    api.post<{ version: string; accepted_at: string }>('/user-mgmt/me/terms-acceptances', body),
  detail: (id: string) => api.get(`/user-mgmt/users/${id}`),
  activity: (id: string, query?: RequestOptions['query']) => api.get(`/user-mgmt/users/${id}/activity`, query),
  organizations: (id: string) => api.get(`/user-mgmt/users/${id}/organizations`),
  /** بی org_id: فعال‌سازی کل حساب (فقط سوپرادمین). با org_id: عضویتِ معلق در همان سازمان (مدیر سازمان). */
  activate: (id: string, orgId?: string) =>
    api.post(`/user-mgmt/users/${id}/activate`, undefined, orgId ? { query: { org_id: orgId } } : {}),
  /** نقش حساب کاربر — مدیر سازمان فقط برای اعضای سازمان خودش (users.py › change_user_role) */
  /** v8.4.2: orgId = سازمانی که صفحهٔ «کاربران» رویش باز است (مدیرِ چندسازمانی؛ سرور مدیر بودنش را دوباره می‌سنجد) */
  changeRole: (id: string, role: string, orgId?: string) => api.put(`/users/${id}/role`, { role, ...(orgId ? { org_id: orgId } : {}) }),
  /** بی org_id: غیرفعال‌سازی کل حساب (فقط سوپرادمین). با org_id: تعلیق عضویت در همان سازمان (مدیر سازمان). */
  deactivate: (id: string, orgId?: string) =>
    api.post(`/user-mgmt/users/${id}/deactivate`, undefined, orgId ? { query: { org_id: orgId } } : {}),
  updateProfile: (id: string, body: Record<string, unknown>) => api.patch(`/user-mgmt/users/${id}/profile`, body),
  /** تحلیل یک سازمان — کارت‌های آماری صفحهٔ جزئیات سازمان */
  orgAnalytics: (orgId: string) => api.get(`/user-mgmt/analytics/orgs/${orgId}`),
  overview: () => api.get('/user-mgmt/analytics/overview'),
  /* ── دپارتمان و لینک دعوت (بند ۱۶٫۲) ──────────────────
     ⚠️ `setDepartment` پارامترها را در *کوئری* می‌گیرد نه بدنه — امضای
     سرور همین است (`user_management.set_user_department`). فرستادن در
     بدنه ۴۲۲ می‌دهد. */
  departments: (orgId: string) => api.get(`/user-mgmt/orgs/${orgId}/departments`),
  createDepartment: (orgId: string, body: Record<string, unknown>) =>
    api.post(`/user-mgmt/orgs/${orgId}/departments`, body),
  updateDepartment: (orgId: string, id: string, body: Record<string, unknown>) =>
    api.patch(`/user-mgmt/orgs/${orgId}/departments/${id}`, body),
  removeDepartment: (orgId: string, id: string) =>
    api.del(`/user-mgmt/orgs/${orgId}/departments/${id}`),
  setDepartment: (userId: string, query: RequestOptions['query']) =>
    api.post(`/user-mgmt/users/${userId}/department`, undefined, { query }),

  referralLinks: (orgId: string) => api.get('/user-mgmt/referral-links', { org_id: orgId }),
  createReferralLink: (body: Record<string, unknown>) => api.post('/user-mgmt/referral-links', body),
  toggleReferralLink: (id: string, isActive: boolean) =>
    api.patch(`/user-mgmt/referral-links/${id}`, undefined, { query: { is_active: isActive } }),
  removeReferralLink: (id: string) => api.del(`/user-mgmt/referral-links/${id}`),
  /** v8.4.1: کاربرِ واردشده (حساب از قبل دارد) با کد لینک دعوت عضو سازمان می‌شود */
  joinWithReferralLink: (code: string) => api.post('/user-mgmt/referral-links/redeem', { code }),

  /** ارسال کد بازیابی رمز با پیامک */
  verifyOtp: (body: Record<string, unknown>) =>
    api.post<{ verified: boolean; verification_ticket: string }>('/licensing/auth/sms/verify-otp', body, { anonymous: true }),
  /** درخواست کد از پنل سوپرادمین — با توکن می‌رود تا سرور کپچا نخواهد */
  requestOtpAsAdmin: (body: Record<string, unknown>) =>
    api.post('/licensing/auth/sms/request-otp', body),
  resetPasswordSms: (body: Record<string, unknown>) =>
    api.post('/licensing/auth/sms/reset-password', body, { anonymous: true }),
  requestOtp: (body: Record<string, unknown>) =>
    api.post('/licensing/auth/sms/request-otp', body, { anonymous: true }),
};

export const usersApi = {
  me: () => api.get<Record<string, unknown>>('/users/me'),
  updateMe: (patch: Record<string, unknown>) => api.put('/users/me', patch),
  changePassword: (current_password: string, new_password: string) =>
    api.put('/users/me/password', { current_password, new_password }),  // سرور PUT است؛ POST همیشه ۴۰۵ می‌گرفت
  list: (query?: RequestOptions['query']) => api.get('/users', query),
};

/* ── طرح‌ها ─────────────────────────────────────────── */
export const proposalsApi = {
  list: (query?: RequestOptions['query'], signal?: AbortSignal) => api.get('/proposals/', query, { signal }),
  create: (body: Record<string, unknown>) => api.post('/proposals/', body),
  get: (id: string) => api.get(`/proposals/${id}`),
  update: (id: string, body: Record<string, unknown>) => api.put(`/proposals/${id}`, body),
  remove: (id: string) => api.del(`/proposals/${id}`),
  search: (query?: RequestOptions['query']) => api.get('/proposals/search', query),
  calculate: (id: string) => api.post(`/proposals/${id}/calculate`),
  importExcel: (form: FormData) => api.upload('/proposals/import-excel', form),
};

/* ── گردش‌کار ───────────────────────────────────────── */
export const workflowApi = {
  pending: () => api.get('/workflow/pending'),
  status: (proposalId: string) => api.get(`/workflow/${proposalId}`),
  history: (proposalId: string) => api.get(`/workflow/${proposalId}/history`),
  start: (proposalId: string, comment?: string) => api.post(`/workflow/${proposalId}/start`, { comment: comment ?? null }),
  approve: (proposalId: string, comment?: string) => api.post(`/workflow/${proposalId}/approve`, { comment: comment ?? null }),
  reject: (proposalId: string, comment?: string) => api.post(`/workflow/${proposalId}/reject`, { comment: comment ?? null }),
  revise: (proposalId: string, comment?: string) => api.post(`/workflow/${proposalId}/revise`, { comment: comment ?? null }),
};

/* ── تیکت ───────────────────────────────────────────────
   ⚠️ پیوست به یک *پیام* بسته می‌شود، نه به خود تیکت: مسیر درست
   `/tickets/{id}/messages/{messageId}/attachments` است. نسخهٔ قبلی
   این نقشه `/tickets/{id}/attachments` را صدا می‌زد که در بک‌اند
   وجود ندارد و همیشه ۴۰۵ می‌گرفت. */
export const ticketsApi = {
  list: (query?: RequestOptions['query'], signal?: AbortSignal) => api.get('/tickets', query, { signal }),
  create: (body: Record<string, unknown>) => api.post('/tickets', body),
  get: (id: string) => api.get(`/tickets/${id}`),
  update: (id: string, body: Record<string, unknown>) => api.patch(`/tickets/${id}`, body),
  changeStatus: (id: string, status: string, note?: string) =>
    api.post(`/tickets/${id}/status`, { status, note: note ?? null }),
  history: (id: string) => api.get(`/tickets/${id}/history`),

  reply: (id: string, body: Record<string, unknown>) => api.post(`/tickets/${id}/messages`, body),
  attach: (id: string, messageId: string, form: FormData) =>
    api.upload(`/tickets/${id}/messages/${messageId}/attachments`, form),
  /** آدرس دانلود پیوست — با هدر Bearer خوانده می‌شود، نه در <img src> */
  attachmentPath: (id: string, attachmentId: string) =>
    `/tickets/${id}/attachments/${attachmentId}/download`,

  /** کاربرانی که می‌توانند «پاسخگوی» این تیکت شوند */
  assignableUsers: (id: string) => api.get(`/tickets/${id}/assignable-users`),

  categories: (query?: RequestOptions['query']) => api.get('/tickets/categories', query),
  createCategory: (body: Record<string, unknown>) => api.post('/tickets/categories', body),
  updateCategory: (id: string, body: Record<string, unknown>) =>
    api.patch(`/tickets/categories/${id}`, body),

  /** سازمان‌هایی که کاربر جاری عضو فعالشان است */
  myOrganizations: () => api.get('/tickets/my-organizations'),
  members: (orgId: string, query?: RequestOptions['query']) =>
    api.get(`/tickets/orgs/${orgId}/members`, query),
  updateMember: (orgId: string, userId: string, body: Record<string, unknown>) =>
    api.patch(`/tickets/orgs/${orgId}/members/${userId}`, body),
  addMember: (orgId: string, body: Record<string, unknown>) =>
    api.post(`/tickets/orgs/${orgId}/members`, body),
  orgSettings: (orgId: string) => api.get(`/tickets/orgs/${orgId}/settings`),
  updateOrgSettings: (orgId: string, body: Record<string, unknown>) =>
    api.patch(`/tickets/orgs/${orgId}/settings`, body),

  supportAgents: () => api.get('/tickets/support-agents'),
  addSupportAgent: (body: Record<string, unknown>) => api.post('/tickets/support-agents', body),
  removeSupportAgent: (userId: string) => api.del(`/tickets/support-agents/${userId}`),
};

/* ── لایسنس و خرید ──────────────────────────────────── */
/* v8.3.2: پوسته‌های بی‌استفاده‌ای که به مسیرِ ناموجودِ سرور اشاره می‌کردند حذف شدند
   (my-license، requests، add-ons، price-cart، /orgs/{id}، /org-hierarchy/departments، /backup/settings،
   PUT /validation-rules، /analytics/dashboard) — tools/predeploy/contract */
export const licensingApi = {
  plans: () => api.get('/licensing/plans'),

  /* ── درگاه پرداخت و سرویس پیامک (فقط سوپرادمین) ────────
     پیکربندی روی سرور رمزنگاری‌شده (Fernet) ذخیره می‌شود و هرگز کامل
     برنمی‌گردد؛ فقط ارائه‌دهنده و فیلدهای ماسک‌شده. */
  gatewayPresets: () => api.get('/licensing/admin/gateway-presets'),

  paymentGateways: () => api.get('/licensing/admin/payment-gateways'),
  createPaymentGateway: (body: Record<string, unknown>) =>
    api.post('/licensing/admin/payment-gateways', body),
  updatePaymentGateway: (id: string, body: Record<string, unknown>) =>
    api.put(`/licensing/admin/payment-gateways/${id}`, body),
  removePaymentGateway: (id: string) => api.del(`/licensing/admin/payment-gateways/${id}`),
  testPaymentGateway: (id: string) => api.post(`/licensing/admin/payment-gateways/${id}/test`),

  smsProviders: () => api.get('/licensing/admin/sms-providers'),
  createSmsProvider: (body: Record<string, unknown>) =>
    api.post('/licensing/admin/sms-providers', body),
  updateSmsProvider: (id: string, body: Record<string, unknown>) =>
    api.put(`/licensing/admin/sms-providers/${id}`, body),
  removeSmsProvider: (id: string) => api.del(`/licensing/admin/sms-providers/${id}`),
  testSmsProvider: (id: string, body: Record<string, unknown>) =>
    api.post(`/licensing/admin/sms-providers/${id}/test`, body),

  paymentTransactions: (query?: RequestOptions['query']) =>
    api.get('/licensing/admin/payment-transactions', query),
};

/* ── سازمان و کاربران ───────────────────────────────── */
export const orgsApi = {
  /* ⚠️ فهرست سازمان‌ها زیر «/admin/orgs» است، نه «/orgs» — دومی روی
     سرور وجود ندارد و ۴۰۴ می‌دهد. با openapi.json سنجیده شد. */
  list: (query?: RequestOptions['query']) => api.get('/admin/orgs', query),
  orgActivity: (id: string) => api.get(`/admin/org/${id}/activity`),
};

export interface ServerTerms {
  version: string; title: string | null; sections: { title: string; body: string }[] | null;
  requires_reaccept: boolean; updated_at: string | null; source: 'cms' | 'default';
}

export const siteApi = {
  content: () => api.get('/site/content', undefined, { anonymous: true }),
  /** نسخه و متن جاری قوانین از CMS سرور — مرجع ثبت‌نام و پذیرش دوباره (نه seed فرانت) */
  currentTerms: () => api.get<ServerTerms>('/site/terms/current', undefined, { anonymous: true }),
  updateContent: (body: Record<string, unknown>) => api.put('/site/content', body),
};

export const publicApi = {
  stats: () => api.get('/public/stats', undefined, { anonymous: true }),
  rates: () => api.get('/public/rates', undefined, { anonymous: true }),
  plans: () => api.get('/public/plans', undefined, { anonymous: true }),
};

/* ── حریم خصوصی و بازبینی دسترسی ─────────────────────
   SECURITY.md بندهای ۱.۱۳، ۸.۵ و ۸.۶. هیچ‌کدام پشت گاردِ لایسنس
   نیستند: حق دسترسی به دادهٔ شخصی، کنترل امنیتی است نه قابلیت فروختنی. */
export const privacyApi = {
  myExport: () => api.get<Record<string, unknown>>('/privacy/me/export'),
  userExport: (userId: string) => api.get<Record<string, unknown>>(`/privacy/users/${userId}/export`),
  listErasureRequests: (status?: string) => api.get('/privacy/erasure-requests', { status }),
  requestErasure: (body: { reason?: string; userId?: string }) =>
    api.post('/privacy/erasure-requests', body),
  reviewErasure: (id: string, body: { approve: boolean; note?: string }) =>
    api.post(`/privacy/erasure-requests/${id}/review`, body),
  cancelErasure: (id: string) => api.post(`/privacy/erasure-requests/${id}/cancel`),
};

export const accessReviewApi = {
  report: (orgId: string) => api.get(`/orgs/${orgId}/access-review`),
  confirm: (orgId: string, membershipIds?: string[]) =>
    api.post(`/orgs/${orgId}/access-review/confirm`, { membershipIds: membershipIds ?? null }),
  due: () => api.get('/access-review/due'),
};

/* ── پنل امنیتی سوپرادمین ────────────────────────────
   ROADMAP بند ۷: «لاگ‌های امنیتی هست ولی پاسخگویی و قطع و وصل کردن
   نداریم.» این سه مسیر از قبل روی سرور بودند و هیچ رابطی نداشتند —
   یعنی دکمه‌های «تعلیق حساب» و «قفل سازمان» در صفحهٔ امنیت فقط روی
   دادهٔ محلی اثر می‌کردند. */
export const adminApi = {
  auditLogs: (query?: RequestOptions['query']) => api.get('/admin/audit-logs', query),
  /** ⚠️ `reason` را در *کوئری* می‌گیرد نه بدنه — امضای سرور همین است. */
  lockdownOrg: (orgId: string, reason: string) =>
    api.post(`/admin/crisis/lockdown-org/${orgId}`, undefined, { query: { reason } }),
  securityStatus: () => api.get('/auth/security-status'),
};
