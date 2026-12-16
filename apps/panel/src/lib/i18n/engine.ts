/* موتور ترجمهٔ فارسی → انگلیسی — همتای backend/app/core/i18n.py و services/budget/budget_svc/i18n.py.
   هر سه باید یک خروجی بدهند (آزمون تطابق: tests/i18n.test.mjs و backend/tests/test_i18n.py با یک
   فیکسچر مشترک i18n/parity-cases.json).

   ترتیب جست‌وجو برای هر رشته:
     ۱) کلید دقیق دیکشنری
     ۲) الگو: عددها ← {n} و «نقل‌قول» ← «{q}»؛ مثلاً «بودجهٔ سال {n}» → «Budget {n}»
     ۳) بدون نشانهٔ پایانی (. : ؛ ، ! ؟) و دوباره ۱ و ۲
     ۴) شکستن روی جداکننده‌ها ( · — – : ، ( ) / | ) و ترجمهٔ تک‌تک تکه‌ها؛ اگر دست‌کم نیمی از
        تکه‌های فارسی ترجمه شوند پذیرفته می‌شود (تکهٔ ترجمه‌نشده معمولاً دادهٔ کاربر است: «خلاصهٔ طرح: <عنوان>»)
     ۰) نشانهٔ فهرست در آغاز (• · — …) جدا و بقیه ترجمه می‌شود
   در پایان ارقام و نشانه‌های فارسی به لاتین برمی‌گردند. چیزی که ترجمه نشد همان فارسی می‌ماند (و آزمون
   پیمایش انگلیسی آن را گزارش می‌کند). */

export type Dict = Record<string, string>;

const FA_RE = /[؀-ۿ]/;
export const hasFa = (s: string) => FA_RE.test(s);

const DIGITS: Record<string, string> = {
  '۰': '0', '۱': '1', '۲': '2', '۳': '3', '۴': '4', '۵': '5', '۶': '6', '۷': '7', '۸': '8', '۹': '9',
  '٠': '0', '١': '1', '٢': '2', '٣': '3', '٤': '4', '٥': '5', '٦': '6', '٧': '7', '٨': '8', '٩': '9',
  '٫': '.', '٬': ',', '٪': '%', '،': ',', '؛': ';', '؟': '?', '−': '-',
};
/** ارقام و نشانه‌های فارسی → لاتین */
export const latinize = (s: string) => s.replace(/[۰-۹٠-٩٫٬٪،؛؟−]/g, (c) => DIGITS[c] ?? c);

/** یکسان‌سازی نویسه‌های عربی/فارسی و فاصله‌ها برای جست‌وجو */
export const normKey = (s: string) =>
  s.replace(/ي/g, 'ی').replace(/ك/g, 'ک').replace(/ /g, ' ').replace(/[ \t]+/g, ' ').trim();

// عدد: ارقام فارسی/لاتین با جداکننده‌های داخلی (۱۴۰۵/۰۷/۰۱، 1.01.02، ۱۲٬۵۰۰، ۸۵٪ → «۸۵» + «٪»)
const NUM_RE = /[-+−]?[0-9۰-۹٠-٩](?:[0-9۰-۹٠-٩.,٫٬/:]*[0-9۰-۹٠-٩])?/g;
const QUOTE_RE = /«([^«»]*)»/g;

export interface Catalog { exact: Map<string, string>; templates: Map<string, string>; wild: [string, RegExp, string][] }

