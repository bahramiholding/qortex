// Tailwind v4 programmatic compile of the project's v3-style globals.css (offline).
import fs from 'node:fs'; import path from 'node:path';
const NM = process.env.QX_TOOLS_NM ?? '/opt/npm-tools/node_modules';
const { compile } = await import(`${NM}/tailwindcss/dist/lib.mjs`);
const { build } = await import(`${NM}/esbuild/lib/main.js`);
export async function compileCss(ROOT, contentFiles) {
  let css = fs.readFileSync(path.join(ROOT, 'src/styles/globals.css'), 'utf8');
  const glass = css.match(/\.glass\s*\{([^}]*)\}/)[1];
  css = css.replace(/@apply glass;/g, glass)
           .replace(/@tailwind base;\s*@tailwind components;\s*@tailwind utilities;/, '@import "tailwindcss";\n@config "./tw.config.js";');
  const cfgOut = await build({ entryPoints: [path.join(ROOT, 'tailwind.config.ts')], bundle: true, write: false, format: 'cjs', platform: 'node', external: ['tailwindcss'] });
  const mod = { exports: {} }; new Function('module', 'exports', 'require', cfgOut.outputFiles[0].text)(mod, mod.exports, () => ({}));
  const config = mod.exports.default ?? mod.exports;
  const TW = `${NM}/tailwindcss`;
  const compiler = await compile(css, {
    base: ROOT,
    loadStylesheet: async (id, base) => {
      const f = id === 'tailwindcss' ? path.join(TW, 'index.css') : id.startsWith('tailwindcss/') ? path.join(TW, id.slice(12)) : path.resolve(base, id);
      return { path: f, base: path.dirname(f), content: fs.readFileSync(f, 'utf8') };
    },
    loadModule: async (id, base) => ({ path: id, base, module: config }),
  });
  const cands = new Set();
  for (const f of contentFiles) {
    const src = fs.readFileSync(f, 'utf8');
    for (const t of src.split(/[\s"'`{}()<>,;=]+/)) if (t && t.length < 80) cands.add(t);
    // کلاس‌های با مقدار دلخواه که پرانتز دارند (مثل text-[rgb(var(--danger))]) با جداکنندهٔ بالا تکه می‌شدند و رنگ قرمز
    // پیام خطای فیلدها در این بسته ساخته نمی‌شد؛ Tailwind 3 ساخت تولید آن‌ها را درست می‌خواند (v8.3.4)
    for (const m of src.matchAll(/[!\w:-]*-\[[^\]\s"'`]+\]/g)) if (m[0].length < 120) cands.add(m[0]);
  }
  return compiler.build([...cands]);
}
