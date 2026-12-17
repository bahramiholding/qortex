#!/usr/bin/env node
/* سنجش پوشش ترجمه.
   دو چیز را جدا گزارش می‌کند، چون دو مشکل متفاوت‌اند:
     ۱) رشته‌ای که ترجمه ندارد        → دیکشنری را پر کن
     ۲) رشته‌ای که از t() رد نمی‌شود  → کد را اصلاح کن
   دومی مهم‌تر است: رشته‌ای که ترجمه دارد ولی مستقیم در JSX نوشته شده،
   هرگز انگلیسی نمی‌شود. */
import fs from 'node:fs';
import path from 'node:path';

const ROOT = path.resolve(import.meta.dirname, '..');
const FA = /[\u0600-\u06FF]/;

const files = [];
(function walk(d) {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name);
    if (e.isDirectory()) { if (e.name !== 'generated') walk(p); }
    else if (/\.tsx?$/.test(e.name)) files.push(p);
  }
})(path.join(ROOT, 'src'));

const strip = (s) => s.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|[^:])\/\/.*$/gm, '$1');

/* سه دستهٔ متفاوت، چون سه کار متفاوت لازم دارند:
     wrapped — خودش t() دارد                     → کاری لازم نیست
     kit     — به‌عنوان prop به کیت UI می‌رود      → کیت خودش ترجمه می‌کند
     raw     — متن آزاد داخل JSX                  → باید دستی t() بگیرد */
const wrapped = new Set(), kit = new Map(), raw = new Map();
const KIT_PROPS = /(?:^|\s)(?:label|title|sub|hint|placeholder|aria-label|empty)=["']([^"'\n]{2,80})["']/g;
for (const f of files) {
  const src = strip(fs.readFileSync(f, 'utf8'));
  const rel = path.relative(ROOT, f);
  for (const m of src.matchAll(/\bt\(\s*'([^'\\\n]+)'\s*\)/g)) wrapped.add(m[1]);
  // <T>…</T> هم پوشش‌داده‌شده است — همان کار t() را می‌کند
  for (const m of src.matchAll(/<T>\s*([^<>{}\n]{1,120}?)\s*<\/T>/g)) wrapped.add(m[1].trim());
  for (const m of src.matchAll(KIT_PROPS)) {
    const v = m[1].trim();
    if (FA.test(v) && !kit.has(v)) kit.set(v, rel);
  }
  // متن آزادی که هنوز در <T> پیچیده نشده
  const unwrapped = src.replace(/<T>[\s\S]*?<\/T>/g, '><');
  for (const m of unwrapped.matchAll(/>\s*([^<>{}\n]{2,80}?)\s*</g)) {
    const v = m[1].trim();
    if (FA.test(v) && !kit.has(v) && !raw.has(v)) raw.set(v, rel);
  }
}
const bare = new Map([...kit, ...raw]);

const dict = { ...(await import('../../../packages/i18n/src/generated/i18n-en.ts')).I18N_EN,
               ...(await import('../../../packages/i18n/src/generated/i18n-extra.ts')).I18N_EN_EXTRA };

const bareList = [...bare.keys()];
const untranslated = bareList.filter((s) => !dict[s]);
const translatedButBare = bareList.filter((s) => dict[s]);

const rawList = [...raw.keys()];
const rawUntranslated = rawList.filter((s) => !dict[s]);
const kitList = [...kit.keys()];
const kitUntranslated = kitList.filter((s) => !dict[s]);

console.log('\n── پوشش ترجمه ──');
console.log(`  با t() صریح                ${String(wrapped.size).padStart(4)}`);
console.log(`  از طریق کیت UI (خودکار)    ${String(kitList.length).padStart(4)}  · بدون ترجمه: ${kitUntranslated.length}`);
console.log(`  متن آزاد در JSX            ${String(rawList.length).padStart(4)}  · بدون ترجمه: ${rawUntranslated.length}`);
console.log(`  ─────────────────────────────`);
const covered = wrapped.size + (kitList.length - kitUntranslated.length);
const total = wrapped.size + kitList.length + rawList.length;
console.log(`  پوشش تخمینی                ${((covered / total) * 100).toFixed(0)}%`);

const out = path.join(ROOT, '.i18n-report.json');
fs.writeFileSync(out, JSON.stringify({
  kitUntranslated, rawUntranslated, rawAll: rawList,
  byFile: Object.fromEntries(raw),
}, null, 1));
console.log(`\n  گزارش کامل: ${path.relative(ROOT, out)}`);
if (process.argv.includes('--list')) rawUntranslated.slice(0, 80).forEach((s) => console.log('   · ' + s));
