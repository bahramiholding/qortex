/* اعمال ترجمهٔ انگلیسی روی محتوای سایت.

   قرارداد: کلیدِ ترجمه، همان مسیر نقطه‌ای رشته در `SiteContent` است.
   آرایه‌ها با اندیس عددی می‌آیند — «features.items.0.title».

   چرا کل درخت را می‌گردد و نه فقط چند فیلد دستی: هر بار که بخشی به
   محتوا اضافه می‌شد، ترجمه‌اش یادش می‌رفت و آن قسمت در حالت انگلیسی
   فارسی می‌ماند. با پیمایش عمومی، هر رشتهٔ تازه به‌صورت خودکار
   ترجمه‌پذیر است و فقط کافی است کلیدش در پنل پر شود.

   کلیدی که ترجمه ندارد، فارسی می‌ماند — عمداً. جای خالی یا کلیدِ خام
   («features.items.3.title») روی سایت، از متن فارسی بدتر است.

   فیلدهایی که ترجمه‌شان بی‌معناست (رنگ، آدرس، ایمیل، آیکون، اسلاگ)
   کنار گذاشته می‌شوند تا مدیر به‌اشتباه آدرس را «ترجمه» نکند. */
import type { SiteContent, SiteI18n } from './site-content';

/** فیلدهایی که هرگز ترجمه نمی‌شوند — داده‌اند نه متن */
const NEVER_TRANSLATE = new Set([
  /* نام برند ترجمه نمی‌شود — «Qortex» در هر زبانی همان است. */
  'name',
  /* `cat` کلید دستهٔ لیست پخش است، نه برچسبش: برچسب در
     `catalog.catLabels` می‌نشیند. اگر ترجمه‌پذیر بماند، در حالت
     انگلیسی کلید عوض می‌شود و فیلتر — که با همین کلید تطبیق می‌دهد —
     هیچ ویدیویی پیدا نمی‌کند.

     نکتهٔ `duration`: عمداً *ترجمه‌پذیر* مانده. اول کنار گذاشتنش
     منطقی به نظر می‌رسید («۱۰:۲۴ که ترجمه ندارد»)، ولی همان کلید در
     `plansSection.labels.duration` یک برچسبِ واقعی است («مدت اعتبار»)
     و کنارگذاشتن نامِ کلید، آن را هم از ترجمه محروم می‌کرد. درسِ کلی:
     فهرست استثنا بر اساس *نام کلید* است، پس نام تکراری در دو معنا،
     استثنا را بی‌هدف گسترده می‌کند. */
  'cat',
  'href', 'icon', 'image', 'img', 'link', 'code', 'slug', 'key', 'accent', 'accent2',
  'email', 'phone', 'mobile', 'logo', 'logoDark', 'wordmark', 'favicon', 'fontUrl',
  'fontFamily', 'keywords',
]);

/** شاخه‌هایی که کلاً از ترجمه بیرون‌اند */
// `codes` کدهای ارز است (USD، EUR، GOLD18) — نماد است نه متن.
const SKIP_BRANCH = new Set(['theme', 'typography', 'i18n', 'codes']);

export type Lang = 'fa' | 'en';

/** همهٔ کلیدهای ترجمه‌پذیر با مقدار فارسی‌شان — پایهٔ ویرایشگر پنل */
export function collectTranslatableKeys(content: SiteContent): { key: string; fa: string }[] {
  const out: { key: string; fa: string }[] = [];
  walk(content as unknown as Record<string, unknown>, '', (key, value) => {
    out.push({ key, fa: value });
    return value;
  });
  return out;
}

/** نسخهٔ ترجمه‌شدهٔ محتوا. lang='fa' همان ورودی را برمی‌گرداند. */
export function localizeSite(content: SiteContent, lang: Lang): SiteContent {
  if (lang === 'fa') return content;
  const dict: SiteI18n = content.i18n?.en ?? {};
  if (!Object.keys(dict).length) return content;
  return walkClone(content, dict);
}

/* ── پیمایش ─────────────────────────────────────────── */
function translatable(k: string, v: unknown): v is string {
  return typeof v === 'string' && v.trim().length > 0 && !NEVER_TRANSLATE.has(k);
}

function walk(
  node: Record<string, unknown> | unknown[],
  prefix: string,
  visit: (key: string, value: string) => string,
): void {
  const entries: [string, unknown][] = Array.isArray(node)
    ? node.map((v, i) => [String(i), v])
    : Object.entries(node);

  for (const [k, v] of entries) {
    if (!Array.isArray(node) && SKIP_BRANCH.has(k)) continue;
    const path = prefix ? `${prefix}.${k}` : k;
    if (translatable(k, v)) visit(path, v);
    else if (v && typeof v === 'object') walk(v as Record<string, unknown>, path, visit);
  }
}

function walkClone<T>(node: T, dict: SiteI18n, prefix = ''): T {
  if (Array.isArray(node)) {
    return node.map((v, i) => walkClone(v, dict, prefix ? `${prefix}.${i}` : String(i))) as unknown as T;
  }
  if (!node || typeof node !== 'object') return node;

  const out: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(node as Record<string, unknown>)) {
    const path = prefix ? `${prefix}.${k}` : k;
    if (SKIP_BRANCH.has(k) && !prefix) { out[k] = v; continue; }
    if (translatable(k, v)) out[k] = dict[path] ?? v;
    else if (v && typeof v === 'object') out[k] = walkClone(v, dict, path);
    else out[k] = v;
  }
  return out as T;
}
