'use client';
/* کارت‌های پلن، در یک چرخانهٔ لوپ‌دار.

   چرا چرخانه: تعداد پلن‌ها را سوپرادمین تعیین می‌کند و می‌تواند از سه
   بیشتر شود. با شبکهٔ ساده، پلن چهارم و پنجم یا صفحه را دراز می‌کردند
   یا زیر تا می‌افتادند و کسی نمی‌دید که هستند. اینجا کارت‌های کناری
   نیمه‌محو دیده می‌شوند — همان نشانهٔ دیداری که می‌گوید «ادامه دارد».

   چیدمان هر کارت عمداً سه بخشِ جداست، چون گزارش مالک این بود که
   همه‌چیز قاطی است:
     ۱) سرِ کارت  — نام پلن و توضیحش
     ۲) مشخصات و ویژگی‌ها
     ۳) جعبهٔ قیمت — مستطیل جدا، با تخفیف اگر باشد

   واحد پول و «روز» سمت *چپ* عدد می‌نشیند، چون در فارسی «۱۵ میلیون
   ریال» خوانده می‌شود نه «میلیون ریال ۱۵». این با گذاشتن عدد و واحد
   در دو عنصر جدا داخل یک فلکسِ راست‌به‌چپ به‌دست می‌آید — نه با
   چسباندنشان در یک رشته که جهت‌دهی دوطرفه جابه‌جایشان می‌کند. */
import { useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { Icon } from '@/components/ui/Icon';
import type { SiteContent } from '@/lib/site-content';
import type { PublicPlan } from './SiteBody';

export function PlanCarousel({ plans, c, isFa, money, n, tx }: {
  plans: PublicPlan[];
  c: SiteContent;
  isFa: boolean;
  money: (v: number) => string;
  n: (v: number | string) => string;
  tx: (fa: string, en: string) => string;
}) {
  const [visible, setVisible] = useState(3);
  const [idx, setIdx] = useState(0);
  const [paused, setPaused] = useState(false);
  const touchX = useRef<number | null>(null);

  useEffect(() => {
    const calc = () => setVisible(window.innerWidth < 640 ? 1 : window.innerWidth < 1040 ? 2 : 3);
    calc();
    window.addEventListener('resize', calc);
    return () => window.removeEventListener('resize', calc);
  }, []);

  const pages = Math.max(1, Math.ceil(plans.length / visible));
  const go = useCallback((p: number) => setIdx(((p % pages) + pages) % pages), [pages]);

  useEffect(() => { if (idx >= pages) setIdx(0); }, [pages, idx]);

  /* چرخش خودکار فقط وقتی واقعاً چیزی برای چرخاندن هست، و با موس روی
     کارت متوقف می‌شود — وگرنه کاربر وسط خواندن، کارت را از دست می‌دهد. */
  useEffect(() => {
    if (pages < 2 || paused) return;
    const id = setInterval(() => setIdx((v) => (v + 1) % pages), 6000);
    return () => clearInterval(id);
  }, [pages, paused]);

  if (!plans.length) return null;

  return (
    <div onMouseEnter={() => setPaused(true)} onMouseLeave={() => setPaused(false)}
      onTouchStart={(e) => { touchX.current = e.touches[0].clientX; }}
      onTouchEnd={(e) => {
        if (touchX.current == null) return;
        const dx = e.changedTouches[0].clientX - touchX.current;
        if (Math.abs(dx) > 40) go(idx + (dx > 0 === isFa ? 1 : -1));
        touchX.current = null;
      }}>
      <div style={{ overflow: 'hidden' }}>
        <div style={{
          display: 'flex',
          transition: 'transform .45s cubic-bezier(.4,0,.2,1)',
          transform: `translateX(${(isFa ? 1 : -1) * idx * 100}%)`,
        }}>
          {plans.map((p, i) => {
            /* کارت‌هایی که در «صفحهٔ» فعلی نیستند نیمه‌محو می‌شوند —
               دیده می‌شوند تا معلوم باشد ادامه دارد، ولی توجه را
               نمی‌دزدند. */
            const page = Math.floor(i / visible);
            const dim = page !== idx;
            return (
              <div key={p.id} style={{
                flex: `0 0 ${100 / visible}%`, padding: 6, boxSizing: 'border-box',
                opacity: dim ? 0.42 : 1, filter: dim ? 'saturate(.6)' : 'none',
                transition: 'opacity .45s, filter .45s',
              }}>
                <PlanCard plan={p} c={c} money={money} n={n} tx={tx} />
              </div>
            );
          })}
        </div>
      </div>

      {pages > 1 && (
        <div className="flex items-center justify-center gap-2 mt-3">
          <button className="btn btn-sm" onClick={() => go(idx - 1)} aria-label={tx('قبلی', 'Previous')}>
            <Icon name={isFa ? 'chevronRight' : 'chevronLeft'} size={15} />
          </button>
          <div className="flex gap-1" role="tablist">
            {Array.from({ length: pages }, (_, p) => (
              <button key={p} role="tab" aria-selected={p === idx} onClick={() => go(p)}
                aria-label={tx(`صفحهٔ ${p + 1}`, `Page ${p + 1}`)}
                style={{
                  width: p === idx ? 22 : 8, height: 8, borderRadius: 99, border: 'none', cursor: 'pointer',
                  background: p === idx ? 'rgb(var(--accent))' : 'rgb(var(--text-2) / .4)',
                  transition: 'width .3s, background .3s',
                }} />
            ))}
          </div>
          <button className="btn btn-sm" onClick={() => go(idx + 1)} aria-label={tx('بعدی', 'Next')}>
            <Icon name={isFa ? 'chevronLeft' : 'chevronRight'} size={15} />
          </button>
        </div>
      )}
    </div>
  );
}

/* ── یک کارت ─────────────────────────────────────────── */
function PlanCard({ plan, c, money, n, tx }: {
  plan: PublicPlan; c: SiteContent;
  money: (v: number) => string; n: (v: number | string) => string;
  tx: (fa: string, en: string) => string;
}) {
  const L = c.plansSection.labels;
  const buyHref = `/register?next=${encodeURIComponent(`/app/purchase?plan=${plan.id}`)}`;

  const specs: { label: string; value: string; unit?: string }[] = [];
  if (L && plan.maxProposals != null) specs.push({ label: L.proposals, value: money(plan.maxProposals) });
  if (L && plan.maxUsers != null) specs.push({ label: L.users, value: money(plan.maxUsers) });
  if (L && plan.freeProposals) specs.push({ label: L.free, value: n(plan.freeProposals) });
  if (L && plan.durationDays) {
    specs.push({ label: L.duration, value: n(plan.durationDays), unit: tx('روز', 'days') });
  }

  const hasDiscount = plan.oldPrice != null && plan.oldPrice > (plan.price ?? 0);
  const off = hasDiscount
    ? Math.round(((plan.oldPrice! - (plan.price ?? 0)) / plan.oldPrice!) * 100)
    : 0;

  return (
    <article className={`plan-card${plan.isPopular ? ' plan-card-featured' : ''}`}>
      {/* ۱) سرِ کارت — نام، و نوارِ «پیشنهاد ویژه» روی همان خط.

          نوار عمداً هم‌خطِ عنوان است، نه یک خط بالاتر: آن‌طور کارتِ
          ویژه یک خط بلندتر از بقیه می‌شد و تراز به‌هم می‌ریخت.
          کارتِ بی‌نوار جای هم‌ارتفاع نگه می‌دارد — `.plan-ribbon-slot`. */}
      <header className="plan-head">
        <div className="plan-head-row">
          <h3 className="plan-name">{plan.name}</h3>
          {plan.isPopular
            ? <span className="plan-ribbon">{L?.popular ?? tx('پیشنهاد ویژه', 'Most popular')}</span>
            : <span className="plan-ribbon-slot" aria-hidden />}
        </div>
        {plan.description && <p className="plan-desc">{plan.description}</p>}
      </header>

      {/* ۲) مشخصات و ویژگی‌ها */}
      <div className="plan-body">
        {specs.length > 0 && (
          <ul className="plan-specs">
            {specs.map((s) => (
              <li key={s.label}>
                <span className="plan-spec-label">{s.label}</span>
                <span className="money">
                  <span className="num">{s.value}</span>
                  {s.unit && <span className="money-unit">{s.unit}</span>}
                </span>
              </li>
            ))}
          </ul>
        )}

        {plan.features && plan.features.length > 0 && (
          <ul className="plan-features">
            {plan.features.map((f) => (
              <li key={f.key}>
                <span className="plan-tick"><Icon name="check" size={12} /></span>
                <span>{f.label}</span>
              </li>
            ))}
          </ul>
        )}
      </div>

      {/* ۳) جعبهٔ قیمت — مستطیل جدا، پایینِ کارت */}
      <div className="plan-price">
        {hasDiscount && (
          <div className="plan-price-old">
            <span className="money">
              <span className="num">{money(plan.oldPrice!)}</span>
              <span className="money-unit">{tx('میلیون ریال', 'M IRR')}</span>
            </span>
            <span className="plan-off">{n(off)}{tx('٪ تخفیف', '% off')}</span>
          </div>
        )}
        <div className="money plan-price-now">
          <span className="num">{money(plan.price ?? 0)}</span>
          <span className="money-unit">{tx('میلیون ریال', 'M IRR')}</span>
        </div>
        <Link href={buyHref} className="btn btn-primary btn-sm plan-cta">{c.plansSection.ctaLabel}</Link>
      </div>
    </article>
  );
}
