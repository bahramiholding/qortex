// آزمون سرتاسری سایت معرفی و پنل «مدیریت سایت» (دور ششم) — server.py + run_site.py — بدون Next، سرور و پایگاه داده:
//   QX_TOOLS_NM=<node_modules با esbuild و tailwindcss@4>  QX_REACT_NM=<node_modules با react@19 و react-dom@19>
//   node tools/predeploy/round5-preview/build.mjs  &&  python3 tools/predeploy/round5-preview/run_shots.py <پوشهٔ خروجی>
// (QX_CHROME=مسیر کروم اگر Playwright مرورگر خودش را ندارد.) صفحه‌های واقعی apps/panel/src با API ساختگی؛ هر ادعای نادرست = کد ۱.
// بستهٔ پیش‌نمایش: esbuild روی کد واقعی apps/panel/src + شیم‌ها، Tailwind v4 آفلاین روی globals.css پروژه.
import fs from 'node:fs'; import path from 'node:path';
const NM = process.env.QX_TOOLS_NM ?? '/opt/npm-tools/node_modules';
const { build } = await import(`${NM}/esbuild/lib/main.js`);
import { compileCss } from './tw.mjs';

const ROOT = path.resolve(process.argv[2] ?? path.join(path.dirname(new URL(import.meta.url).pathname), '../../../apps/panel'));
const SRC = path.join(ROOT, 'src');
const HERE = path.dirname(new URL(import.meta.url).pathname);
const OUT = path.join(HERE, 'dist'); fs.mkdirSync(OUT, { recursive: true });
const REACT = process.env.QX_REACT_NM ?? path.join(ROOT, 'node_modules');   // react و react-dom (۱۹)

const files = new Set();
const shim = {
  name: 'qx-shims',
  setup(b) {
    b.onResolve({ filter: /^next\/(link|navigation)$/ }, () => ({ path: path.join(HERE, 'src/next.tsx') }));
    b.onResolve({ filter: /^zustand$/ }, () => ({ path: path.join(HERE, 'src/zustand.ts') }));
    b.onResolve({ filter: /^recharts$/ }, () => ({ path: path.join(HERE, 'src/recharts.tsx') }));
    b.onResolve({ filter: /^(react|react-dom)(\/.*)?$/ }, (a) => ({ path: require_(a.path) }));
    b.onLoad({ filter: /\.(tsx?|mjs|js)$/ }, (a) => { if (a.path.startsWith(SRC)) files.add(a.path); return undefined; });
  },
};
function require_(spec) {
  const [pkg, ...rest] = spec.split('/');
  const dir = path.join(REACT, pkg);
  const sub = rest.join('/');
  const map = { '': 'index.js', 'client': 'client.js', 'jsx-runtime': 'jsx-runtime.js', 'jsx-dev-runtime': 'jsx-dev-runtime.js' };
  return path.join(dir, map[sub] ?? `${sub}.js`);
}

const res = await build({
  entryPoints: [path.join(HERE, 'src/SitePreview.tsx')], bundle: true, write: false, format: 'iife', platform: 'browser',
  jsx: 'automatic', target: 'es2020', minify: false, logLevel: 'warning', metafile: true,
  alias: { '@': SRC },
  define: { 'process.env.NEXT_PUBLIC_DATA_MODE': '"api"', 'process.env.NEXT_PUBLIC_API_BASE': JSON.stringify(`${process.env.QX_SITE_ORIGIN ?? 'http://127.0.0.1:8765'}/api/v1`), 'process.env.NODE_ENV': '"production"', 'process.env': '{}' },
  plugins: [shim],
});
for (const f of Object.keys(res.metafile.inputs)) if (path.resolve(f).startsWith(SRC)) files.add(path.resolve(f));
const css = await compileCss(ROOT, [...files, path.join(HERE, 'src/SitePreview.tsx')]);
const font = fs.readFileSync(path.join(ROOT, 'public/fonts/Vazirmatn.woff2')).toString('base64');
const finalCss = css.replace(/@font-face\s*{[^}]*(Sahel|Estedad|IRANSansX)[^}]*}/g, '').replace(/url\(['"]?\/fonts\/Vazirmatn\.woff2['"]?\)/g, `url(data:font/woff2;base64,${font})`);
fs.writeFileSync(path.join(OUT, 'app.js'), res.outputFiles[0].text);
fs.writeFileSync(path.join(OUT, 'app.css'), finalCss);
fs.mkdirSync(path.join(OUT, 'icons'), { recursive: true });
for (const f of fs.readdirSync(path.join(ROOT, 'public/icons'))) fs.copyFileSync(path.join(ROOT, 'public/icons', f), path.join(OUT, 'icons', f));
fs.writeFileSync(path.join(OUT, 'index.html'), `<!DOCTYPE html><html lang="fa" dir="rtl" data-theme="light"><head><meta charset="utf-8">
<link rel="stylesheet" href="app.css"><style>body{margin:0;font-family:Vazirmatn,Tahoma,sans-serif;background:rgb(var(--bg-0));color:rgb(var(--text-0))}</style></head>
<body><div id="root"></div><script src="app.js"></script></body></html>`);
console.log(`✓ ${files.size} source modules · js ${(res.outputFiles[0].text.length / 1024).toFixed(0)} KB · css ${(finalCss.length / 1024).toFixed(0)} KB`);