export function buildCatalog(...dicts: Dict[]): Catalog {
  const exact = new Map<string, string>();
  const templates = new Map<string, string>();
  const wild = new Map<string, string>();
  for (const d of dicts) {
    for (const [k, v] of Object.entries(d)) {
      if (!v) continue;
      const nk = normKey(k);
      // جای‌خالیِ متنی: «خاموش کردن {s}» — تکه خودش ترجمه می‌شود
      // دست‌کم دو واژهٔ فارسی ثابت (همتای پایتون)؛ «انتخاب {s}» عنوانِ کاربری را که با «انتخاب» شروع شود نیمه‌ترجمه می‌کرد
      if (nk.includes('{s}')) { if (nk.replace(/\{s\}/g, ' ').split(/\s+/).filter((w) => w && hasFa(w)).length >= 2) wild.set(nk, v); continue; }
      if (/\{[nq]\}/.test(nk)) templates.set(nk, v);
      else exact.set(nk, v);
    }
  }
  // کلیدِ بی‌نشانهٔ پایانی هم ثبت می‌شود («… است؛» ← «… است»): تکه‌ها پس از شکستن روی «؛ » بی‌نشانه‌اند
  const END_RE = /[\s.:;,!?؛،؟…]+$/;
  for (const table of [exact, templates]) {
    for (const [k, v] of [...table.entries()]) {
      const bk = k.replace(END_RE, '');
      if (bk !== k && bk && hasFa(bk) && !table.has(bk)) table.set(bk, v.replace(END_RE, ''));
    }
  }
  // الگوی عددی که جای‌خالی‌اش در عمل واژه است: نسخهٔ متنی هم ساخته می‌شود (دست‌کم دو واژهٔ فارسی ثابت) — همتای پایتون
  const derived = new Map<string, string>();
  for (const [k, v] of [...templates.entries()].sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))) {
    if (k.replace(/\{[nq]\}/g, ' ').split(/\s+/).filter((w) => w && hasFa(w)).length < 2) continue;
    const [dk, dv] = positional(k, v);
    if (!wild.has(dk) && !derived.has(dk)) derived.set(dk, dv);
  }
  // بلندترین الگو اول (قطعی و هم‌ارز موتور پایتون)؛ صریح‌ها پیش از ساخته‌شده‌ها
  const esc = (x: string) => x.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&');
  const longest = (parts: string[]) => parts.reduce((m, x) => (x.length > m.length ? x : m), parts[0] ?? '');
  const wildList = [wild, derived].flatMap((table) => [...table.entries()]
    .sort(([a], [b]) => b.length - a.length || (a < b ? -1 : a > b ? 1 : 0))
    .map(([k, v]) => [longest(k.split('{s}')), new RegExp('^' + k.split('{s}').map(esc).join(WILD_GROUP) + '$', 's'), v] as [string, RegExp, string]));
  return { exact, templates, wild: wildList };
}

/** «{q} … {n}» ← «{s} … {s}» و مقدار با شمارهٔ جای‌خالی در کلید ({1}، {2}…) — همتای _positional پایتون */
function positional(k: string, v: string): [string, string] {
  const kinds = [...k.matchAll(/\{([nq])\}/g)].map((m) => m[1]);
  const pos: Record<string, number[]> = { n: [], q: [] };
  kinds.forEach((x, i) => pos[x].push(i + 1));
  const dv = v.replace(/\{([nq])\}/g, (_, x: string) => {
    const i = pos[x].shift();
    return i == null ? '' : x === 'q' ? `“{${i}}”` : `{${i}}`;
  });
  return [k.replace(/\{[nq]\}/g, '{s}'), dv];
}

function fill(tpl: string, args: { kind: 'n' | 'q'; value: string }[]): string {
  // {1} {2}… = آرگومانِ شمارهٔ i (برای جابه‌جایی ترتیب در انگلیسی)؛ وگرنه {n}/{q} به ترتیب نوع
  let out = tpl.replace(/\{(\d)\}/g, (_, i) => args[+i - 1]?.value ?? '');
  const queue = { n: args.filter((a) => a.kind === 'n'), q: args.filter((a) => a.kind === 'q') };
  out = out.replace(/\{([nq])\}/g, (_, k: 'n' | 'q') => queue[k].shift()?.value ?? '');
  return out;
}

function lookup(cat: Catalog, s: string, depth: number): string | null {
  const out = lookupTpl(cat, s, depth);
  if (out != null || depth >= 3) return out;
  for (const [frag, rx, v] of cat.wild) {
    if (!s.includes(frag)) continue;
    const m = s.match(rx);
    if (m) {
      const vals = m.slice(1).map((g) => translateWith(cat, g, depth + 1));
      const out = v.replace(/\{(\d)\}/g, (_, i) => (+i <= vals.length ? vals[+i - 1] : ''));
      let j = 0;
      return out.replace(/\{s\}/g, () => vals[j++] ?? '');
    }
  }
  return null;
}

