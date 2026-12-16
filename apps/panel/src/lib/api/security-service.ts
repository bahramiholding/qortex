'use client';
/* پنل امنیتی سوپرادمین — لاگ واقعی سرور و اقدام واقعی روی آن.

   ══ مشکلی که حل می‌کند ══

   صفحهٔ `/app/security` تا امروز روی دادهٔ محلی کار می‌کرد: جدول
   رویدادها از `db.auditLogs` (دادهٔ نمونه) می‌آمد، و دکمه‌های «تعلیق
   حساب» و «قفل سازمان» فقط همان دادهٔ محلی را عوض می‌کردند و یک
   toast سبز نشان می‌دادند. یعنی دقیقاً همان تلهٔ شمارهٔ ۸ در
   `NEXT-SESSION.md`: **فرمی که به سرور وصل نیست، از نبودنش بدتر
   است** — سوپرادمین فکر می‌کرد حسابی را بسته، در حالی که آن حساب
   هنوز باز بود.

   هر سه مسیر از قبل روی سرور بودند:
     GET  /admin/audit-logs               رویدادهای واقعی، با فیلتر شدت
     POST /admin/crisis/lockdown-org/{id} قفل کل سازمان
     POST /user-mgmt/users/{id}/deactivate غیرفعال‌سازی حساب
     GET  /auth/security-status           وضعیت زندهٔ لایه‌های امنیتی

   ══ نکتهٔ کلیدی ══

   ردیفِ لاگِ سرور `user_id` و `org_id` **واقعی** دارد. اقدام روی
   نامِ نمایشی انجام نمی‌شود — نام تکراری و قابل تغییر است، شناسه نه. */

import { ApiError, DATA_MODE } from './client';
import { adminApi, listOf, userMgmtApi } from './endpoints';

export const securityMode: 'api' | 'mock' = DATA_MODE;
export const securityIsLive = securityMode === 'api';

export interface AuditRow {
  id: string;
  action: string;
  severity: string;
  success: boolean;
  userId: string | null;
  userEmail: string | null;
  orgId: string | null;
  resourceType: string | null;
  resourceId: string | null;
  ipAddress: string | null;
  errorMessage: string | null;
  createdAtISO: string | null;
}

export interface SecurityStatus {
  headersEnabled: boolean;
  inputSanitization: boolean;
  rateLimitOnAuth: boolean;
  adaptiveLockout: boolean;
  captchaEnabled: boolean;
  totpAvailable: boolean;
  auditLogging: boolean;
  sensitiveEncryption: boolean;
  httpsEnforced: boolean;
  lockedIdentifiers: number;
  failedLogins24h: number;
}

const str = (v: unknown): string | null => (v == null || v === '' ? null : String(v));

function toRow(l: Record<string, unknown>): AuditRow {
  return {
    id: String(l.id ?? ''),
    action: String(l.action ?? '—'),
    /* شدت روی سرور اصلاح شد (SECURITY.md بند ۳.۴)، ولی رکوردهای
       بسیار قدیمی ممکن است هنوز «AuditSeverity.HIGH» باشند — پس
       اینجا هم پیشوند برداشته می‌شود. */
    severity: String(l.severity ?? 'low').split('.').pop()!.toLowerCase(),
    success: l.success !== false,
    userId: str(l.user_id),
    userEmail: str(l.user_email),
    orgId: str(l.org_id),
    resourceType: str(l.resource_type),
    resourceId: str(l.resource_id),
    ipAddress: str(l.ip_address),
    errorMessage: str(l.error_message),
    createdAtISO: str(l.created_at),
  };
}

/** رویدادهای واقعی سرور. `severity` خالی یعنی همه. */
export async function serverAuditLogs(
  severity?: string, page = 1, pageSize = 50,
): Promise<{ items: AuditRow[]; total: number }> {
  if (!securityIsLive) return { items: [], total: 0 };
  const res = (await adminApi.auditLogs({
    severity: severity || undefined, page, page_size: pageSize,
  })) as Record<string, unknown>;
  return {
    items: listOf<Record<string, unknown>>(res).map(toRow),
    total: Number(res.total ?? 0),
  };
}

export async function serverSecurityStatus(): Promise<SecurityStatus | null> {
  if (!securityIsLive) return null;
  const s = (await adminApi.securityStatus()) as Record<string, unknown>;
  return {
    headersEnabled: s.headers_enabled === true,
    inputSanitization: s.input_sanitization === true,
    rateLimitOnAuth: s.rate_limit_on_auth === true,
    adaptiveLockout: s.adaptive_lockout === true,
    captchaEnabled: s.captcha_enabled === true,
    totpAvailable: s.totp_available === true,
    auditLogging: s.audit_logging === true,
    sensitiveEncryption: s.sensitive_encryption === true,
    httpsEnforced: s.https_enforced === true,
    lockedIdentifiers: Number(s.locked_identifiers ?? 0),
    failedLogins24h: Number(s.failed_logins_24h ?? 0),
  };
}

/** غیرفعال‌سازی کامل حساب — نشست‌های فعالش هم بلافاصله می‌میرند. */
export async function deactivateUser(userId: string): Promise<void> {
  await userMgmtApi.deactivate(userId);
}

/** قفل بحرانی سازمان — همهٔ کاربران فعالش یک‌جا غیرفعال می‌شوند. */
export async function lockdownOrg(orgId: string, reason: string): Promise<number> {
  const res = (await adminApi.lockdownOrg(orgId, reason)) as Record<string, unknown>;
  const ids = Array.isArray(res.locked_user_ids) ? res.locked_user_ids : [];
  return ids.length;
}

export function securityError(e: unknown, fallback: string): string {
  return e instanceof ApiError ? e.message : fallback;
}
