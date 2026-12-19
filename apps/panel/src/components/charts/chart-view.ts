/* منطق خالصِ کنترل نمودار — بند ۱۶٫۳ ROADMAP.

   چرا جدا از `ChartControls.tsx`: تست‌های این پروژه TypeScript را
   مستقیم با Node اجرا می‌کنند (`--experimental-strip-types`) و JSX را
   نمی‌فهمند. اگر برشِ داده داخل کامپوننت می‌ماند، فقط با خواندنِ متنِ
   سورس می‌شد سنجیدش — یعنی عملاً سنجیده نمی‌شد. */

/** یک نقطهٔ نمودار. `at` اختیاری است و فقط برای مرتب‌سازی «جدیدترین». */
export interface ChartPoint { name: string; value: number; at?: string; kind?: string }

export type ChartSort = 'most' | 'least' | 'newest';

export interface ChartView {
  /** تعداد نمایش — صفر یعنی «همه» */
  limit: number;
  sort: ChartSort;
  /** فیلتر نوع — رشتهٔ خالی یعنی «همه» */
  kind: string;
}

export const CHART_LIMITS = [5, 10, 20, 0] as const;
export const DEFAULT_CHART_VIEW: ChartView = { limit: 10, sort: 'most', kind: '' };

export const CHART_SORT_LABEL: Record<ChartSort, string> = {
  most: 'بیشترین', least: 'کمترین', newest: 'جدیدترین',
};

/** برش و مرتب‌سازی.

    «جدیدترین» وقتی هیچ نقطه‌ای `at` ندارد بی‌معناست و به ترتیب اصلیِ
    داده برمی‌گردد، نه به یک مرتب‌سازی تصادفی — وگرنه کاربر فکر می‌کند
    چیزی مرتب شده که نشده. */
export function applyChartView<T extends ChartPoint>(data: T[], view: ChartView): T[] {
  const out = view.kind ? data.filter((d) => (d.kind ?? '') === view.kind) : data.slice();
  if (view.sort === 'most') out.sort((a, b) => b.value - a.value);
  else if (view.sort === 'least') out.sort((a, b) => a.value - b.value);
  else if (out.some((d) => d.at)) {
    out.sort((a, b) => String(b.at ?? '').localeCompare(String(a.at ?? '')));
  }
  return view.limit > 0 ? out.slice(0, view.limit) : out;
}

/** نوع‌هایی که در داده هستند — فهرست فیلتر از خودِ داده مشتق می‌شود،
    نه از یک ثابتِ دستی که با تغییر داده کهنه می‌شود. */
export function kindsOf(data: ChartPoint[]): string[] {
  return [...new Set(data.map((d) => d.kind).filter((k): k is string => !!k))];
}

/** چند مورد در استخر (پس از فیلتر نوع) هست — برای متن «۵ از ۲۳». */
export function poolSize(data: ChartPoint[], view: ChartView): number {
  return view.kind ? data.filter((d) => (d.kind ?? '') === view.kind).length : data.length;
}
