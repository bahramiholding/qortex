/* انتخابگرهای داده — تنها جایی که شکلِ رکوردهای بک‌اند تفسیر می‌شود.
   دلیل وجودش: لایسنس با subjectType/subjectId ذخیره می‌شود نه orgId، و
   وضعیتش رشتهٔ فارسی است نه بولین. اگر هر صفحه خودش این را حدس بزند،
   یک تغییر کوچک در بک‌اند چند صفحه را بی‌صدا خالی می‌کند. */

export interface License {
  id: string; licenseNumber?: string; subjectType?: 'organization' | 'user';
  subjectId?: string; subjectName?: string; planId?: string; status?: string;
  isFree?: boolean; pricePaidRial?: number; startsAtISO?: string; expiresAtISO?: string;
  maxProposals?: number; freeProposalBonus?: number; proposalsUsed?: number; maxUsers?: number;
  /* قابلیت‌های خریداری‌شدهٔ افزون بر پلن — entitlements.ts می‌نویسدش و
     licenseAllowsFeature() می‌خواندش. در دمو هم همین کلید است. */
  extraFeatures?: string[];
}

export const licenseOrgId = (l: License): string | null =>
  (l.subjectType === 'organization' ? l.subjectId ?? null : null);

export const isLicenseActive = (l: License): boolean =>
  l.status === undefined ? true : ['فعال', 'active'].includes(l.status);

export const licenseTotalProposals = (l: License): number =>
  (l.maxProposals ?? 0) + (l.freeProposalBonus ?? 0);

export const licenseRemaining = (l: License): number =>
  Math.max(0, licenseTotalProposals(l) - (l.proposalsUsed ?? 0));

export const licenseForOrg = (licenses: License[] | undefined, orgId: string | null): License | undefined =>
  (licenses ?? []).find((l) => licenseOrgId(l) === orgId && isLicenseActive(l))
  ?? (licenses ?? []).find((l) => licenseOrgId(l) === orgId);

export const licenseSubjectName = (l: License, orgs: { id: string; name: string }[], users: { id: string; name: string }[]): string =>
  l.subjectName
  ?? (l.subjectType === 'organization' ? orgs.find((o) => o.id === l.subjectId)?.name : users.find((u) => u.id === l.subjectId)?.name)
  ?? l.subjectId
  ?? '—';

/** درآمد ثبت‌شده — تراکنش موفق در هر دو نگارشِ وضعیت */
export const isTxnSuccessful = (t: { status?: string }): boolean =>
  ['success', 'موفق', 'paid'].includes(t.status ?? '');

/* ── قوانین و مقررات ────────────────────────────────────────
   معادل currentTerms/hasAcceptedCurrentTerms در دمو (app.js).
   لینک قوانین در پایین منو نشان می‌دهد کاربر نسخهٔ جاری را امضا
   کرده یا نه — و همان نشانِ «امضا نشده» را می‌سازد. */

export interface TermsDoc { id?: string; version?: string; isCurrent?: boolean; requiresReaccept?: boolean }
export interface TermsAcceptance { userId?: string; version?: string }

/* پرچم نسخهٔ جاری در داده isCurrent است (نه isActive) و آخرین نسخه
   انتهای آرایه است — همان قرارداد currentTerms در دمو. */
export const currentTerms = (terms: TermsDoc[] | undefined): TermsDoc | undefined =>
  (terms ?? []).find((t) => t.isCurrent) ?? (terms ?? [])[(terms ?? []).length - 1];

export const hasAcceptedCurrentTerms = (
  terms: TermsDoc[] | undefined,
  acceptances: TermsAcceptance[] | undefined,
  userId: string | null,
): boolean => {
  const cur = currentTerms(terms);
  // نبودِ سند یا نسخه‌ای که امضای مجدد نمی‌خواهد، بدهی حساب نمی‌شود
  if (!cur || !cur.requiresReaccept) return true;
  return (acceptances ?? []).some((a) => a.userId === userId && a.version === cur.version);
};

/* ── خطوط نظارت و تأیید ─────────────────────────────────
   فیلترِ خط نظارت یک *شیء* است، نه رشته. صفحهٔ خطوط نظارت آن را
   مستقیم داخل JSX می‌گذاشت و React با «Objects are not valid as a
   React child» کل صفحه را می‌انداخت — گزارشِ «خطوط نظارت کار نمی‌کند
   و صفحه بارگذاری نمی‌شود». تفسیرش اینجا انجام می‌شود، یک‌جا. */

