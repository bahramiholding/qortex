'use client';
/* کنترل مشترک بالای نمودارها — بند ۱۶٫۳ ROADMAP.

   ══ مشکلی که حل می‌کند ══

   نمودارها با `slice(0, 8)` بریده می‌شدند و هیچ کنترلی نداشتند: وقتی
   داده زیاد می‌شد، کاربر نه می‌دانست چند مورد جا مانده و نه می‌توانست
   بقیه را ببیند. خواستهٔ مالک: «نمایش همه» و فیلتر بر اساس نوع و
   جدیدترین.

   ══ چرا یک کامپوننت، نه سه‌تا ══

   سه نمودار داشبورد سه کنترلِ جدا می‌خواستند و همین‌جا بود که واگرایی
   شروع می‌شد — مثل `<Pagination>` که یک بار نوشته شد و همه‌جا همان
   است. منطق برش در `chart-view.ts` است تا بشود بدون رندر سنجیدش. */

import { useMemo } from 'react';
import { Icon } from '@/components/ui/Icon';
import { useI18n, useT } from '@/lib/i18n';
import { toFaDigits } from '@/lib/format';
import {
  CHART_LIMITS, CHART_SORT_LABEL, applyChartView, kindsOf, poolSize,
  type ChartPoint, type ChartSort, type ChartView,
} from './chart-view';

export {
  CHART_LIMITS, DEFAULT_CHART_VIEW, applyChartView, kindsOf, poolSize,
} from './chart-view';
export type { ChartPoint, ChartSort, ChartView } from './chart-view';

export function ChartControls({ data, view, onChange, className = '' }: {
  data: ChartPoint[];
  view: ChartView;
  onChange: (v: ChartView) => void;
  className?: string;
}) {
  const t = useT();
  const { lang } = useI18n();
  const fa = lang !== 'en';
  const n = (v: number) => (fa ? toFaDigits(v) : String(v));

  const kinds = useMemo(() => kindsOf(data), [data]);
  const hasDates = useMemo(() => data.some((d) => d.at), [data]);
  const shown = applyChartView(data, view).length;
  const pool = poolSize(data, view);

  const set = (patch: Partial<ChartView>) => onChange({ ...view, ...patch });
  const sorts: ChartSort[] = hasDates ? ['most', 'least', 'newest'] : ['most', 'least'];

  return (
    <div className={`flex items-center gap-1 flex-wrap ${className}`}>
      <span className="text-xs text-muted">
        <span className="num">{n(shown)}</span> {t('از')} <span className="num">{n(pool)}</span>
      </span>

      {kinds.length > 1 && (
        <select className="select input-sm" aria-label={t('فیلتر نوع')}
          value={view.kind} onChange={(e) => set({ kind: e.target.value })}>
          <option value="">{t('همهٔ نوع‌ها')}</option>
          {kinds.map((k) => <option key={k} value={k}>{t(k)}</option>)}
        </select>
      )}

      <select className="select input-sm" aria-label={t('مرتب‌سازی')}
        value={view.sort} onChange={(e) => set({ sort: e.target.value as ChartSort })}>
        {sorts.map((s) => <option key={s} value={s}>{t(CHART_SORT_LABEL[s])}</option>)}
      </select>

      <select className="select input-sm" aria-label={t('تعداد نمایش')}
        value={view.limit} onChange={(e) => set({ limit: Number(e.target.value) })}>
        {CHART_LIMITS.map((l) => (
          <option key={l} value={l}>{l === 0 ? t('همه') : n(l)}</option>
        ))}
      </select>

      {view.limit > 0 && pool > view.limit && (
        <button type="button" className="btn btn-ghost btn-sm" onClick={() => set({ limit: 0 })}>
          <Icon name="maximize" size={13} />
          <span>{t('نمایش همه')}</span>
        </button>
      )}
    </div>
  );
}
