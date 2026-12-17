// متن‌های فارسیِ قابل‌نمایش در چند فایل فرانت (با پارسر TypeScript؛ توضیح‌ها خوانده نمی‌شوند) و ترجمهٔ هرکدام
// با واژه‌نامهٔ واقعی فرانت (همان ترکیب ensureEnCatalog در lib/i18n/index.tsx) → JSON [{file,line,fa,en}]
//   tsx tools/predeploy/i18n_fe_check.mts <ریشهٔ frontend> <فایل۱> <فایل۲> …
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { buildCatalog, translateWith } from '../../packages/i18n/src/engine';   // phase 5: shared package
import { I18N_EN } from '../../packages/i18n/src/generated/i18n-en';
import { I18N_EN_EXTRA } from '../../packages/i18n/src/generated/i18n-extra';
import { I18N_EN_BUDGET } from '../../packages/i18n/src/budget-i18n-en';
import { I18N_CATALOG } from '../../packages/i18n/src/catalog';

const require = createRequire(path.join(path.resolve(process.env.QX_TS_NM ?? '/opt/npm-tools/node_modules'), 'x.js'));
const ts = require('typescript');
const FA = /[؀-ۿ]/;
const cat = buildCatalog({ ...I18N_EN, ...I18N_EN_EXTRA, ...I18N_EN_BUDGET, ...I18N_CATALOG });
const [root, ...files] = process.argv.slice(2);
const out: { file: string; line: number; fa: string; en: string }[] = [];

for (const rel of files) {
  const f = path.join(root, rel);
  const sf = ts.createSourceFile(f, fs.readFileSync(f, 'utf8'), ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const add = (n: any, s: string) => {
    s = s.replace(/\s+/g, ' ').trim();
    if (!s || !FA.test(s)) return;
    out.push({ file: rel, line: sf.getLineAndCharacterOfPosition(n.getStart(sf)).line + 1, fa: s, en: translateWith(cat, s) });
  };
  (function visit(n: any) {
    if (ts.isImportDeclaration(n)) return;
    if (ts.isStringLiteral(n) || ts.isNoSubstitutionTemplateLiteral(n)) {
      // کلید شیء، data-testid و مقایسه‌ها متن نمایشی نیستند؛ ولی متن‌های فارسی همه سنجیده می‌شوند
      add(n, n.text);
    } else if (ts.isTemplateExpression(n)) {
      add(n, n.head.text + n.templateSpans.map((s: any) => '۵' + s.literal.text).join(''));
      return n.templateSpans.forEach((s: any) => visit(s.expression));
    } else if (ts.isJsxText(n)) {
      add(n, n.text);
    }
    ts.forEachChild(n, visit);
  })(sf);
}
process.stdout.write(JSON.stringify(out));
