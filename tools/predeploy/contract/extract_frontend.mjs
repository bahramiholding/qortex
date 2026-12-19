// همهٔ فراخوانی‌های api.get/post/put/patch/del/upload در فرانت → JSON (روش، مسیر، کلیدهای بدنه و query).
//   node extract_frontend.mjs <apps/panel/src> [typescript node_modules]
// مسیر: رشتهٔ ثابت یا template؛ هر ${…} به {} تبدیل می‌شود. بدنه: فقط وقتی object literal است کلیدها خوانده
// می‌شوند (spread یعنی «کلیدهای نامعلوم هم هست»). اگر بدنه یک متغیر محلی با مقدار object literal باشد، همان خوانده می‌شود.
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const SRC = path.resolve(process.argv[2]);
const require = createRequire(path.join(path.resolve(process.argv[3] ?? '/opt/npm-tools/node_modules'), 'x.js'));
const ts = require('typescript');

const files = [];
(function walk(d) {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name);
    if (e.isDirectory()) { if (e.name !== 'node_modules' && e.name !== 'generated') walk(p); }
    else if (/\.(ts|tsx)$/.test(e.name)) files.push(p);
  }
})(SRC);

const METHODS = { get: 'GET', post: 'POST', put: 'PUT', patch: 'PATCH', del: 'DELETE', upload: 'POST' };
const out = [];

/** همهٔ شکل‌های ممکن مسیر (حداکثر ۸): شاخه‌های ?: و متغیرِ محلی هم باز می‌شوند؛ بقیهٔ ${…} می‌شود {} */
function pathOf(node, sf, depth = 0) {
  if (!node || depth > 4) return null;
  if (ts.isParenthesizedExpression(node)) return pathOf(node.expression, sf, depth + 1);
  if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) return [node.text];
  if (ts.isConditionalExpression(node)) {
    const a = pathOf(node.whenTrue, sf, depth + 1); const b = pathOf(node.whenFalse, sf, depth + 1);
    return a && b ? [...a, ...b].slice(0, 8) : null;
  }
  if (ts.isIdentifier(node)) {
    let init = null;
    (function find(n) {
      if (init) return;
      if (ts.isVariableDeclaration(n) && ts.isIdentifier(n.name) && n.name.text === node.text && n.initializer && n.pos < node.pos) init = n.initializer;
      ts.forEachChild(n, find);
    })(sf);
    return init ? pathOf(init, sf, depth + 1) : null;
  }
  if (ts.isTemplateExpression(node)) {
    let alts = [node.head.text];
    for (const sp of node.templateSpans) {
      const inner = pathOf(sp.expression, sf, depth + 1) ?? ['{}'];
      const next = [];
      for (const x of alts) for (const y of inner) next.push(x + y + sp.literal.text);
      alts = next.slice(0, 8);
    }
    return alts;
  }
  if (ts.isBinaryExpression(node) && node.operatorToken.kind === ts.SyntaxKind.PlusToken) {
    const l = pathOf(node.left, sf, depth + 1) ?? ['{}']; const r = pathOf(node.right, sf, depth + 1) ?? ['{}'];
    return l.flatMap((x) => r.map((y) => x + y)).slice(0, 8);
  }
  return null;
}

