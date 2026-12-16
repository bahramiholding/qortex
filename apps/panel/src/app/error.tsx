'use client';
/* صفحهٔ خطا.

   نماد قبلی یک مثلث هشدارِ تیزگوشه با رنگ تخت بود که کنار بقیهٔ پوستهٔ
   شیشه‌ای بیگانه می‌زد. حالا یک نشانِ گرادیانی با گوشه‌های نرم است و
   خودِ نویسه هم فارسی است («!» جای exclamation لاتین)، تا با بقیهٔ
   سامانه یک‌دست باشد.

   توجه: overlay قرمز و انگلیسیِ خطا که در حالت توسعه دیده می‌شود مالِ
   خودِ Next.js است و در نسخهٔ production اصلاً نمایش داده نمی‌شود؛
   آنجا همین صفحه بالا می‌آید. */
import { T } from '@/components/ui/T';
import { useEffect } from 'react';
import { Icon } from '@/components/ui/Icon';

export default function GlobalError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => { console.error('[qortex]', error); }, [error]);

  return (
    <div className="min-h-dvh grid place-items-center p-3">
      <div className="glass p-4 text-center" style={{ maxWidth: 460, width: '100%' }}>

        {/* نشان گرادیانی — گوشه‌های نرم، هالهٔ ملایم، بدون لبهٔ تیز */}
        <div className="grid place-items-center mb-3">
          <svg width="76" height="76" viewBox="0 0 76 76" role="img" aria-label="خطا">
            <defs>
              <linearGradient id="err-fill" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stopColor="rgb(var(--danger))" stopOpacity="0.9" />
                <stop offset="100%" stopColor="rgb(var(--warning))" stopOpacity="0.78" />
              </linearGradient>
              <linearGradient id="err-ring" x1="0" y1="0" x2="1" y2="1">
                <stop offset="0%" stopColor="rgb(var(--danger))" stopOpacity="0.45" />
                <stop offset="100%" stopColor="rgb(var(--warning))" stopOpacity="0.2" />
              </linearGradient>
              <filter id="err-glow" x="-40%" y="-40%" width="180%" height="180%">
                <feGaussianBlur stdDeviation="5" result="b" />
                <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
              </filter>
            </defs>

            {/* هالهٔ بیرونی */}
            <rect x="4" y="4" width="68" height="68" rx="26"
              fill="none" stroke="url(#err-ring)" strokeWidth="1.5" opacity="0.7" />
            {/* بدنه — rx بزرگ یعنی گوشهٔ خیلی نرم */}
            <rect x="13" y="13" width="50" height="50" rx="19"
              fill="url(#err-fill)" filter="url(#err-glow)" />
            {/* علامت تعجب فارسی، کشیده و نرم */}
            <rect x="36" y="27" width="4" height="16" rx="2" fill="#fff" opacity="0.96" />
            <circle cx="38" cy="49.5" r="2.6" fill="#fff" opacity="0.96" />
          </svg>
        </div>

        <h1 className="text-lg font-bold mb-1"><T>خطایی رخ داد</T></h1>
        <p className="text-sm text-muted mb-2">
          <T>این صفحه بارگذاری نشد. اگر تکرار شد، شناسهٔ زیر را به پشتیبانی بدهید.</T>
        </p>

        {error.digest && (
          <p className="num text-xs mb-3 glass-sm" style={{ padding: '6px 10px', display: 'inline-block' }}>
            {error.digest}
          </p>
        )}

        <div className="flex gap-2 justify-center flex-wrap">
          <button className="btn btn-primary" onClick={reset}>
            <Icon name="refresh" size={15} /><T>تلاش دوباره</T>
          </button>
          <a className="btn" href="/app/dashboard">
            <Icon name="dashboard" size={15} /><T>بازگشت به داشبورد</T>
          </a>
        </div>
      </div>
    </div>
  );
}
