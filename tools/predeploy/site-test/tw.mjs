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
  for (const f of contentFiles) for (const t of fs.readFileSync(f, 'utf8').split(/[\s"'`{}()<>,;=]+/)) if (t && t.length < 80) cands.add(t);
  return compiler.build([...cands]);
}
