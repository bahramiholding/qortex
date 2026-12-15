// فهرست همهٔ page.tsxهای app/ → src/routes.gen.tsx (الگو، ماژول، لایه‌ها)
import fs from 'node:fs'; import path from 'node:path';
export function genRoutes(SRC, outFile) {
  const APP = path.join(SRC, 'app');
  const pages = [];
  (function walk(d) { for (const e of fs.readdirSync(d, { withFileTypes: true })) { const p = path.join(d, e.name);
    if (e.isDirectory()) walk(p); else if (e.name === 'page.tsx') pages.push(p); } })(APP);
  const lines = [], defs = [];
  pages.sort().forEach((p, i) => {
    const rel = path.relative(APP, path.dirname(p)).split(path.sep).filter((s) => !/^\(.*\)$/.test(s));
    const pattern = '/' + rel.join('/');
    lines.push(`import P${i} from '@/app/${path.relative(APP, p).replace(/\.tsx$/, '')}';`);
    defs.push(`  { pattern: ${JSON.stringify(pattern === '/' ? '/' : pattern)}, C: P${i}, group: ${JSON.stringify(path.relative(APP, p).split(path.sep)[0])} },`);
  });
  fs.writeFileSync(outFile, `/* تولیدشده با gen-routes.mjs */\n${lines.join('\n')}\nexport const ROUTES = [\n${defs.join('\n')}\n];\n`);
  return pages.length;
}
