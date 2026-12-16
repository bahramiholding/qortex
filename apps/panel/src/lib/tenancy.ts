/* مستأجر (tenant) — نشانی، سلامت، و اعتبارسنجی نام یکتا.

   پورت مستقیم از دمو (`tenantUrl` / `tenantHealth` / `slugIssues` در
   `demo/src/app.js`). چرا اینجا و نه داخل کامپوننت: هر سه منطق‌اند نه
   نمایش، و باید بدون مرورگر آزمون‌پذیر باشند. صفحهٔ استقرار قبلاً
   هیچ‌کدام را نداشت — نه ساخت مستأجر، نه اعتبارسنجی نام، نه وضعیت
   سلامت. */

export type TenantMode = 'path' | 'subdomain' | 'custom_domain';
export type DeployMode = 'saas' | 'dedicated' | 'self_hosted';

export interface Tenant {
  id?: string; orgId?: string; slug?: string; mode?: TenantMode;
  customDomain?: string | null; deployment?: DeployMode;
  dataResidency?: 'shared' | 'isolated'; status?: string;
  sslStatus?: string; certStatus?: string; version?: string | null;
  lastHeartbeatISO?: string | null; createdAtISO?: string;
}

export interface DeploymentLicense {
  tenantId?: string; expiresAtISO?: string; revoked?: boolean; keyPreview?: string;
}

/** نام‌هایی که نباید به مشتری داده شوند — با زیرساخت تداخل می‌کنند. */
export const RESERVED_SLUGS = new Set([
  'www', 'api', 'app', 'admin', 'superadmin', 'mail', 'smtp', 'imap', 'ftp', 'cdn', 'static', 'assets',
  'help', 'support', 'docs', 'status', 'blog', 'login', 'signup', 'dashboard', 'billing', 'payment',
  'account', 'auth', 'oauth', 'sso', 'ns1', 'ns2', 'mx', 'test', 'staging', 'dev', 'demo', 'qortex', 't',
]);

/** همهٔ ایرادهای یک نام یکتا — نه فقط اولی، تا کاربر یک‌بار همه را ببیند. */
export function slugIssues(slug: string, tenants: Tenant[] = [], exceptId?: string): string[] {
  const s = String(slug ?? '').trim().toLowerCase();
  const out: string[] = [];
  if (!/^[a-z0-9-]+$/.test(s)) out.push('فقط حروف انگلیسی کوچک، عدد و خط تیره');
  if (s.length < 3 || s.length > 30) out.push('بین ۳ تا ۳۰ کاراکتر');
  if (/^-|-$/.test(s)) out.push('نباید با خط تیره شروع یا تمام شود');
  if (/--/.test(s)) out.push('دو خط تیرهٔ پشت‌سرهم مجاز نیست');
  if (RESERVED_SLUGS.has(s)) out.push('این نام رزرو شده است');
  if (tenants.some((t) => t.slug === s && t.id !== exceptId)) out.push('این نام قبلاً گرفته شده');
  return out;
}

/** نشانی نهایی مستأجر — همان سه حالتِ دمو. */
export function tenantUrl(t: Tenant, platformDomain: string): string {
  const d = platformDomain || 'example.ir';
  if (t.mode === 'custom_domain' && t.customDomain) return `https://${t.customDomain}`;
  if (t.mode === 'subdomain') return `https://${t.slug ?? ''}.${d}`;
  return `https://app.${d}/t/${t.slug ?? ''}`;
}

/** روزهای مانده تا یک تاریخ ISO — مستقل از `lib/format` تا این فایل
    بدون وابستگی به لایهٔ نمایش آزمون شود. */
function daysLeft(iso: string | null | undefined, today = new Date()): number {
  if (!iso) return 0;
  const t = Date.parse(`${String(iso).slice(0, 10)}T00:00:00Z`);
  if (Number.isNaN(t)) return 0;
  const now = Date.UTC(today.getUTCFullYear(), today.getUTCMonth(), today.getUTCDate());
  return Math.round((t - now) / 86_400_000);
}

export interface Health { label: string; tone: 'success' | 'danger' }

/** سلامت مستأجر. ترتیب بررسی‌ها مهم است: تعلیق بر همه‌چیز مقدم است،
    و «بدون کلید» بر «کلید نزدیک انقضا». */
export function tenantHealth(
  t: Tenant, licenses: DeploymentLicense[] = [], today = new Date(),
): Health {
  if (t.status === 'suspended') return { label: 'تعلیق‌شده', tone: 'danger' };

  const ssl = t.sslStatus ?? t.certStatus;
  if (t.mode === 'custom_domain' && ssl !== 'issued') {
    return { label: 'در انتظار DNS/SSL', tone: 'danger' };
  }

  if (t.deployment === 'self_hosted') {
    const lic = licenses.find((l) => l.tenantId === t.id);
    if (!lic) return { label: 'بدون کلید لایسنس', tone: 'danger' };
    if (lic.revoked) return { label: 'کلید باطل‌شده', tone: 'danger' };
    const d = daysLeft(lic.expiresAtISO, today);
    if (d < 0) return { label: `منقضی (${Math.abs(d)} روز)`, tone: 'danger' };
    if (d <= 30) return { label: `${d} روز تا انقضای کلید`, tone: 'danger' };
    const hb = daysLeft(t.lastHeartbeatISO, today);
    if (hb < -7) return { label: `بدون heartbeat از ${Math.abs(hb)} روز`, tone: 'danger' };
  }

  return { label: 'سالم', tone: 'success' };
}

export const tenantForOrg = (tenants: Tenant[], orgId: string): Tenant | null =>
  tenants.find((t) => t.orgId === orgId) ?? null;

export const licenseForTenant = (licenses: DeploymentLicense[], tenantId: string): DeploymentLicense | null =>
  licenses.find((l) => l.tenantId === tenantId) ?? null;
