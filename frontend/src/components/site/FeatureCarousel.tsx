'use client';
/* چرخانهٔ ویژگی‌ها — با کنترل قبلی/بعدی، نشانگر، و لوپ خودکار.
   مشکل نسخهٔ قبل: کارت‌ها یک بار رد می‌شدند و دیگر برنمی‌گشتند. */
import { useCallback, useEffect, useRef, useState } from 'react';
import { Icon } from '@/components/ui/Icon';
import { useSiteLang } from './SiteChrome';

export interface CarouselItem { title: string; body: string; icon?: string }

export function FeatureCarousel({ items, autoplayMs = 4500, perView = 3 }: {
  items: CarouselItem[]; autoplayMs?: number; perView?: number;
}) {
  const isFa = (useSiteLang()?.lang ?? 'fa') === 'fa';
  const [idx, setIdx] = useState(0);
  const [paused, setPaused] = useState(false);
  const [visible, setVisible] = useState(perView);
  const touchX = useRef<number | null>(null);

  useEffect(() => {
    const calc = () => setVisible(window.innerWidth < 640 ? 1 : window.innerWidth < 1000 ? 2 : perView);
    calc();
    window.addEventListener('resize', calc);
    return () => window.removeEventListener('resize', calc);
  }, [perView]);

  const pages = Math.max(1, Math.ceil(items.length / visible));
  const go = useCallback((p: number) => setIdx(((p % pages) + pages) % pages), [pages]); // لوپ در هر دو جهت

  useEffect(() => { if (idx >= pages) setIdx(0); }, [pages, idx]);

  useEffect(() => {
    if (paused || pages < 2) return;
    const id = setInterval(() => setIdx((i) => (i + 1) % pages), autoplayMs);
    return () => clearInterval(id);
  }, [paused, pages, autoplayMs]);

  return (
    <div onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}
      onFocusCapture={() => setPaused(true)} onBlurCapture={() => setPaused(false)}
      onTouchStart={(e) => { touchX.current = e.touches[0].clientX; }}
      onTouchEnd={(e) => {
        if (touchX.current == null) return;
        const dx = e.changedTouches[0].clientX - touchX.current;
        if (Math.abs(dx) > 45) go(idx + (dx > 0 ? -1 : 1)); // RTL: کشیدن به راست = قبلی
        touchX.current = null;
      }}>
      <div style={{ overflow: 'hidden' }}>
        <div style={{ display: 'flex', transition: 'transform .5s cubic-bezier(.22,1,.36,1)', transform: `translateX(${idx * 100}%)` }}>
          {Array.from({ length: pages }, (_, p) => (
            <div key={p} style={{ flex: '0 0 100%', display: 'grid', gap: 8, gridTemplateColumns: `repeat(${visible}, minmax(0, 1fr))` }}>
              {items.slice(p * visible, p * visible + visible).map((it) => (
                <article key={it.title} className="glass p-3" style={{ minHeight: 150 }}>
                  {it.icon && (
                    <span className="grid place-items-center rounded-md mb-2"
                      style={{ width: 34, height: 34, background: 'rgb(var(--accent) / .14)', color: 'rgb(var(--accent-2))' }}>
                      <Icon name={it.icon} size={17} />
                    </span>
                  )}
                  <h3 className="font-bold text-sm mb-1">{it.title}</h3>
                  <p className="text-xs text-muted leading-relaxed">{it.body}</p>
                </article>
              ))}
            </div>
          ))}
        </div>
      </div>

      {pages > 1 && (
        <div className="flex items-center justify-center gap-2 mt-3">
          {/* جهت فلش با جهت خواندن عوض می‌شود: در فارسی «قبلی» به راست
              اشاره می‌کند و در انگلیسی به چپ. بدون این، هر دو فلش در
              حالت انگلیسی رو به داخل بودند و بی‌معنا. */}
          <button className="btn btn-sm" onClick={() => go(idx - 1)} aria-label={isFa ? "قبلی" : "Previous"}><Icon name={isFa ? 'chevronRight' : 'chevronLeft'} size={15} /></button>
          <div className="flex gap-1" role="tablist">
            {Array.from({ length: pages }, (_, p) => (
              <button key={p} role="tab" aria-selected={p === idx} aria-label={isFa ? `صفحهٔ ${p + 1}` : `Page ${p + 1}`} onClick={() => go(p)}
                style={{
                  width: p === idx ? 22 : 8, height: 8, borderRadius: 99, border: 'none', cursor: 'pointer',
                  background: p === idx ? 'rgb(var(--accent))' : 'rgb(var(--text-2) / .4)', transition: 'width .3s, background .3s',
                }} />
            ))}
          </div>
          <button className="btn btn-sm" onClick={() => go(idx + 1)} aria-label={isFa ? "بعدی" : "Next"}><Icon name={isFa ? 'chevronLeft' : 'chevronRight'} size={15} /></button>
        </div>
      )}
    </div>
  );
}
