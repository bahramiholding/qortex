#!/usr/bin/env node
/* پیش‌نمایش تک‌فایلی ماژول بودجه — از *همان* کد صفحه‌های Next.js.

   چه می‌کند: فایل‌های واقعی (کیت UI، صفحه‌های app/budget/*، سرویس بودجه در حالت
   mock، i18n، قالب‌بندی) را با TypeScript به JS ترجمه و در یک HTML کنار هم
   می‌گذارد. فقط Next.js (مسیریاب، Link) و store سراسری با shims.tsx جایگزین
   می‌شوند. استایل همان globals.css است که Tailwind play-CDN پردازشش می‌کند.

   کاربرد: نمایش ماژول بدون npm install و سرور — برای بازبینی طراحی و رفتار.
   اجرا:   node scripts/budget-preview/build.mjs  [خروجی.html]
   پیش‌نیاز: typescript (devDependency پروژه؛ یا مسیرش در TS_PATH).
   اختیاری:
     TAILWIND_BIN=<tailwindcss>   CSS از پیش کامپایل می‌شود (بدون play-CDN؛ کوچک‌تر و پایدارتر)
     DATA_MODE=api                به‌جای fixture، ورود واقعی و API از همان مبدأ (/api/v1) — برای آزمون سرتاسری
                                  با هسته و میکروسرویس پشت درگاه (tools/e2e/gateway.py یا Caddy)
     LOCAL_REACT=<dir>            به‌جای CDN، React از نسخهٔ CJS محلی (برای آزمون آفلاین با Playwright)
                                  ساختار: <dir>/react/cjs/react.production.js و react-dom/cjs/… و scheduler/cjs/… */
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '../..');
const SRC = path.join(ROOT, 'src');
const OUT = path.resolve(process.argv[2] ?? path.join(ROOT, 'budget-preview.html'));
const require = createRequire(import.meta.url);
const ts = (() => {
  for (const p of [process.env.TS_PATH, 'typescript', '/opt/node22/lib/node_modules/typescript'].filter(Boolean)) {
    try { return require(p); } catch { /* بعدی */ }
  }
  throw new Error('typescript پیدا نشد — npm ci یا TS_PATH');
})();

const ENV = JSON.stringify({ NEXT_PUBLIC_DATA_MODE: process.env.DATA_MODE === 'api' ? 'api' : 'mock', NEXT_PUBLIC_API_BASE: '/api/v1', NODE_ENV: 'production' });
const EXTERNAL = { react: 'window.React', 'react-dom': 'window.ReactDOM' };
const SHIM = path.join(HERE, 'shims.tsx');
const ALIAS = {
  'next/link': { file: SHIM, expr: (m) => `{ __esModule: true, default: ${m}.Link }` },
  'next/navigation': { file: SHIM, expr: (m) => `${m}.navigation` },
  '@/lib/store/app-store': { file: SHIM, expr: (m) => `${m}` },
};

function resolveFile(spec, fromFile) {
  const base = spec.startsWith('@/') ? path.join(SRC, spec.slice(2)) : path.resolve(path.dirname(fromFile), spec);
  for (const cand of [base, `${base}.ts`, `${base}.tsx`, path.join(base, 'index.ts'), path.join(base, 'index.tsx')]) {
    if (fs.existsSync(cand) && fs.statSync(cand).isFile()) return cand;
  }
  throw new Error(`حل نشد: ${spec} از ${path.relative(ROOT, fromFile)}`);
}

const modules = new Map();   // file → { id, code }
let counter = 0;
function add(file) {
  if (modules.has(file)) return modules.get(file).id;
  const id = counter++;
  const rec = { id, code: '' };
  modules.set(file, rec);
  const src = fs.readFileSync(file, 'utf8');
  const out = ts.transpileModule(src, {
    fileName: file,
    compilerOptions: {
      module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, esModuleInterop: true,
      jsx: ts.JsxEmit.React, jsxFactory: 'React.createElement', jsxFragmentFactory: 'React.Fragment',
      isolatedModules: true,
    },
    reportDiagnostics: true,
  });
  if (out.diagnostics?.length) {
    throw new Error(out.diagnostics.map((d) => `${path.relative(ROOT, file)}: ${ts.flattenDiagnosticMessageText(d.messageText, '\n')}`).join('\n'));
  }
  rec.code = out.outputText.replace(/require\("([^"]+)"\)/g, (_, spec) => {
    if (EXTERNAL[spec]) return EXTERNAL[spec];
    if (ALIAS[spec]) return ALIAS[spec].expr(`__req(${add(ALIAS[spec].file)})`);
    return `__req(${add(resolveFile(spec, file))})`;
  });
  return id;
}

const entry = add(path.join(HERE, 'Preview.tsx'));

/* ── استایل: globals.css + فونت محلی به data URI ── */
const font = fs.readFileSync(path.join(ROOT, 'public/fonts/Vazirmatn.woff2')).toString('base64');
let css = fs.readFileSync(path.join(SRC, 'styles/globals.css'), 'utf8')
  .replace(/@font-face\s*{[^}]*(Sahel|Estedad|IRANSansX)[^}]*}/g, '')
  .replace("url('/fonts/Vazirmatn.woff2')", `url(data:font/woff2;base64,${font})`);
const logo = `data:image/png;base64,${fs.readFileSync(path.join(ROOT, 'public/icons/icon-256.png')).toString('base64')}`;

