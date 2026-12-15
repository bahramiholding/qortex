/* codegen — تولید ماژول‌های TypeScript از «منبع واحد حقیقت».
   قانون CLAUDE.md بخش ۳.۲: هیچ نگاشت دستی ننویس. هرچه از دمو یا
   qortex_schema.py می‌آید، اینجا تولید می‌شود نه با دست بازنویسی. */
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';

/* ورودی‌ها را tools/extract-sources.cjs از منبع واقعی می‌سازد.
   قبلاً اینجا یک مسیر مطلقِ محیط ساخت بود که روی هیچ ماشین دیگری وجود
   نداشت — یعنی این اسکریپت عملاً اجراناپذیر بود. */
const EX = process.env.QORTEX_EXTRACT_DIR ?? path.resolve('.codegen-cache');
if (!fs.existsSync(`${EX}/demo-constants.json`)) {
  console.error('✗ ورودی codegen نیست. اول این را بزنید:  node ../tools/extract-sources.cjs');
  process.exit(1);
}
const OUT = path.resolve('src/lib/generated');
fs.mkdirSync(OUT, { recursive: true });

/* استخراج را خودمان می‌زنیم و به کش موجود اعتماد نمی‌کنیم.

   قبلاً codegen فقط JSONهای .codegen-cache را می‌خواند. اگر منبع
   (qortex_schema.py یا app.js) عوض می‌شد ولی extract-sources دوباره
   اجرا نمی‌شد، codegen بی‌صدا خروجی *قدیمی* را بازتولید می‌کرد و
   به‌نظر می‌آمد تغییرت اثر نکرده. یک بار دقیقاً همین شد.
   با QORTEX_EXTRACT_DIR می‌توان دور زد (برای CIهایی که خودشان
   استخراج را جدا اجرا می‌کنند). */
if (!process.env.QORTEX_EXTRACT_DIR) {
  const extractor = path.resolve('..', 'tools', 'extract-sources.cjs');
  if (fs.existsSync(extractor)) {
    execFileSync(process.execPath, [extractor], { stdio: 'inherit' });
  } else {
    console.warn('⚠ tools/extract-sources.cjs پیدا نشد — از کش موجود استفاده می‌شود');
  }
}

const demo = JSON.parse(fs.readFileSync(`${EX}/demo-constants.json`, 'utf8'));
const wiz = JSON.parse(fs.readFileSync(`${EX}/wizard-schema.json`, 'utf8'));

const banner = (src) => `// ⚠️ فایل تولیدشده — دستی ویرایش نکنید.
// منبع: ${src}
// بازتولید: node scripts/codegen.mjs
/* eslint-disable */
`;
const J = (v) => JSON.stringify(v, null, 2);
const w = (file, body) => { fs.writeFileSync(path.join(OUT, file), body); return body.length; };
const sizes = {};

/* ── ۱. قابلیت‌ها و ناوبری ─────────────────────────────── */
sizes['features.ts'] = w('features.ts', banner('app.js › ORG_FEATURES / NAV / ROLE_LABEL') + `
export type Role = ${demo.VALID_ROLES.map((r) => `'${r}'`).join(' | ')};
export type OrgRole = ${demo.ORG_ROLES.map((r) => `'${r}'`).join(' | ')};

export interface Feature {
  key: string; hash: string; label: string; icon: string;
  baseline: Role[]; grantable: boolean; grantableTo?: Role[]; note?: string;
}
export interface NavItem { hash: string; label: string; icon: string }

export const ROLES: Role[] = ${J(demo.VALID_ROLES)};
export const ORG_ROLES: OrgRole[] = ${J(demo.ORG_ROLES)};
export const ROLE_LABEL: Record<Role, string> = ${J(demo.ROLE_LABEL)};
export const ROLE_PANEL: Record<Role, 'license' | 'admin'> = ${J(demo.ROLE_PANEL)};
export const ORG_FEATURES: Feature[] = ${J(demo.ORG_FEATURES)};
export const SUPERADMIN_NAV: NavItem[] = ${J(demo.NAV.license)};
export const ORG_NAV_ORDER: string[] = ${J(demo.ORG_NAV_ORDER)};
`);

/* ── ۲. دیکشنری انگلیسی ───────────────────────────────── */
sizes['i18n-en.ts'] = w('i18n-en.ts', banner('app.js › I18N_EN') + `
/** کلیدها فارسی‌اند (تصمیم ۳.۸). نبودِ کلید یعنی «همان فارسی برگردان». */
export const I18N_EN: Record<string, string> = ${J(demo.I18N_EN)};
export const I18N_EN_COUNT = ${Object.keys(demo.I18N_EN).length};
`);

/* ── ۳. آیکون‌ها ──────────────────────────────────────── */
sizes['icon-paths.ts'] = w('icon-paths.ts', banner('app.js › ICON_PATHS') + `
export const ICON_PATHS: Record<string, string> = ${J(demo.ICON_PATHS)};
export type IconName = keyof typeof ICON_PATHS;
`);

/* ── ۴. اسکیمای ویزارد (از qortex_schema.py) ──────────── */
const stepMeta = demo.WIZ_STEPS;
const sheetByStep = Object.fromEntries(wiz.sheets.map((s) => [s.step, s]));
const steps = stepMeta.map((s) => {
  const sheet = sheetByStep[s.key];
  return {
    key: s.key, label: s.label, icon: s.icon,
    sheetId: sheet ? sheet.id : null,
    title: sheet ? sheet.title : s.label,
    desc: sheet ? sheet.desc || '' : '',
    blocks: sheet ? sheet.blocks : [],
  };
});
const nField = steps.reduce((a, s) => a + s.blocks.filter((b) => b.kind === 'field').length, 0);
const nTable = steps.reduce((a, s) => a + s.blocks.filter((b) => b.kind === 'table').length, 0);

