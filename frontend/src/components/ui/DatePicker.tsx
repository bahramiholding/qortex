'use client';
/* انتخابگر تاریخ — شمسی در فارسی، میلادی در انگلیسی.

   چرا کامپوننت اختصاصی و نه <input type="date">: تقویمِ بومیِ مرورگر
   همیشه میلادی است و زبانش را از تنظیمات سیستم می‌گیرد، نه از زبان
   برنامه. کاربر فارسی «۱۴۰۵/۰۶/۰۳» می‌خواهد، نه «2026-08-25».

   مقدارِ ذخیره‌شده همیشه ISO میلادی («YYYY-MM-DD») می‌ماند — همان چیزی
   که بک‌اند و اکسل می‌فهمند. فقط *نمایش* عوض می‌شود. */
import { useEffect, useMemo, useRef, useState } from 'react';
import { Icon } from './Icon';
import { useI18n } from '@/lib/i18n';
import {
  GREGORIAN_WEEKDAYS, JALALI_MONTHS, JALALI_WEEKDAYS,
  fromIsoDate, fromJalaliParts, jalaliFirstWeekday, jalaliMonthLength,
  toFaDigits, toIsoDate, toJalaliParts,
} from '@/lib/format';

const GREG_MONTHS = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
];

export function DatePicker({ value, onChange, id, disabled, ariaLabel }: {
  value?: string | null;
  onChange: (iso: string) => void;
  id?: string;
  disabled?: boolean;
  ariaLabel?: string;
}) {
  const { lang, t } = useI18n();
  const fa = lang === 'fa';
  const [open, setOpen] = useState(false);
  const boxRef = useRef<HTMLDivElement>(null);

  const selected = useMemo(() => fromIsoDate(value ?? ''), [value]);

  /* ماهِ در حال نمایش — مستقل از مقدار انتخابی، تا کاربر بتواند بگردد
     بدون اینکه چیزی انتخاب کند. */
  const [cursor, setCursor] = useState(() => selected ?? new Date());
  useEffect(() => { if (selected) setCursor(selected); }, [selected]);

  // بستن با کلیک بیرون یا Esc
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false); };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  const label = useMemo(() => {
    if (!selected) return '';
    if (fa) {
      const { jy, jm, jd } = toJalaliParts(selected);
      return toFaDigits(`${jy}/${String(jm).padStart(2, '0')}/${String(jd).padStart(2, '0')}`);
    }
    return toIsoDate(selected);
  }, [selected, fa]);

  /* شبکهٔ روزها — هر دو تقویم یک ساختار می‌دهند تا رندر یکی بماند */
  const grid = useMemo(() => {
    if (fa) {
      const { jy, jm } = toJalaliParts(cursor);
      const len = jalaliMonthLength(jy, jm);
      const pad = jalaliFirstWeekday(jy, jm);
      return {
        title: `${JALALI_MONTHS[jm - 1]} ${toFaDigits(jy)}`,
        weekdays: JALALI_WEEKDAYS,
        pad,
        days: Array.from({ length: len }, (_, i) => ({
          n: i + 1,
          date: fromJalaliParts({ jy, jm, jd: i + 1 }),
        })),
      };
    }
    const y = cursor.getUTCFullYear();
    const m = cursor.getUTCMonth();
    const len = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
    return {
      title: `${GREG_MONTHS[m]} ${y}`,
      weekdays: GREGORIAN_WEEKDAYS,
      pad: new Date(Date.UTC(y, m, 1)).getUTCDay(),
      days: Array.from({ length: len }, (_, i) => ({
        n: i + 1,
        date: new Date(Date.UTC(y, m, i + 1)),
      })),
    };
  }, [cursor, fa]);

  /* سال و ماه از فهرست انتخاب می‌شوند، نه فقط با فلش.

     چرا: با دو فلشِ «ماه قبل/بعد»، رسیدن از امروز به یک تاریخِ چند
     سال پیش ده‌ها کلیک می‌خواست — گزارشِ مالک: «برای انتخاب یک سال
     قدیم مدام باید بک بزنیم». `<select>` بومی با تایپ‌کردن هم جست‌وجو
     می‌شود، پس نیازی به کامپوننت جست‌وجوی جدا نیست. */
  const { curY, curM } = useMemo(() => {
    if (fa) { const { jy, jm } = toJalaliParts(cursor); return { curY: jy, curM: jm }; }
    return { curY: cursor.getUTCFullYear(), curM: cursor.getUTCMonth() + 1 };
  }, [cursor, fa]);

  const years = useMemo(() => {
    const thisYear = fa ? toJalaliParts(new Date()).jy : new Date().getUTCFullYear();
    // ۱۰۰ سال عقب برای تاریخ تولد، ۲۰ سال جلو برای انقضا و سررسید
    const from = Math.min(thisYear - 100, curY);
    const to = Math.max(thisYear + 20, curY);
    return Array.from({ length: to - from + 1 }, (_, i) => from + i);
  }, [fa, curY]);

  const setYM = (y: number, m: number) => {
    setCursor(fa ? fromJalaliParts({ jy: y, jm: m, jd: 1 }) : new Date(Date.UTC(y, m - 1, 1)));
  };

  const shiftMonth = (delta: number) => {
    if (fa) {
      const { jy, jm } = toJalaliParts(cursor);
      let ny = jy, nm = jm + delta;
      if (nm < 1) { nm = 12; ny -= 1; }
      if (nm > 12) { nm = 1; ny += 1; }
      // روز ۱ همیشه وجود دارد؛ طول ماه مقصد مهم نیست
      setCursor(fromJalaliParts({ jy: ny, jm: nm, jd: 1 }));
    } else {
      setCursor(new Date(Date.UTC(cursor.getUTCFullYear(), cursor.getUTCMonth() + delta, 1)));
    }
  };

  const todayIso = toIsoDate(new Date());
  const pick = (d: Date) => { onChange(toIsoDate(d)); setOpen(false); };

  return (
    <div className="relative" ref={boxRef}>
      <button type="button" id={id} disabled={disabled}
        className="input flex items-center justify-between gap-2 w-full text-start"
        onClick={() => setOpen((v) => !v)}
        aria-haspopup="dialog" aria-expanded={open}
        aria-label={ariaLabel ?? t('انتخاب تاریخ')}>
        <span className={label ? 'num' : 'text-muted'} style={{ direction: 'ltr' }}>
          {label || t('انتخاب تاریخ')}
        </span>
        <Icon name="calendar" size={16} className="text-muted" />
      </button>

      {open && (
        <div className="glass-strong p-2 absolute z-50 animate-in"
          style={{ insetInlineStart: 0, top: 'calc(100% + 6px)', minWidth: 292 }}
          role="dialog" aria-label={`${t('تقویم')} — ${grid.title}`}>

          <div className="flex items-center gap-1 mb-2">
            {/* در راست‌چین، «ماه قبل» سمت راست است — از آیکون جهت‌دار
                استفاده می‌کنیم و خودِ چیدمان جهت را می‌رساند. */}
            <button type="button" className="btn btn-ghost btn-icon btn-sm"
              onClick={() => shiftMonth(fa ? 1 : -1)} aria-label={t('ماه قبل')}>
              <Icon name="chevronRight" size={15} />
            </button>

            <select className="select" aria-label={t('ماه')} value={curM}
              onChange={(e) => setYM(curY, Number(e.target.value))}
              style={{ flex: 1, minWidth: 0, height: 30, padding: '2px 6px', fontSize: 12 }}>
              {(fa ? JALALI_MONTHS : GREG_MONTHS).map((mn, i) => (
                <option key={mn} value={i + 1}>{mn}</option>
              ))}
            </select>

            <select className="select num" aria-label={t('سال')} value={curY}
              onChange={(e) => setYM(Number(e.target.value), curM)}
              style={{ width: 78, height: 30, padding: '2px 6px', fontSize: 12 }}>
              {years.map((y) => <option key={y} value={y}>{fa ? toFaDigits(y) : y}</option>)}
            </select>

            <button type="button" className="btn btn-ghost btn-icon btn-sm"
              onClick={() => shiftMonth(fa ? -1 : 1)} aria-label={t('ماه بعد')}>
              <Icon name="chevronLeft" size={15} />
            </button>
          </div>

          <div className="grid" style={{ gridTemplateColumns: 'repeat(7, 1fr)', gap: 2 }}>
            {grid.weekdays.map((w) => (
              <div key={w} className="text-faint text-center" style={{ fontSize: 10, padding: '2px 0' }}>{w}</div>
            ))}
            {Array.from({ length: grid.pad }, (_, i) => <span key={`pad${i}`} />)}
            {grid.days.map(({ n, date }) => {
              const iso = toIsoDate(date);
              const isSel = value === iso;
              const isToday = iso === todayIso;
              return (
                <button key={n} type="button" onClick={() => pick(date)}
                  className="num"
                  style={{
                    padding: '5px 0', borderRadius: 8, fontSize: 12, border: '1px solid transparent',
                    cursor: 'pointer', lineHeight: 1.4,
                    ...(isSel
                      ? { background: 'rgb(var(--accent))', color: '#101010', fontWeight: 700 }
                      : isToday
                        ? { borderColor: 'rgb(var(--accent) / .55)', color: 'rgb(var(--accent-2))' }
                        : { background: 'transparent' }),
                  }}
                  aria-pressed={isSel}>
                  {fa ? toFaDigits(n) : n}
                </button>
              );
            })}
          </div>

          <div className="flex gap-1 mt-2">
            <button type="button" className="btn btn-soft btn-sm flex-1"
              onClick={() => pick(new Date())}>{t('امروز')}</button>
            {value && (
              <button type="button" className="btn btn-ghost btn-sm"
                onClick={() => { onChange(''); setOpen(false); }}>{t('پاک کردن')}</button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
