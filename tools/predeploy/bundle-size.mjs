// حجم بستهٔ بارگذاری اولیهٔ چند صفحه (بدون React/Next و chunkهای پویا): node tools/predeploy/bundle-size.mjs → JSON
// اندازهٔ بستهٔ بارگذاری اولیهٔ چند صفحه (بدون chunkهای پویا) — esbuild با splitting، minify و gzip
import fs from 'node:fs'; import path from 'node:path'; import zlib from 'node:zlib';
const NM = process.env.QX_TOOLS_NM ?? '/opt/npm-tools/node_modules';
const { build } = await import(`${NM}/esbuild/lib/main.js`);
const HERE = path.dirname(new URL(import.meta.url).pathname);
const FRONT = path.resolve(process.argv[2] ?? path.join(HERE, '../../apps/panel')); const SRC = path.join(FRONT, 'src');
const SH = path.join(HERE, 'round5-preview/src');
const pages = { login: 'app/(auth)/login/page.tsx', dashboard: 'app/(console)/app/dashboard/page.tsx',
  wizard: 'app/(console)/app/proposals/new/page.tsx', site: 'components/site/SiteChrome.tsx', shell: 'components/shell/AppShell.tsx' };
const out = fs.mkdtempSync(path.join((await import('node:os')).tmpdir(), 'qx-bundle-'));
fs.rmSync(out, { recursive: true, force: true });
const shim = { name: 's', setup(b) {
  b.onResolve({ filter: /^next\/(link|navigation|image|dynamic)$/ }, () => ({ path: SH + '/next.tsx' }));
  b.onResolve({ filter: /^zustand(\/.*)?$/ }, () => ({ path: SH + '/zustand.ts' }));
  b.onResolve({ filter: /^recharts$/ }, () => ({ path: SH + '/recharts.tsx' }));
  b.onResolve({ filter: /^(react|react-dom)(\/.*)?$/ }, () => ({ path: 'react', external: true }));
}};
const r = await build({ entryPoints: Object.fromEntries(Object.entries(pages).map(([k, v]) => [k, path.join(SRC, v)])),
  bundle: true, splitting: true, format: 'esm', outdir: out, minify: true, metafile: true, jsx: 'automatic', logLevel: 'error',
  alias: { '@': SRC }, define: { 'process.env.NEXT_PUBLIC_DATA_MODE': '"api"', 'process.env.NODE_ENV': '"production"' }, plugins: [shim] });
const outs = r.metafile.outputs;
function initial(file, seen = new Set()) {
  if (seen.has(file)) return seen; seen.add(file);
  for (const im of outs[file].imports) if (im.kind === 'import-statement' && outs[im.path]) initial(im.path, seen);
  return seen;
}
const res = {};
for (const [name] of Object.entries(pages)) {
  const entry = Object.keys(outs).find((f) => outs[f].entryPoint && path.basename(f) === name + '.js');
  const files = [...initial(entry)];
  const raw = files.reduce((a, f) => a + fs.statSync(f).size, 0);
  const gz = files.reduce((a, f) => a + zlib.gzipSync(fs.readFileSync(f)).length, 0);
  res[name] = { rawKB: Math.round(raw / 1024), gzipKB: Math.round(gz / 1024) };
}
console.log(JSON.stringify(res));
