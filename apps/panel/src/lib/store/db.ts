'use client';
/* بک‌اند شبیه‌سازی‌شدهٔ مرورگر — همان نقشی که localStorage در دمو داشت،
   ولی پشت یک لایهٔ تایپ‌دار تا وقتی به FastAPI وصل شدیم فقط پیاده‌سازی
   عوض شود نه صداکننده‌ها.

   چرا کل state یک‌جا؟ چون دمو همین است و «مرجع رفتاری» ماست؛ تکه‌تکه
   کردنِ زودهنگام باعث می‌شد ارجاع‌های متقابل (طرح→سازمان→لایسنس) بشکند. */
import { SEED, SCHEMA_VERSION } from '@/lib/generated/seed';

export const LS_KEY = 'qortex_state_v1';

export type DB = Record<string, any>;

function isPlainObj(v: unknown): v is Record<string, unknown> {
  return !!v && typeof v === 'object' && !Array.isArray(v);
}
/** کلیدهای تازهٔ نسخهٔ جدید را به state ذخیره‌شده اضافه می‌کند بدون پاک‌کردن دادهٔ کاربر */
function deepMergeDefaults<T extends DB>(target: T, defaults: DB): T {
  for (const k of Object.keys(defaults)) {
    if (!(k in target)) (target as DB)[k] = structuredClone(defaults[k]);
    else if (isPlainObj((target as DB)[k]) && isPlainObj(defaults[k])) deepMergeDefaults((target as DB)[k], defaults[k] as DB);
  }
  return target;
}

/* ── حالت واقعی (api): هیچ دادهٔ نمونه‌ای از seed بار نمی‌شود (v8.3.1) ──────────────

   seed «سوخت بک‌اند شبیه‌سازی‌شده» است: سازمان، کاربر، طرح، تیکت، اعلان، لایسنس، مستأجر و…
   در حالت api همان state هنوز بار می‌شد و هر صفحه‌ای که از آن می‌خواند، دادهٔ نمونه نشان می‌داد
   (مثلاً «کاربران» حساب admin@qortex.ir و «استقرار و دامنه» شرکت ارمیس و دامنهٔ qortex.ir).
   موجودیت‌های نمونه با همان شناسهٔ seed حذف می‌شوند؛ آنچه کاربر واقعی ساخته (شناسهٔ تازه) می‌ماند.
   تنظیمات و فهرست‌های مرجع (قواعد اعتبارسنجی، قوانین، نرخ افزونه، ظاهر) دست نمی‌خورند. */
const LIVE = process.env.NEXT_PUBLIC_DATA_MODE === 'api';

export const SAMPLE_LISTS = [
  'purchaseRequests', 'orgs', 'users', 'proposals', 'planCategories', 'licensePlans', 'discountCodes', 'licenses',
  'notifications', 'customRoles', 'reviewPipelines', 'tenants', 'deploymentLicenses', 'memberships',
  'orgDepartments', 'referralLinks', 'apiKeys', 'orgActivityLog', 'proposalComments', 'ticketCategories',
  'ticketRoles', 'tickets', 'orgHierarchyLinks', 'proposalObservers', 'trashedProposals', 'backupJobs',
  'billingTransactions', 'auditLogs', 'documents', 'savedReports', 'savedFilters', 'forcedSubmissions',
] as const;
/** نگاشت‌هایی که کلیدشان شناسهٔ کاربر/سازمان/طرحِ نمونه است */
export const SAMPLE_MAPS = [
  'userRoleAssignments', 'featureGrants', 'orgValidationOverrides', 'userProfiles', 'proposalVersions',
  'workflowByProposal', 'userSettings',
] as const;

export function withoutSamples(db: DB): DB {
  const seed = SEED as DB;
  for (const k of SAMPLE_LISTS) {
    const ids = new Set(((seed[k] ?? []) as any[]).map((x) => x?.id).filter(Boolean));
    if (Array.isArray(db[k])) db[k] = db[k].filter((x: any) => !(x && ids.has(x.id)));
  }
  const seedUsers = new Set(((seed.users ?? []) as any[]).map((u) => u.id));
  const seedOrgs = new Set(((seed.orgs ?? []) as any[]).map((o) => o.id));
  if (Array.isArray(db.termsAcceptances)) db.termsAcceptances = db.termsAcceptances.filter((a: any) => !seedUsers.has(a?.userId));
  if (Array.isArray(db.apiAccessGrants)) db.apiAccessGrants = db.apiAccessGrants.filter((g: any) => !seedOrgs.has(g?.orgId));
  for (const k of SAMPLE_MAPS) {
    if (!isPlainObj(db[k])) continue;
    for (const key of Object.keys((seed[k] ?? {}) as DB)) delete db[k][key];
  }
  // دامنهٔ نمونهٔ seed («qortex.ir») جای دامنهٔ واقعی سایت نمی‌نشیند
  if (db.platformDomain === seed.platformDomain && typeof window !== 'undefined') db.platformDomain = window.location.host;
  return db;
}

export function freshState(): DB {
  const s = structuredClone(SEED) as DB;
  return LIVE ? withoutSamples(s) : s;
}

export function loadState(): DB {
  if (typeof window === 'undefined') return freshState();
  try {
    const raw = window.localStorage.getItem(LS_KEY);
    if (!raw) return freshState();
    const parsed = JSON.parse(raw);
    // نسخهٔ ساختاری عوض شده → بی‌صدا به دادهٔ پیش‌فرض برگرد (مثل دمو)
    if (!parsed || parsed.schemaVersion !== SCHEMA_VERSION) return freshState();
    const merged = deepMergeDefaults(parsed, SEED as DB);
    // پس از ادغام: deepMergeDefaults کلیدهای نمونهٔ نگاشت‌ها را دوباره می‌افزود
    return LIVE ? withoutSamples(merged) : merged;
  } catch {
    return freshState();
  }
}

export function saveState(s: DB): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(LS_KEY, JSON.stringify(s));
  } catch (e) {
    // سقف ~۵MB مرورگر — معمولاً به‌خاطر فایل‌های base64 سایت
    console.warn('[qortex] ذخیرهٔ وضعیت ناموفق بود (احتمالاً سقف localStorage):', e);
  }
}

export function resetState(): DB {
  if (typeof window !== 'undefined') window.localStorage.removeItem(LS_KEY);
  return freshState();
}

/** خروجی JSON کامل — برای پشتیبان‌گیری و انتقال به بک‌اند واقعی */
export function exportState(s: DB): string {
  return JSON.stringify({ exportedAt: new Date().toISOString(), schemaVersion: SCHEMA_VERSION, state: s }, null, 2);
}
export function importState(json: string): DB {
  const parsed = JSON.parse(json);
  const s = parsed.state ?? parsed;
  const merged = deepMergeDefaults(s, SEED as DB);
  return LIVE ? withoutSamples(merged) : merged;
}
