'use client';
/* کورتکس پلاس — مقایسهٔ چند بودجه (از تیک‌های «فهرست بودجه‌ها» ← «مقایسه کن»).
   همان مقایسهٔ زمانی با بازهٔ شمسی؛ بودجه‌ها اینجا هم قابل افزودن/برداشتن‌اند. */
import { Suspense } from 'react';
import { useSearchParams } from 'next/navigation';
import { PageHeader } from '@/components/shell/PageHeader';
import { TimelineCompare } from '@/components/budget/TimelineCompare';

export default function BudgetComparePage() {
  // useSearchParams در ساخت ایستا مرز Suspense می‌خواهد (همان الگوی proposals/new)
  return <Suspense fallback={<div className="skeleton" style={{ height: 320 }} />}><CompareInner /></Suspense>;
}

function CompareInner() {
  const sp = useSearchParams();
  const ids = (sp?.get('ids') ?? '').split(',').map((x) => x.trim()).filter((x) => /^[0-9a-zA-Z-]{6,64}$/.test(x));
  return (
    <div className="grid gap-3 min-w-0">
      <PageHeader icon="trend" title="مقایسهٔ بودجه‌ها" sub="بودجه‌های انتخاب‌شده در یک نمودار، با فیلتر تاریخ شمسی" />
      <TimelineCompare initialIds={ids} />
    </div>
  );
}