function lookupTpl(cat: Catalog, s: string, depth: number): string | null {
  const hit = cat.exact.get(s);
  if (hit != null) return hit;
  if (!cat.templates.size) return null;
  const args: { kind: 'n' | 'q'; value: string; at: number }[] = [];
  let key = s.replace(QUOTE_RE, (m, inner: string, at: number) => {
    args.push({ kind: 'q', value: '“' + (depth < 3 ? translateWith(cat, inner, depth + 1) : inner) + '”', at });
    return '«{q}»';
  });
  if (!args.length && !NUM_RE.test(s)) return null;
  NUM_RE.lastIndex = 0;
  // ترتیبِ آرگومان‌ها = ترتیبِ ظاهر شدن در متنِ اصلی
  const nums: { kind: 'n'; value: string; at: number }[] = [];
  key = key.replace(NUM_RE, (m: string, at: number) => { nums.push({ kind: 'n', value: latinize(m), at }); return '{n}'; });
  // جای واقعی هر آرگومان در key (برای {1}{2}…)
  const ordered: { kind: 'n' | 'q'; value: string }[] = [];
  let qi = 0, ni = 0;
  for (const m of key.matchAll(/\{([nq])\}/g)) ordered.push(m[1] === 'q' ? args[qi++] : nums[ni++]);
  const tpl = cat.templates.get(key);
  return tpl != null ? fill(tpl, ordered) : null;
}

// نشانهٔ فهرست در آغاز («•  متن») — همتای _LEAD_RE پایتون
// جای‌خالیِ متنی از جداکننده‌ها رد نمی‌شود (همتای _WILD_GROUP پایتون)
const WILD_GROUP = '([^·—–|؛\\n]+?)';
const LEAD_RE = /^([•▪◦●*✓✗·—–]+\s*)(.+)$/s;
const TRAIL_RE = /^(.*?)([\s.:؛،!؟?…]+)$/s;
const SPLIT_RE = /(\s+[·—–|]\s+|\s*[:،؛]\s+|\s*[()]\s*|\s+\/\s+|\s*\n\s*)/;

/** ترجمهٔ یک رشته با کاتالوگ — بدون وابستگی به React؛ همتای tr() در پایتون */
export function translateWith(cat: Catalog, input: string, depth = 0): string {
  if (!input || !hasFa(input)) return input;
  // فقط رقم و نشانهٔ فارسی (بی‌حرف) ← لاتین
  if (!hasFa(latinize(input))) return latinize(input);
  const lead = input.match(/^\s*/)![0];
  const trail = input.match(/\s*$/)![0];
  const s = normKey(input);
  if (!s) return input;
  let out = lookup(cat, s, depth);
  const lm = out == null ? s.match(LEAD_RE) : null;
  if (lm && hasFa(lm[2])) {
    const inner = translateWith(cat, lm[2], depth);
    return inner === lm[2] ? input : lead + lm[1] + inner + trail;
  }
  if (out == null) {
    const m = s.match(TRAIL_RE);
    if (m && m[1] && hasFa(m[1])) {
      const base = lookup(cat, m[1].trim(), depth);
      if (base != null) out = base + latinize(m[2]).replace(/\s+/g, ' ').replace(/^ (?=[.:;,!?])/, '');
    }
  }
  if (out == null && depth < 2) {
    const parts = s.split(SPLIT_RE);
    if (parts.length > 1) {
      const tr = parts.map((p, i) => (i % 2 === 1 ? latinize(p) : (hasFa(p) ? translateWith(cat, p, depth + 1) : p)));
      // پذیرفته اگر دست‌کم نیمی از تکه‌های فارسی ترجمه شد (همتای پایتون؛ متن آزاد دست نمی‌خورد)
      const faIdx = parts.map((p, i) => (i % 2 === 0 && hasFa(p) ? i : -1)).filter((i) => i >= 0);
      const done = faIdx.filter((i) => tr[i] !== parts[i]).length;
      if (done && done * 2 >= faIdx.length) out = tr.join('');
    }
  }
  // ترجمه‌نشده دست نمی‌خورد (نیمه‌لاتین‌کردنِ متن فارسی فقط بدترش می‌کند)
  return out == null ? input : lead + latinize(out) + trail;
}
