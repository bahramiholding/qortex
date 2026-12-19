// مسیرهای Next سایت (app/api/public/{rates,stats}) را در node با بک‌اند آزمایشی اجرا می‌کند:
//   NEXT_PUBLIC_DATA_MODE=api INTERNAL_API_BASE=http://127.0.0.1:8765/api/v1 node route_check.mjs
// نرخ ارز باید از پنل (بک‌اند › /public/rates) بیاید، نه دادهٔ نمونه.
import path from 'node:path'; import fs from 'node:fs'; import os from 'node:os';
const NM = process.env.QX_TOOLS_NM ?? '/opt/npm-tools/node_modules';
const { build } = await import(`${NM}/esbuild/lib/main.js`);
const HERE = path.dirname(new URL(import.meta.url).pathname);
const SRC = path.resolve(HERE, '../../../apps/panel/src');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'qx-route-'));
fs.writeFileSync(path.join(tmp, 'next-server.js'), `export const NextResponse = { json: (b, i) => new Response(JSON.stringify(b), { status: i?.status ?? 200, headers: { 'content-type': 'application/json' } }) };`);
let fail = 0;
for (const r of ['rates', 'stats']) {
  const out = path.join(tmp, `${r}.mjs`);
  await build({ entryPoints: [path.join(SRC, `app/api/public/${r}/route.ts`)], bundle: true, format: 'esm', platform: 'node', outfile: out,
    alias: { '@': SRC, 'next/server': path.join(tmp, 'next-server.js') }, logLevel: 'error' });
  const mod = await import(out);
  const res = await mod.GET(new Request(`http://site/api/public/${r}?codes=USD,GOLD18`));
  const j = await res.json();
  const ok = r === 'rates' ? j.source === 'panel' && j.rates.some((x) => x.code === 'GOLD18') && j.rates.length === 2
    : res.status === 200 && j.users === 1234;
  console.log(`${ok ? '✓' : '✗'} /api/public/${r}`, JSON.stringify(j).slice(0, 160));
  if (!ok) fail++;
}
process.exit(fail ? 1 : 0);
