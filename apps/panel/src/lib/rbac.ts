/* کنترل دسترسی مبتنی بر قابلیت — پورت مستقیم منطق دمو (تصمیم ۳.۴).
   نکتهٔ حیاتی: اعطا روی «کاربر» ثبت می‌شود نه «نقش»، و گارد در هر
   رندر اجرا می‌شود — مخفی‌کردن منو کافی نیست چون مسیر قابل تایپ است. */
import { ORG_FEATURES, ORG_NAV_ORDER, SUPERADMIN_NAV, ROLE_PANEL, type Feature, type NavItem, type Role } from '@/lib/generated/features';
import { isFeatureEnabled, type PlatformToggles } from '@/lib/platform-toggles';

export const FEATURE_BY_KEY: Record<string, Feature> = Object.fromEntries(ORG_FEATURES.map((f) => [f.key, f]));
export const FEATURE_BY_PATH: Record<string, Feature> = Object.fromEntries(ORG_FEATURES.map((f) => [hashToPath(f.hash), f]));

/** مسیرهایی که فقط در منوی سوپرادمین‌اند و هیچ قابلیت سازمانیِ متناظر
    ندارند — یعنی `FEATURE_BY_PATH` برایشان چیزی ندارد.

    ⚠️ این فهرست *مشتق* می‌شود، دستی نوشته نمی‌شود. اگر روزی صفحه‌ای به
    منوی سوپرادمین اضافه شود، خودبه‌خود بسته می‌ماند — نه اینکه کسی
    یادش برود اینجا هم اضافه‌اش کند.

    چرا لازم شد: `canAccessPath` وقتی قابلیتی برای مسیر پیدا نمی‌کرد
    `true` برمی‌گرداند (تا ویزارد و جزئیات طرح آزاد بمانند). ولی هیچ‌کدام
    از صفحه‌های سوپرادمین در `ORG_FEATURES` نیستند، پس همه‌شان از همان
    درِ باز رد می‌شدند: هر کاربرِ واردشده‌ای با تایپ‌کردن نشانی،
    «مدیریت لایسنس‌ها»، «مدیریت کاربران»، «سازمان‌ها» و «کلید قابلیت‌ها»
    را کامل می‌دید. منو درست بود — منو امنیت نیست. */
export const SUPERADMIN_ONLY_PATHS: ReadonlySet<string> = new Set(
  SUPERADMIN_NAV.map((n) => hashToPath(n.hash)).filter((path) => !FEATURE_BY_PATH[path]),
);

/** آیا این مسیر — یا هر زیرمسیرش — فقط مالِ سوپرادمین است؟

    ⚠️ مقایسهٔ دقیق کافی نیست. `/app/orgs` بسته بود ولی
    `/app/orgs/{id}` (صفحهٔ جزئیات سازمان) در فهرست نبود، پس از همان
    درِ «مسیر بی‌قابلیت آزاد است» رد می‌شد. هر صفحهٔ جزئیاتی که زیر یک
    مسیر سوپرادمینی ساخته شود همین مشکل را داشت. با پیشوند، زیرمسیر
    هم خودبه‌خود بسته می‌ماند. */
export function isSuperadminOnlyPath(pathname: string): boolean {
  const base = normalize(pathname);
  for (const p of SUPERADMIN_ONLY_PATHS) {
    if (base === p || base.startsWith(`${p}/`)) return true;
  }
  return false;
}

/** '#/team-tools' → '/app/team-tools' — مسیرهای دمو به مسیر Next */
export function hashToPath(hash: string): string {
  return `/app${hash.replace(/^#/, '')}`;
}

export type Grants = Record<string, string[]>;

export function grantsFor(grants: Grants, userId: string): string[] {
  return grants[userId] ?? [];
}

export function hasFeature(featureKey: string, role: Role, userId: string, grants: Grants, toggles?: PlatformToggles): boolean {
  const f = FEATURE_BY_KEY[featureKey];
  if (!f) return false;
  /* لایهٔ صفرم: کلید سراسری پلتفرم. سوپرادمین مستثناست وگرنه می‌تواند
     در را روی خودش قفل کند و راهی برای بازکردنش نماند. */
  if (role !== 'super_admin' && !isFeatureEnabled(toggles, featureKey)) return false;
  if (f.baseline.includes(role)) return true;
  if (!f.grantable) return false;
  if (!(f.grantableTo ?? []).includes(role)) return false;
  return grantsFor(grants, userId).includes(featureKey);
}