export interface PipelineFilter {
  projectTypes?: string[];
  creatorUserIds?: string[];
  minInvest?: string | number;
  maxInvest?: string | number;
}

/** خلاصهٔ خواندنی از فیلتر — همیشه رشته برمی‌گرداند، هرگز شیء */
export function pipelineFilterSummary(
  filter: PipelineFilter | undefined | null,
  opts: { typeLabel?: (key: string) => string; userName?: (id: string) => string } = {},
): string {
  if (!filter || typeof filter !== 'object') return 'بدون فیلتر';
  const parts: string[] = [];

  const types = filter.projectTypes ?? [];
  if (types.length) {
    parts.push(`نوع طرح: ${types.map((k) => opts.typeLabel?.(k) ?? k).join('، ')}`);
  }

  const creators = filter.creatorUserIds ?? [];
  if (creators.length) {
    parts.push(`ثبت‌کننده: ${creators.map((id) => opts.userName?.(id) ?? id).join('، ')}`);
  }

  // رشتهٔ خالی یعنی «تعیین‌نشده»، نه صفر
  const hasMin = filter.minInvest !== '' && filter.minInvest != null;
  const hasMax = filter.maxInvest !== '' && filter.maxInvest != null;
  if (hasMin && hasMax) parts.push(`سرمایه: ${filter.minInvest} تا ${filter.maxInvest}`);
  else if (hasMin) parts.push(`سرمایه از ${filter.minInvest}`);
  else if (hasMax) parts.push(`سرمایه تا ${filter.maxInvest}`);

  return parts.length ? parts.join(' · ') : 'بدون فیلتر';
}

/** بازبین‌های یک مرحله — داده reviewerUserIds دارد، فرم ساخت reviewers */
export const stageReviewerIds = (stage: { reviewerUserIds?: string[]; reviewers?: string[] }): string[] =>
  stage.reviewerUserIds ?? stage.reviewers ?? [];

/* ── مجوز دسترسی API ────────────────────────────────────
   رکورد واقعی نه id دارد نه scopes نه isActive: کلید طبیعی‌اش orgId
   است (هر سازمان یک مجوز) و پرچمش enabled. صفحه دنبال id/isActive
   می‌گشت، پس کلید React برابر undefined می‌شد و سوییچ روی فیلدی
   می‌نوشت که هیچ‌جا خوانده نمی‌شد — یعنی فعال/غیرفعال بی‌اثر بود. */

export interface ApiGrant {
  orgId?: string; enabled?: boolean; isActive?: boolean;
  scopes?: string[]; rateLimitPerMin?: number; maxKeys?: number;
  billing?: string; monthlyFeeRial?: number;
  grantedAtISO?: string; expiresAtISO?: string; note?: string;
}

/** شناسهٔ پایدار برای کلید React و به‌روزرسانی */
export const apiGrantId = (g: ApiGrant): string => g.orgId ?? 'unknown';

/** هر دو نگارش پرچم را می‌فهمد؛ نبودنش یعنی فعال */
export const isApiGrantActive = (g: ApiGrant): boolean =>
  (g.enabled ?? g.isActive ?? true) !== false;

/** محدودهٔ دسترسی — از scopes صریح، وگرنه از سقف کلید و نرخ استنتاج می‌شود */
export const apiGrantScopes = (g: ApiGrant): string[] =>
  g.scopes?.length ? g.scopes : ['proposals:read'];

/* ── قوانین اعتبارسنجی ──────────────────────────────────
   بازنویسی سازمانی با **کد** قانون کلید می‌خورد، نه با شناسه‌اش، و
   شکلش `{ severity?, disabled? }` است — نه `{ isActive }`.

   صفحهٔ قوانین این را اشتباه می‌خواند (`overrides[rule.id]?.isActive`)،
   پس بازنویسیِ موجود در دادهٔ اولیه
   (`o1: { 'summary.minWords': { disabled: true } }`) هیچ‌وقت دیده
   نمی‌شد و «شدت مؤثر» همیشه شدتِ سراسری را نشان می‌داد. تفسیر شکل
   رکورد فقط همین‌جا انجام می‌شود — مثل بقیهٔ این فایل. */

