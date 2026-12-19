'use client';
/* کیت رابط کاربری — همهٔ صفحه‌ها از همین می‌سازند تا ظاهر یکدست بماند
   و تغییر یک تصمیم طراحی، یک‌جا اعمال شود. */
import React, { forwardRef, useEffect, useRef, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react';
import { createPortal } from 'react-dom';
import { Icon } from './Icon';
import { MONEY_UNIT, avatarColor, initials, toFaDigits } from '@/lib/format';
import { useI18n, useT } from '@/lib/i18n';

/* ترجمه در خودِ کیت رابط کاربری.
   چرا اینجا و نه در تک‌تک صفحه‌ها: تقریباً هر رشتهٔ دیده‌شده از یکی از
   همین کامپوننت‌ها رد می‌شود — دکمه، برچسب فیلد، سربرگ جدول، عنوان بخش،
   حالت خالی. با ترجمه در همین ۱۰ نقطه، بدون دست‌زدن به ۴۰ فایل و بدون
   ریسک جابه‌جایی هوک، بیشترِ رابط انگلیسی می‌شود. رشته‌های آزادِ داخل
   متن صفحه‌ها همچنان باید دستی t() بگیرند. */
function useTx() {
  const t = useT();
  return (v: ReactNode): ReactNode => (typeof v === 'string' ? t(v) : v);
}

export { Icon };

/* ── دکمه ─────────────────────────────────────────────── */
type Variant = 'default' | 'primary' | 'soft' | 'ghost' | 'danger';
interface BtnProps extends ButtonHTMLAttributes<HTMLButtonElement> { variant?: Variant; size?: 'sm' | 'md'; icon?: string; loading?: boolean }
export const Button = forwardRef<HTMLButtonElement, BtnProps>(function Button(
  { variant = 'default', size = 'md', icon, loading, children, className = '', disabled, ...rest }, ref) {
  const v = { default: '', primary: 'btn-primary', soft: 'btn-soft', ghost: 'btn-ghost', danger: 'btn-danger' }[variant];
  const tx = useTx();
  return (
    <button ref={ref} className={`btn ${v} ${size === 'sm' ? 'btn-sm' : ''} ${!children ? 'btn-icon' : ''} ${className}`}
      disabled={disabled || loading} {...rest}>
      {loading ? <Icon name="loader" className="animate-spin" size={16} /> : icon ? <Icon name={icon} size={16} /> : null}
      {children ? <span>{tx(children)}</span> : null}
    </button>
  );
});

/* ── سطوح ─────────────────────────────────────────────── */
export function Card({ children, className = '', pad = true, ...rest }:
  Omit<React.HTMLAttributes<HTMLDivElement>, 'children'> & { children: ReactNode; pad?: boolean }) {
  return <div className={`glass ${pad ? 'p-4' : ''} ${className}`} {...rest}>{children}</div>;
}
export function SectionTitle({ icon, title, sub, action }: { icon?: string; title: string; sub?: string; action?: ReactNode }) {
  const tx = useTx();
  return (
    <div className="flex items-start justify-between gap-3 mb-3 flex-wrap">
      <div className="flex items-center gap-2 min-w-0">
        {icon && <span className="text-accent shrink-0"><Icon name={icon} size={20} /></span>}
        <div className="min-w-0">
          <h2 className="text-md font-bold truncate">{tx(title)}</h2>
          {sub && <p className="text-xs text-muted">{tx(sub)}</p>}
        </div>
      </div>
      {action}
    </div>
  );
}

/* ── فرم ──────────────────────────────────────────────── */
export function Field({ label, hint, error, children, className = '' }: { label?: string; hint?: string; error?: string; children: ReactNode; className?: string }) {
  const tx = useTx();
  return (
    <div className={`field ${className}`}>
      {label && <label>{tx(label)}</label>}
      {children}
      {error ? <span className="text-xs text-[rgb(var(--danger))]">{tx(error)}</span> : hint ? <span className="text-xs text-muted">{tx(hint)}</span> : null}
    </div>
  );
}
export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement> & { ltr?: boolean }>(
  function Input({ className = '', ltr, ...rest }, ref) {
    return <input ref={ref} className={`input ${ltr ? 'num text-start' : ''} ${className}`} dir={ltr ? 'ltr' : undefined} {...rest} />;
  });
export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(
  function Textarea({ className = '', ...rest }, ref) {
    return <textarea ref={ref} className={`textarea ${className}`} {...rest} />;
  });
export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(
  function Select({ className = '', children, ...rest }, ref) {
    return <select ref={ref} className={`select ${className}`} {...rest}>{children}</select>;
  });
/* کلید روشن/خاموش.

   `label` متنِ *دیده‌شده* کنار کلید است. `ariaLabel` نامِ دسترس‌پذیر
   است و چیزی رندر نمی‌کند.

   چرا هر دو لازم شد: در شبکهٔ قابلیت‌ها (ویرایشگر پلن و صفحهٔ کلیدهای
   سراسری) نامِ قابلیت از قبل در خودِ کارت نوشته شده و کلید فقط به یک
   نامِ دسترس‌پذیر نیاز دارد. آنجا `label` پاس داده شده بود، پس متنی مثل
   «روشن کردن کاربران و دسترسی‌ها» *داخل* کارت رندر می‌شد، دو-سه خط
   می‌شکست، روی نام قابلیت می‌افتاد و ارتفاع کارت‌ها را نامساوی می‌کرد —
   همان چیزی که گزارش شد: «دکمه‌های پیانویی سر جای خودشان نیستند و
   تداخل دارند». */
export function Switch({ checked, onChange, label, ariaLabel, id }: {
  checked: boolean; onChange: (v: boolean) => void;
  label?: string; ariaLabel?: string; id?: string;
}) {
  const tx = useTx();
  const t = useT();
  return (
    <label className="flex items-center gap-2 cursor-pointer select-none shrink-0" htmlFor={id}>
      <button type="button" id={id} role="switch" aria-checked={checked} className="switch" data-on={checked}
        aria-label={ariaLabel ? t(ariaLabel) : undefined}
        onClick={() => onChange(!checked)} />
      {label && <span className="text-sm">{tx(label)}</span>}
    </label>
  );
}


/** مبلغ با واحد — عدد چپ‌چین، واحد در جریان طبیعی متن.

    چرا کامپوننت و نه رشته: واحد نباید *داخل* span.num بنشیند. آن کلاس
    direction: ltr دارد، پس هر چیزی داخلش — از جمله «میلیون ریال» — به
    راستِ عدد می‌افتد. در متن فارسی واحد باید سمت چپ عدد باشد.

    عدد در span.num جدا می‌ماند (چون رقم‌ها باید چپ‌چین و tabular باشند)
    و واحد بیرونش، در جریان راست‌چین صفحه. */
export function Money({ value, unit, className = '', unitClassName = '', style }: {
  value: ReactNode;
  /** پیش‌فرض «میلیون ریال» — برای درصد یا واحد دیگر پاس بده */
  unit?: string;
  className?: string;
  unitClassName?: string;
  style?: React.CSSProperties;
}) {
  const tx = useTx();
  return (
    <span className={`money ${className}`} style={style}>
      <span className="num">{value}</span>
      <span className={`money-unit ${unitClassName}`}>{tx(unit ?? MONEY_UNIT)}</span>
    </span>
  );
}

/* ── نمایش ────────────────────────────────────────────── */
export function Badge({ tone = 'default', children, dot }: { tone?: 'default' | 'success' | 'danger' | 'warning' | 'accent'; children: ReactNode; dot?: boolean }) {
  const tx = useTx();
  return <span className={`badge ${tone !== 'default' ? `badge-${tone}` : ''} ${dot ? 'badge-dot' : ''}`}>{tx(children)}</span>;
}
export function StatCard({ icon, value, label, tone = 'accent', sub }: { icon: string; value: ReactNode; label: string; tone?: 'accent' | 'success' | 'danger' | 'warning'; sub?: string }) {
  const color = { accent: 'rgb(var(--accent))', success: 'rgb(var(--success))', danger: 'rgb(var(--danger))', warning: 'rgb(var(--warning))' }[tone];
  const tx = useTx();
  return (
    <div className="stat-card animate-in">
      <div className="grid place-items-center rounded-md shrink-0" style={{ width: 44, height: 44, background: `color-mix(in srgb, ${color} 14%, transparent)`, color }}>
        <Icon name={icon} size={22} />
      </div>
      <div className="min-w-0 flex-1">
        <div className="stat-value num truncate" title={String(value)}>{value}</div>
        <div className="text-xs text-muted truncate">{tx(label)}</div>
        {sub && <div className="text-xs" style={{ color }}>{tx(sub)}</div>}
      </div>
    </div>
  );
}
/* آواتار — تصویر کاربر اگر داشته باشد، وگرنه حروف اول نام.

   رکورد کاربر از اول فیلد avatar داشت ولی این کامپوننت هرگز نگاهش
   نمی‌کرد، پس همه حروف اول می‌دیدند. object-fit: cover تصویرِ
   غیرمربع را وسط‌چین می‌برد به‌جای اینکه کشیده یا کج شود. */
export function Avatar({ name, size = 34, id, src }: {
  name: string; size?: number; id?: string; src?: string | null;
}) {
  const common = {
    width: size, height: size,
    // خطِ قاب نسبت به اندازه نازک بماند
    borderWidth: size >= 64 ? 2 : 1,
  } as const;

  if (src) {
    return (
      <span className="avatar-frame shrink-0" style={common} title={name}>
        <img src={src} alt={name} width={size} height={size} />
      </span>
    );
  }
  return (
    <span className="avatar-frame shrink-0 font-bold text-white"
      style={{
        ...common,
        background: avatarColor(id || name),
        fontSize: Math.round(size * 0.36),
        lineHeight: 1,
      }}
      title={name} aria-label={name}>
      {initials(name)}
    </span>
  );
}
export function Empty({ icon = 'inbox', title, hint, action }: { icon?: string; title: string; hint?: string; action?: ReactNode }) {
  const tx = useTx();
  return (
    <div className="grid place-items-center text-center gap-2 py-8 px-4">
      <span className="text-muted opacity-60"><Icon name={icon} size={38} /></span>
      <div className="font-semibold">{tx(title)}</div>
      {hint && <div className="text-sm text-muted max-w-md">{tx(hint)}</div>}
      {action}
    </div>
  );
}
export function Skeleton({ h = 16, w = '100%', className = '' }: { h?: number; w?: number | string; className?: string }) {
  return <div className={`skeleton ${className}`} style={{ height: h, width: w }} />;
}

/* ── جدول ─────────────────────────────────────────────── */
export function Table({ head, children, empty, wide, nowrapHead }: {
  head: ReactNode[]; children: ReactNode; empty?: ReactNode; wide?: boolean; nowrapHead?: boolean;
}) {
  const hasRows = Array.isArray(children) ? children.length > 0 : !!children;
  /* جدول‌های پرستون خودشان عریض می‌شوند و افقی اسکرول می‌خورند، به‌جای
     اینکه ستون‌ها را آن‌قدر فشرده کنند که کلمهٔ فارسی وسط خودش بشکند. */
  const auto = head.length >= 7;
  const tx = useTx();
  return (
    <div className="table-scroll">
      <table className={wide || auto ? 'table-wide' : undefined}>
        <thead><tr>{head.map((h, i) => <th key={i} className={nowrapHead === false ? undefined : 'table-nowrap'}>{tx(h)}</th>)}</tr></thead>
        <tbody>
          {hasRows ? children : <tr><td colSpan={head.length}>{empty ?? <Empty title="موردی نیست" />}</td></tr>}
        </tbody>
      </table>
    </div>
  );
}

/* ── صفحه‌بندی ─────────────────────────────────────────
   یک پیاده‌سازی برای همهٔ فهرست‌ها. سه بار نوشتنش یعنی سه رفتار کمی
   متفاوت، و بعد «چرا در تیکت‌ها فرق می‌کند؟».

   شمارهٔ ردیف عمداً *سراسری* است نه داخل صفحه: در صفحهٔ ۳ باید ۴۱ تا ۶۰
   دیده شود، نه دوباره ۱ تا ۲۰. `rowNumber()` همین را می‌دهد.

   ⚠️ جهت فلش در انگلیسی برعکس می‌شود (تلهٔ ۲۴ در STATUS.md): در فارسی
   «قبلی» فلشِ راست است، در انگلیسی چپ. */

/** شمارهٔ ردیف سراسری — از ۱، نه از صفر. */
export const rowNumber = (page: number, pageSize: number, indexInPage: number) =>
  (page - 1) * pageSize + indexInPage + 1;

/** پنجرهٔ شماره‌های صفحه با «…» — همیشه اول و آخر را نگه می‌دارد. */
export function pageWindow(page: number, pages: number, span = 5): (number | '…')[] {
  if (pages <= span + 2) return Array.from({ length: pages }, (_, i) => i + 1);
  const half = Math.floor(span / 2);
  let from = Math.max(2, page - half);
  const to = Math.min(pages - 1, from + span - 1);
  from = Math.max(2, to - span + 1);
  const out: (number | '…')[] = [1];
  if (from > 2) out.push('…');
  for (let i = from; i <= to; i++) out.push(i);
  if (to < pages - 1) out.push('…');
  out.push(pages);
  return out;
}

export function Pagination({ page, pageSize, total, onPage, className = '' }: {
  page: number; pageSize: number; total: number; onPage: (p: number) => void; className?: string;
}) {
  const { lang } = useI18n();
  const t = useT();
  const fa = lang !== 'en';
  const pages = Math.max(1, Math.ceil(total / Math.max(1, pageSize)));
  const go = (p: number) => onPage(Math.min(pages, Math.max(1, p)));
  const from = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const to = Math.min(total, page * pageSize);
  const n = (v: number) => (fa ? toFaDigits(v) : String(v));

  if (total <= pageSize) {
    return (
      <div className={`text-xs text-muted mt-2 ${className}`}>
        <span className="num">{n(total)}</span> {t('مورد')}
      </div>
    );
  }

  return (
    <div className={`flex items-center justify-between gap-2 flex-wrap mt-2 ${className}`}>
      <div className="text-xs text-muted">
        {t('نمایش')} <span className="num">{n(from)}</span>–<span className="num">{n(to)}</span>{' '}
        {t('از')} <span className="num">{n(total)}</span>
      </div>
      <div className="flex items-center gap-1" role="navigation" aria-label={t('صفحه‌بندی')}>
        <Button size="sm" variant="soft" aria-label={t('صفحهٔ قبلی')} disabled={page <= 1}
          onClick={() => go(page - 1)}>
          <Icon name={fa ? 'chevronRight' : 'chevronLeft'} size={14} />
        </Button>
        {pageWindow(page, pages).map((it, i) => (it === '…' ? (
          <span key={`gap${i}`} className="text-muted px-1">…</span>
        ) : (
          <Button key={it} size="sm" variant={it === page ? 'primary' : 'ghost'}
            aria-current={it === page ? 'page' : undefined}
            aria-label={`${t('صفحهٔ')} ${n(it)}`}
            onClick={() => go(it)}>{n(it)}</Button>
        )))}
        <Button size="sm" variant="soft" aria-label={t('صفحهٔ بعدی')} disabled={page >= pages}
          onClick={() => go(page + 1)}>
          <Icon name={fa ? 'chevronLeft' : 'chevronRight'} size={14} />
        </Button>
      </div>
    </div>
  );
}

/* ── مودال ────────────────────────────────────────────── */
export function Modal({ open, onClose, title, children, footer, wide }: { open: boolean; onClose: () => void; title: string; children: ReactNode; footer?: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  const tx = useTx();

  /* onClose در همهٔ فراخوانی‌ها یک تابع inline است، پس هویتش هر رندر
     عوض می‌شود. وقتی در وابستگی‌های effect بود، effect با *هر* رندر
     دوباره اجرا می‌شد و ref.current.focus() فوکوس را از ورودی می‌دزدید —
     یعنی بعد از هر حرفی که تایپ می‌کردی باید دوباره روی فیلد کلیک
     می‌کردی. نگه‌داشتنش در ref، هم تابع را تازه نگه می‌دارد هم از
     وابستگی‌ها بیرونش می‌برد. */
  const closeRef = useRef(onClose);
  closeRef.current = onClose;

  useEffect(() => {
    if (!open) return;
    // تلهٔ قدیمی: {once:true} روی keydown با «هر» کلیدی می‌بست، نه فقط Esc
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') closeRef.current(); };
    document.addEventListener('keydown', onKey);
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    /* فقط یک بار هنگام باز شدن — نه در هر رندر. اگر خودِ مودال
       ورودیِ autoFocus دارد، آن اولویت دارد و این نباید رویش بنویسد. */
    if (!ref.current?.contains(document.activeElement)) ref.current?.focus();
    return () => { document.removeEventListener('keydown', onKey); document.body.style.overflow = prev; };
  }, [open]);

  if (!open || typeof document === 'undefined') return null;
  return createPortal(
    <div className="fixed inset-0 z-50 grid place-items-center p-4" style={{ background: 'rgb(var(--navy) / .45)', backdropFilter: 'blur(4px)' }}
      onMouseDown={(e) => { if (e.target === e.currentTarget) closeRef.current(); }} role="presentation">
      <div ref={ref} tabIndex={-1} role="dialog" aria-modal="true" aria-label={title}
        className="glass-strong p-4 w-full animate-in max-h-[88dvh] overflow-auto"
        style={{ maxWidth: wide ? 880 : 560 }}>
        <div className="flex items-center justify-between gap-3 mb-3">
          <h3 className="text-lg font-bold">{tx(title)}</h3>
          <Button variant="soft" onClick={onClose} icon="x" aria-label="بستن" />
        </div>
        {children}
        {footer && <div className="flex gap-2 mt-4 flex-wrap">{footer}</div>}
      </div>
    </div>,
    document.body,
  );
}

/* ── تب ───────────────────────────────────────────────── */
export function Tabs({ tabs, active, onChange }: { tabs: { key: string; label: string; icon?: string; badge?: number }[]; active: string; onChange: (k: string) => void }) {
  const tx = useTx();
  const { lang } = useI18n();
  return (
    <div className="flex gap-1 overflow-x-auto scrollbar-none border-b mb-3" style={{ borderColor: 'rgb(var(--line))' }} role="tablist">
      {tabs.map((tb) => (
        <button key={tb.key} role="tab" aria-selected={active === tb.key} onClick={() => onChange(tb.key)}
          className="btn btn-ghost btn-sm relative shrink-0"
          style={active === tb.key ? { color: 'rgb(var(--accent-2))', borderBottom: '2px solid rgb(var(--accent))', borderRadius: 0 } : undefined}>
          {tb.icon && <Icon name={tb.icon} size={14} />}<span>{tx(tb.label)}</span>
          {tb.badge ? <span className="badge badge-accent">{lang === 'fa' ? toFaDigits(tb.badge) : tb.badge}</span> : null}
        </button>
      ))}
    </div>
  );
}

/* ── نوار پیام ────────────────────────────────────────── */
export function Note({ tone = 'info', children }: { tone?: 'info' | 'success' | 'warning' | 'danger'; children: ReactNode }) {
  const c = { info: 'var(--accent)', success: 'var(--success)', warning: 'var(--warning)', danger: 'var(--danger)' }[tone];
  const tx = useTx();
  return (
    <div className="glass-sm p-2 text-sm flex items-start gap-2" style={{ background: `rgb(${c} / .08)`, borderColor: `rgb(${c} / .25)` }}>
      <span style={{ color: `rgb(${c})` }} className="shrink-0 mt-[2px]"><Icon name={tone === 'danger' || tone === 'warning' ? 'alert' : 'info'} size={16} /></span>
      <div className="min-w-0">{tx(children)}</div>
    </div>
  );
}