sizes['wizard-schema.ts'] = w('wizard-schema.ts', banner('excel/generator/qortex_schema.py › SHEETS + app.js › WIZ_STEPS') + `
export type FieldType = 'text' | 'number' | 'percent' | 'area' | 'bool' | 'date';

/** گزینهٔ فهرست — یا رشتهٔ ساده (مقدار = برچسب)، یا جفت مقدار/برچسب.
    شکل دوم لازم شد چون مقدارهای ذخیره‌شده انگلیسی‌اند («lean»، «bmc»)
    و کاربر فارسی نباید آن‌ها را ببیند. */
export type WizOpt = string | { value: string; label: string };

/** نمایش مشروط بلوک — بلوک فقط وقتی دیده می‌شود که فیلدِ نام‌برده
    برابر این مقدار باشد. مرحلهٔ «بوم» بدون این، هر دو بوم را همزمان
    نشان می‌داد و از کاربر برای هر دو داده می‌خواست. */
export interface WizShowIf { key: string; equals: string }

export interface WizField  { kind: 'field'; key: string; label: string; type: FieldType; hint?: string; opts?: WizOpt[] | null; showIf?: WizShowIf }
export interface WizSection{ kind: 'section'; title: string; showIf?: WizShowIf }
export interface WizNote   { kind: 'note'; text: string; showIf?: WizShowIf }
export interface WizColumn { key: string; label: string; type: FieldType; hint?: string; opts?: WizOpt[] | null }
export interface WizTable  { kind: 'table'; path: string; title: string; cols: WizColumn[]; rows: number; hint?: string; showIf?: WizShowIf }
export type WizBlock = WizField | WizSection | WizNote | WizTable;

export interface WizStep {
  key: string; label: string; icon: string;
  sheetId: string | null; title: string; desc: string; blocks: WizBlock[];
}

/** ${steps.length} مرحله · ${nField} فیلد · ${nTable} جدول — دقیقاً منطبق بر قالب اکسل */
export const WIZ_STEPS: WizStep[] = ${J(steps)};

export const WIZ_STEP_KEYS = WIZ_STEPS.map((s) => s.key);
export const WIZ_FIELD_COUNT = ${nField};
export const WIZ_TABLE_COUNT = ${nTable};
export const PROJECT_TYPES = ${J(demo.PROJECT_TYPES)} as const;
export const CURRENCY_UNITS = ${J(demo.CURRENCY_UNITS)} as const;
export type CurrencyUnit = keyof typeof CURRENCY_UNITS;
`);

/* ── ۵. دادهٔ اولیهٔ دمو ───────────────────────────────── */
const seed = demo.SEED;
delete seed.auth; delete seed.route;
/* بررسی امنیتی v1.5.2 (بند ۲): رمز حساب‌های نمایشی به‌صورت متن ساده در بستهٔ JS کنسول می‌رفت —
   حتی در حالت سرور. فقط چکیدهٔ SHA-256 نوشته می‌شود (lib/sha256.ts › demoPasswordMatches). */
for (const u of seed.users ?? []) {
  if (typeof u.password === 'string') { u.passwordHash = createHash('sha256').update(u.password).digest('hex'); delete u.password; }
}
sizes['seed.ts'] = w('seed.ts', banner('app.js › seedState()') + `
/** دادهٔ نمونهٔ کامل — سوخت بک‌اند شبیه‌سازی‌شده. ساختار = پاسخ API واقعی. */
export const SEED = ${J(seed)} as const;
export type Seed = typeof SEED;
export const SCHEMA_VERSION = ${demo.SCHEMA_VERSION};
export const DEMO_SOURCE_VERSION = '${demo.FRONTEND_VERSION}';
`);

/* ── ۶. ثابت‌های پراکنده ─────────────────────────────── */
const extra = {
  TENANT_MODES: demo.TENANT_MODES, DEPLOY_MODES: demo.DEPLOY_MODES,
  STAGE_MODES: demo.STAGE_MODES, VALIDATION_CHECKS: demo.VALIDATION_CHECKS,
};
sizes['constants.ts'] = w('constants.ts', banner('app.js › TENANT_MODES / DEPLOY_MODES / STAGE_MODES / VALIDATION_CHECKS') + `
export const TENANT_MODES = ${J(extra.TENANT_MODES)} as const;
export const DEPLOY_MODES = ${J(extra.DEPLOY_MODES)} as const;
export const STAGE_MODES = ${J(extra.STAGE_MODES)} as const;
export const VALIDATION_CHECKS = ${J(extra.VALIDATION_CHECKS)} as const;
`);

sizes['index.ts'] = w('index.ts', banner('codegen') + `
export * from './features';
export * from './i18n-en';
export * from './icon-paths';
export * from './wizard-schema';
export * from './seed';
export * from './constants';
`);

console.log('generated →');
for (const [f, n] of Object.entries(sizes)) console.log(`  ${f.padEnd(20)} ${(n / 1024).toFixed(1)} KB`);
console.log(`\nwizard: ${steps.length} steps · ${nField} fields · ${nTable} tables`);
console.log(`i18n:   ${Object.keys(demo.I18N_EN).length} EN entries`);
console.log(`rbac:   ${demo.ORG_FEATURES.length} features · ${demo.NAV.license.length} superadmin routes`);
const missing = steps.filter((s) => !s.sheetId && s.key !== 'review').map((s) => s.key);
console.log(missing.length ? `⚠️  steps without excel sheet: ${missing.join(', ')}` : '✓ every data step maps to an excel sheet');
