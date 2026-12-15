/* نشان و نام‌نوشت Qortex.

   چرا کد و نه فایل تصویر: تا وقتی مالک لوگوی خودش را آپلود نکرده،
   سایت باید *چیزی که برند است* نشان دهد نه یک آیکون عمومی. تا امروز
   کنار نام، آیکون «ستاره/جرقه» می‌نشست که هیچ ربطی به Qortex نداشت و
   در هر سایتی دیده می‌شود.

   شکل: کاشیِ گرد با گرادیان برند، و داخلش حرف Q سفید به‌همراه دو شیارِ
   کورتکس (شیارهای مغز) — «Qortex» از همین‌جا می‌آید.

   چرا کاشیِ توپر و نه فقط یک حلقهٔ خطی: نسخهٔ خطی در ۳۰ پیکسل شبیه
   ذره‌بین دیده می‌شد — حلقه به‌علاوهٔ یک خطِ مورب، دقیقاً همان شکل
   آیکون جست‌وجوست. زمینهٔ توپر این ابهام را از بین می‌برد و در هر
   اندازه‌ای هم خوانا می‌ماند.

   شناسهٔ گرادیان یکتاست چون نشان چند بار در یک صفحه می‌آید (هدر +
   فوتر) و شناسهٔ تکراری در SVG یعنی همه از تعریفِ اولی رنگ می‌گیرند. */
import { useId } from 'react';

export function BrandMark({ size = 30, title }: { size?: number; title?: string }) {
  const gid = useId().replace(/:/g, '');
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" fill="none"
      role={title ? 'img' : 'presentation'} aria-label={title} aria-hidden={title ? undefined : true}
      className="shrink-0">
      {title ? <title>{title}</title> : null}
      <defs>
        <linearGradient id={`qg-${gid}`} x1="2" y1="2" x2="46" y2="46" gradientUnits="userSpaceOnUse">
          <stop stopColor="rgb(var(--accent))" />
          <stop offset="1" stopColor="rgb(var(--accent-2))" />
        </linearGradient>
      </defs>

      {/* کاشیِ برند */}
      <rect x="1.5" y="1.5" width="45" height="45" rx="12" fill={`url(#qg-${gid})`} />

      {/* حرف Q — دنباله از *داخل* حلقه شروع می‌شود و از لبه‌اش رد
          می‌شود، همان‌طور که در حرف Q واقعی. اگر بیرونِ حلقه شروع شود،
          می‌شود دستهٔ ذره‌بین. */}
      <circle cx="22.5" cy="21.5" r="12" stroke="#fff" strokeWidth="3.8" fill="none" />
      <path d="M25.5 25 L34 33.5" stroke="#fff" strokeWidth="4.6" strokeLinecap="round" />

      {/* دو شیار کورتکس داخل حلقه */}
      <path d="M16.5 24.5c2.3-1 2.3-4.2 5.2-4.2s3 3.2 5.3 2.3" stroke="#fff" strokeWidth="1.8"
        strokeLinecap="round" strokeLinejoin="round" fill="none" opacity=".95" />
      <path d="M16.8 18.4c1.9-1.8 4-1.8 5.5 0s3.6 1.6 5.2 0" stroke="#fff" strokeWidth="1.8"
        strokeLinecap="round" strokeLinejoin="round" fill="none" opacity=".7" />
    </svg>
  );
}

/** نام‌نوشت — نشان + نام برند با فونتِ خودِ برند، برای فوتر */
export function BrandWordmark({ name, size = 34 }: { name: string; size?: number }) {
  return (
    <span className="inline-flex items-center gap-2" style={{ minWidth: 0 }}>
      <BrandMark size={size} title={name} />
      <span className="font-extrabold brand-wordmark" style={{ fontSize: Math.round(size * 0.62) }}>
        {name}
      </span>
    </span>
  );
}