function objKeys(node, sf, depth = 0) {
  if (!node || depth > 3) return null;
  if (ts.isParenthesizedExpression(node) || ts.isAsExpression(node) || ts.isSatisfiesExpression?.(node)) return objKeys(node.expression, sf, depth + 1);
  if (ts.isObjectLiteralExpression(node)) {
    const keys = []; let open = false;
    for (const p of node.properties) {
      if (ts.isSpreadAssignment(p)) {
        const inner = objKeys(p.expression, sf, depth + 1);
        if (inner && !inner.open) keys.push(...inner.keys);
        else if (inner) { keys.push(...inner.keys); open = true; }
        else open = true;
        continue;
      }
      const n = p.name;
      if (!n) { open = true; continue; }
      if (ts.isIdentifier(n) || ts.isStringLiteral(n)) keys.push(n.text);
      else open = true;
    }
    return { keys, open };
  }
  if (ts.isConditionalExpression(node)) {
    const a = objKeys(node.whenTrue, sf, depth + 1); const b = objKeys(node.whenFalse, sf, depth + 1);
    if (a && b) return { keys: [...new Set([...a.keys, ...b.keys])], open: a.open || b.open, optional: true };
    return null;
  }
  if (ts.isIdentifier(node)) {
    // نزدیک‌ترین const/let هم‌نام در همین فایل که مقدارش object literal است
    let found = null;
    (function find(n) {
      if (found) return;
      if (ts.isVariableDeclaration(n) && ts.isIdentifier(n.name) && n.name.text === node.text && n.initializer
          && n.pos < node.pos) found = n.initializer;
      ts.forEachChild(n, find);
    })(sf);
    return found ? objKeys(found, sf, depth + 1) : null;
  }
  return null;
}

for (const f of files) {
  const text = fs.readFileSync(f, 'utf8');
  if (!/\bapi\.(get|post|put|patch|del|upload)\s*[<(]/.test(text)) continue;
  const sf = ts.createSourceFile(f, text, ts.ScriptTarget.Latest, true, f.endsWith('x') ? ts.ScriptKind.TSX : ts.ScriptKind.TS);
  (function visit(n) {
    if (ts.isCallExpression(n) && ts.isPropertyAccessExpression(n.expression)
        && ts.isIdentifier(n.expression.expression) && n.expression.expression.text === 'api'
        && METHODS[n.expression.name.text]) {
      const m = n.expression.name.text;
      const args = n.arguments;
      const alts = pathOf(args[0], sf);
      let p = alts ? alts[0] : null;
      let query = null;
      const qsKeys = new Set();
      const paths = (alts ?? []).map((x) => {
        if (!x.includes('?')) return x;
        for (const k of new URLSearchParams(x.split('?')[1].replace(/\{\}/g, 'x')).keys()) qsKeys.add(k);
        return x.split('?')[0];
      });
      if (qsKeys.size) query = { keys: [...qsKeys], open: false };
      if (p) p = paths[0];
      let body = null; let opts = null;
      if (m === 'get') { const q = objKeys(args[1], sf); if (q) query = q; opts = args[2]; }
      else if (m === 'del') opts = args[1];
      else if (m === 'upload') { body = { keys: ['<form>'], open: true }; opts = args[2]; }
      else { body = args[1] ? objKeys(args[1], sf) ?? { keys: [], open: true } : null; opts = args[2]; }
      if (m === 'get' && args[1] && !query) query = { keys: [], open: true };   // query از متغیر
      if (opts && ts.isObjectLiteralExpression(opts)) {
        for (const pr of opts.properties) {
          if (ts.isShorthandPropertyAssignment(pr) && pr.name.text === 'query') query = { keys: [], open: true };
          if (ts.isPropertyAssignment(pr) && pr.name.getText(sf) === 'query') query = objKeys(pr.initializer, sf) ?? { keys: [], open: true };
        }
      } else if (opts && ts.isConditionalExpression(opts)) {
        const q = objKeys(opts.whenTrue, sf);
        if (q && q.keys.includes('query')) {
          const qq = opts.whenTrue.properties.find((x) => x.name?.getText(sf) === 'query');
          query = objKeys(qq.initializer, sf);
        }
      }
      const { line } = sf.getLineAndCharacterOfPosition(n.getStart(sf));
      out.push({ file: path.relative(SRC, f), line: line + 1, method: METHODS[m], path: p, paths: [...new Set(paths)], body, query });
    }
    ts.forEachChild(n, visit);
  })(sf);
}
process.stdout.write(JSON.stringify(out, null, 1));
