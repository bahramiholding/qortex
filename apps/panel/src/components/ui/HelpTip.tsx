'use client';
/* راهنمای کوتاه کنار یک عنوان نامفهوم.

   چرا لازم شد: عنوان‌هایی مثل «واحد»، «سهم متغیر» یا «حقوق ماهانه» تا
   وقتی توضیح ندارند، هر کاربری یک برداشت می‌کند — و برداشت اشتباه
   مستقیم به عددِ غلط در موتور مالی می‌رسد. گزارش مالک دقیقاً همین بود:
   «واحد» در مواد اولیه معلوم نیست یعنی چه.

   چرا آیکون و نه متنِ همیشه‌دیدنی: در جدول‌های ۱۲ ستونی، یک خط توضیح
   زیر هر سرستون، ارتفاع سرِ جدول را سه برابر می‌کند و خواندن خودِ
   داده را سخت‌تر. توضیح باید در دسترس باشد، نه همیشه جلوی چشم.

   دسترس‌پذیری: هم با موس (hover) هم با صفحه‌کلید (focus) هم با لمس
   (click) باز می‌شود. `title` هم گذاشته می‌شود تا اگر CSS به هر دلیلی
   نرسید، مرورگر خودش متن را نشان دهد — راهنما هرگز نباید ناپدید شود. */
import { useEffect, useId, useRef, useState } from 'react';
import { Icon } from './Icon';

export function HelpTip({ text, size = 13 }: { text: string; size?: number }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const ref = useRef<HTMLSpanElement>(null);

  /* روی لمس، بازکردن با کلیک است و بستن باید با کلیک بیرون کار کند —
     وگرنه حباب تا رفرش صفحه باز می‌ماند و روی داده می‌نشیند. */
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (!ref.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false); };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  if (!text) return null;

  return (
    <span ref={ref} className={`helptip${open ? ' helptip-open' : ''}`}>
      <button type="button" className="helptip-btn" aria-describedby={id} title={text}
        aria-label="راهنما" onClick={() => setOpen((v) => !v)}>
        <Icon name="info" size={size} />
      </button>
      <span className="helptip-bubble" id={id} role="tooltip">{text}</span>
    </span>
  );
}

/** عنوان + راهنما در یک ردیف — الگوی تکرارشونده در جدول‌ها و فرم‌ها */
export function LabelWithHelp({ label, hint }: { label: string; hint?: string | null }) {
  return (
    <span className="inline-flex items-center gap-1" style={{ minWidth: 0 }}>
      <span>{label}</span>
      {hint ? <HelpTip text={hint} /> : null}
    </span>
  );
}
