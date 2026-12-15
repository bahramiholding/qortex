'use client';
/* آمار زنده — از /api/public/stats. اگر نیامد، چیزی نشان نمی‌دهیم؛
   عدد صفر روی صفحهٔ فروش بدتر از نبودِ عدد است. */
import { useEffect, useState } from 'react';
import { fmt, toFaDigits } from '@/lib/format';
import type { SiteContent } from '@/lib/site-content';
import { useSiteLang } from './SiteChrome';

export function LiveStats({ section }: { section: SiteContent['statsSection'] }) {
  const [data, setData] = useState<Record<string, number> | null>(null);
  const isFa = (useSiteLang()?.lang ?? 'fa') === 'fa';

  useEffect(() => {
    let alive = true;
    fetch('/api/public/stats')
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (alive && d) setData(d); })
      .catch(() => { /* سایت بدون آمار هم کامل است */ });
    return () => { alive = false; };
  }, []);

  const items = section.items.filter((i) => i.enabled);
  if (!items.length) return null;

  return (
    <div className="flex gap-2 flex-wrap">
      {items.map((it) => {
        const v = data?.[it.key];
        return (
          <div key={it.key} className="glass-sm p-2" style={{ minWidth: 96 }}>
            <div className="num font-extrabold" style={{ fontSize: 'var(--fs-num-sm)' }}>
              {v == null
                ? <span className="skeleton" style={{ display: 'inline-block', width: 42, height: 18 }} />
                : (isFa ? toFaDigits(fmt(v)) : fmt(v, 'en'))}
            </div>
            <div className="text-xs text-muted">{it.label}</div>
          </div>
        );
      })}
    </div>
  );
}