export interface ValidationRule {
  id?: string; code?: string; label?: string; field?: string; check?: string;
  param?: unknown; rowKey?: string; severity?: string; hint?: string;
  step?: number; isActive?: boolean;
}
export interface RuleOverride { severity?: string; disabled?: boolean }
export type OrgOverrides = Record<string, Record<string, RuleOverride>>;

export const ruleOverrideFor = (
  overrides: OrgOverrides | undefined, orgId: string | null, rule: ValidationRule,
): RuleOverride | undefined => overrides?.[orgId ?? '']?.[rule.code ?? ''];

/** قانون با بازنویسی سازمانی اعمال‌شده — معادل `effectiveRule` در دمو. */
export function effectiveRule(
  rule: ValidationRule, overrides: OrgOverrides | undefined, orgId: string | null,
): ValidationRule & { overridden: boolean } {
  const ov = ruleOverrideFor(overrides, orgId, rule);
  if (!ov) return { ...rule, overridden: false };
  return {
    ...rule,
    severity: ov.severity || rule.severity,
    isActive: ov.disabled ? false : rule.isActive,
    overridden: true,
  };
}

/** پارامتر قانون به متن — عدد، بازه یا هیچ. */
export const ruleParamText = (param: unknown): string | null => {
  if (param == null || param === '') return null;
  if (Array.isArray(param)) return param.join('–');
  if (typeof param === 'object') {
    const o = param as { min?: number; max?: number };
    if (o.min != null || o.max != null) return `${o.min ?? ''}–${o.max ?? ''}`;
  }
  return String(param);
};


/* ── پل هویت سازمان ─────────────────────────────────────
   همان تلهٔ ۲۶، یک لایه بالاتر: فهرست سازمان‌ها حالا از سرور می‌آید و
   شناسه‌اش UUID است، ولی رکوردهای کاری (مجوز API، مستأجر، لایسنس)
   هنوز محلی‌اند و با شناسهٔ محلی «o1» کلید خورده‌اند.

   بدون پل، رکوردِ موجود یتیم می‌شود: مجوز API شرکت ارمیس هست ولی چون
   کلیدش «o1» است و ردیف جدول UUID دارد، «بدون حق اتصال» نشان داده
   می‌شود. تطبیق با **نام** انجام می‌شود چون تنها چیزی است که در هر دو
   سمت یکی است.

   این یک وصلهٔ گذراست — وقتی مجوزها و مستأجرها هم به سرور منتقل شوند
   حذف می‌شود. */
export function orgLocalTwin(
  serverOrgId: string,
  serverOrgs: { id: string; name: string }[],
  localOrgs: { id: string; name?: string }[],
): string {
  const name = serverOrgs.find((o) => o.id === serverOrgId)?.name;
  if (!name) return serverOrgId;
  return localOrgs.find((o) => o.name === name)?.id ?? serverOrgId;
}

/** همهٔ شناسه‌هایی که ممکن است یک رکورد با آن‌ها کلید خورده باشد. */
export function orgIdCandidates(
  serverOrgId: string,
  serverOrgs: { id: string; name: string }[],
  localOrgs: { id: string; name?: string }[],
): string[] {
  const twin = orgLocalTwin(serverOrgId, serverOrgs, localOrgs);
  return twin === serverOrgId ? [serverOrgId] : [serverOrgId, twin];
}

/** پذیرش‌های «قوانین و مقررات» از سرور (حالت api) را بدون تکرار به فهرست محلیِ همان کاربر می‌افزاید
    — lib/api/terms-service.ts. سرور مرجع است؛ این فهرست فقط آینهٔ آن برای hasAcceptedCurrentTerms است. */
export interface ServerTermsAcceptance { version: string; terms_id: string | null; accepted_at: string }
export function mergeAcceptances(
  list: (TermsAcceptance & { termsId?: string | null; atISO?: string; server?: boolean })[] | undefined,
  userId: string,
  rows: ServerTermsAcceptance[],
): (TermsAcceptance & { termsId?: string | null; atISO?: string; server?: boolean })[] {
  const out = [...(list ?? [])];
  for (const r of rows) {
    if (out.some((a) => a.userId === userId && a.version === r.version)) continue;
    out.push({ userId, termsId: r.terms_id, version: r.version, atISO: String(r.accepted_at).slice(0, 10), server: true });
  }
  return out;
}