/* tailwind.config.ts — همان توکن‌ها (کپی سادهٔ شیء پیکربندی برای play-CDN) */
const twConfig = `{
  darkMode: ['class', '[data-theme="dark"]'],
  theme: { extend: {
    colors: Object.fromEntries(['navy','navy-2','gold','gold-2','accent','accent-2','primary','primary-2','success','danger','warning','bg-0','bg-1','text-0','text-1','text-2','line']
      .map((k) => [k, 'rgb(var(--' + k + ') / <alpha-value>)'])),
    fontFamily: { sans: ['Vazirmatn', 'Tahoma', 'system-ui', 'sans-serif'] },
    fontSize: { xs: 'var(--fs-xs)', sm: 'var(--fs-sm)', base: 'var(--fs-body)', md: 'var(--fs-md)', lg: 'var(--fs-lg)', xl: 'var(--fs-xl)', '2xl': 'var(--fs-2xl)', num: 'var(--fs-num)', 'num-sm': 'var(--fs-num-sm)' },
    borderRadius: { sm: 'var(--radius-sm)', md: 'var(--radius-md)', lg: 'var(--radius-lg)' },
    spacing: { 1: 'var(--sp-1)', 2: 'var(--sp-2)', 3: 'var(--sp-3)', 4: 'var(--sp-4)', 5: 'var(--sp-5)', 6: 'var(--sp-6)', 8: 'var(--sp-8)' },
    keyframes: { in: { from: { opacity: '0', transform: 'translateY(8px)' }, to: { opacity: '1', transform: 'none' } } },
    animation: { in: 'in .28s cubic-bezier(.22,1,.36,1) both' },
  } },
}`;

const runtime = `
(function(){
  var defs = {}, cache = {};
  function __req(id){ if (cache[id]) return cache[id].exports; var m = cache[id] = { exports: {} }; defs[id](m, m.exports); return m.exports; }
  ${[...modules.entries()].map(([f, r]) => `/* ${path.relative(ROOT, f)} */\n  defs[${r.id}] = function(module, exports){\n${r.code}\n};`).join('\n  ')}
  window.process = window.process || { env: ${ENV} };
  var App = __req(${entry}).default;
  ReactDOM.createRoot(document.getElementById('root')).render(React.createElement(App));
})();`;

/* ── CSS: کامپایل با Tailwind CLI اگر هست، وگرنه play-CDN ── */
let styleBlock;
if (process.env.TAILWIND_BIN) {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'qx-prev-'));
  const input = path.join(tmp, 'in.css');
  const output = path.join(tmp, 'out.css');
  fs.writeFileSync(input, css);
  const content = [...modules.keys()].join(',');
  execFileSync(process.env.TAILWIND_BIN, ['-c', path.join(ROOT, 'tailwind.config.ts'), '-i', input, '-o', output, '--content', content, '--minify'],
    { stdio: ['ignore', 'ignore', 'inherit'], cwd: ROOT });
  styleBlock = `<style>${fs.readFileSync(output, 'utf8')}</style>`;
} else {
  styleBlock = `<script src="https://cdn.tailwindcss.com/3.4.17"></script>\n<script>tailwind.config = ${twConfig};</script>\n<style type="text/tailwindcss">\n${css}\n</style>`;
}

/* ── React: CDN (UMD 18.3.1) یا نسخهٔ محلی برای آزمون ── */
let reactBlock;
if (process.env.LOCAL_REACT) {
  const d = process.env.LOCAL_REACT;
  const cjs = (rel) => fs.readFileSync(path.join(d, rel), 'utf8');
  reactBlock = `<script>(function(){
    var reg = {}, done = {};
    function def(n, f){ reg[n] = f; }
    function req(n){ n = n.replace('next/dist/compiled/', ''); if (done[n]) return done[n].exports; var m = done[n] = { exports: {} }; reg[n](m, m.exports, req); return m.exports; }
    def('scheduler', function(module, exports, require){ ${cjs('scheduler/cjs/scheduler.production.js')} });
    def('react', function(module, exports, require){ ${cjs('react/cjs/react.production.js')} });
    def('react-dom', function(module, exports, require){ ${cjs('react-dom/cjs/react-dom.production.js')} });
    def('react-dom/client', function(module, exports, require){ ${cjs('react-dom/cjs/react-dom-client.production.js')} });
    window.React = req('react');
    var dom = req('react-dom'), client = req('react-dom/client');
    window.ReactDOM = Object.assign({}, dom, client);
  })();</script>`;
} else {
  reactBlock = `<script src="https://cdnjs.cloudflare.com/ajax/libs/react/18.3.1/umd/react.production.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/react-dom/18.3.1/umd/react-dom.production.min.js"></script>`;
}

const html = `<title>بودجهٔ کورتکس</title>
<script>
  /* تم: اگر میزبان data-theme نگذاشته، از تنظیم سیستم */
  (function(){ var d = document.documentElement;
    if (!d.getAttribute('data-theme')) d.setAttribute('data-theme', matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
    d.setAttribute('lang', 'fa'); d.setAttribute('dir', 'rtl');
    window.process = { env: ${ENV} };
    window.LOGO = ${JSON.stringify(logo)};
  })();
</script>
${styleBlock}
<style>
  html, body { min-height: 100%; }
  body { margin: 0; font-family: 'Vazirmatn', Tahoma, system-ui, sans-serif; background: rgb(var(--bg-0)); color: rgb(var(--text-0)); }
  #boot { display: grid; place-items: center; min-height: 60vh; color: rgb(var(--text-2)); font-size: 14px; }
</style>
<div id="root"><div id="boot">در حال بارگذاری پیش‌نمایش بودجه…</div></div>
${reactBlock}
<script>
${runtime}
</script>
`;
fs.writeFileSync(OUT, html);
console.log(`✓ ${OUT}  (${modules.size} ماژول، ${(html.length / 1024).toFixed(0)} KB)`);