export function myFeatures(role: Role, userId: string, grants: Grants, toggles?: PlatformToggles): Feature[] {
  return ORG_FEATURES.filter((f) => hasFeature(f.key, role, userId, grants, toggles));
}

/** قابلیت‌هایی که مدیر سازمان می‌تواند به این نقش بدهد */
export function grantableFor(role: Role): Feature[] {
  return ORG_FEATURES.filter((f) => f.grantable && (f.grantableTo ?? []).includes(role));
}

/** گارد مسیر.

    ترتیب مهم است: اول پنل سوپرادمین، بعد بستنِ صریحِ صفحه‌های او، و
    تنها بعد از آن قاعدهٔ «مسیر بی‌قابلیت آزاد است» — که برای ویزارد و
    جزئیات طرح لازم است ولی نباید درِ پشتیِ پنل سوپرادمین شود. */
export function canAccessPath(pathname: string, role: Role, userId: string, grants: Grants, toggles?: PlatformToggles): boolean {
  const base = normalize(pathname);
  if (ROLE_PANEL[role] === 'license') return true; // سوپرادمین منوی خودش را دارد
  if (isSuperadminOnlyPath(base)) return false;
  const f = FEATURE_BY_PATH[base];
  if (!f) return true;
  return hasFeature(f.key, role, userId, grants, toggles);
}

function normalize(p: string): string {
  const clean = p.split('?')[0].replace(/\/+$/, '');
  return clean || '/app';
}

export function featureForPath(pathname: string): Feature | undefined {
  return FEATURE_BY_PATH[normalize(pathname)];
}

export interface ResolvedNav extends NavItem { path: string; key?: string }

/** منوی نهایی بر اساس نقش + اعطاهای همان کاربر */
export function navFor(role: Role, userId: string, grants: Grants, toggles?: PlatformToggles): ResolvedNav[] {
  if (ROLE_PANEL[role] === 'license') {
    return SUPERADMIN_NAV.map((n) => ({ ...n, path: hashToPath(n.hash) }));
  }
  const mine = myFeatures(role, userId, grants, toggles);
  const order = new Map(ORG_NAV_ORDER.map((k, i) => [k, i]));
  return mine
    .slice()
    .sort((a, b) => (order.get(a.key) ?? 999) - (order.get(b.key) ?? 999))
    .map((f) => ({ hash: f.hash, label: f.label, icon: f.icon, path: hashToPath(f.hash), key: f.key }));
}

/** نقش‌هایی که حق ساخت و تغییر طرح دارند — همان قاعدهٔ دمو (`canEdit` در
    pageProposalDetail) و همان `PROPOSAL_EDITOR_ROLES` بک‌اند
    (apps/api/app/routers/proposals.py). ناظر فقط می‌بیند.

    ⚠️ پنهان‌کردن دکمه در فرانت امنیت نیست؛ API خودش ۴۰۳ می‌دهد. این فقط
    نمی‌گذارد ناظر ۲۱ مرحله را پر کند و آخرش با خطا روبه‌رو شود. */
export const PROPOSAL_EDITOR_ROLES: readonly Role[] = ['super_admin', 'org_admin', 'project_manager', 'analyst'];

export function canEditProposals(role: Role | string | null | undefined): boolean {
  return !!role && (PROPOSAL_EDITOR_ROLES as readonly string[]).includes(role);
}

/** حذف طرح — همان قاعدهٔ `DELETE /proposals/{id}` بک‌اند: سازنده یا مدیر سازمان. */
export function canDeleteProposal(role: Role | string | null | undefined, userId: string | null | undefined, createdByUserId: string | null | undefined): boolean {
  if (!canEditProposals(role)) return false;
  if (role === 'org_admin' || role === 'super_admin') return true;
  return !!userId && !!createdByUserId && userId === createdByUserId;
}

/** دعوت و لغو ناظر بیرونی — بک‌اند فقط به مدیر سازمان و سوپرادمین اجازه می‌دهد
    (routers/observers.py). */
export function canManageObservers(role: Role | string | null | undefined): boolean {
  return role === 'org_admin' || role === 'super_admin';
}
