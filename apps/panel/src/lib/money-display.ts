'use client';
/* کورتکس پلاس — ارز و واحد نمایش مبالغ (ریال، هزار ریال، میلیون ریال، میلیارد ریال، تومان، دلار، …).

   ══ چرا ══
   بودجه و طرح همه‌جا «میلیون ریال» بودند و کاربر نمی‌توانست مثل دمو (detailDisplayCurrency)
   ارز یا واحد را عوض کند. اینجا یک انتخاب برای هر کاربر نگه داشته می‌شود و همهٔ قالب‌بندی‌ها
   (lib/budget/meta.ts › mr، formToParams و…) از همین یک جا ضریب می‌گیرند.

   ══ قاعده ══
   • عدد رسمی همیشه ریال است (سرور). تبدیل فقط برای نمایش و برای ورودیِ فرم‌ها (کاربر به همان واحدی
     تایپ می‌کند که می‌بیند و پیش از ارسال به ریال برمی‌گردد).
   • نرخ ارز از فهرست ارزهای سامانه (db.currencies — در حالت api از سرور به‌روز می‌شود) می‌آید.
   • تومان = ۱۰ ریال (ثابت)؛ ارز خارجی با «نرخ ریالی» همان ارز. */
import { useSyncExternalStore } from 'react';

export type ScaleKey = 'one' | 'thousand' | 'million' | 'billion';
export interface MoneyDisplay { currency: string; scale: ScaleKey }
export interface CurrencyRow { code: string; name: string; rialRate?: number; nameEn?: string }

export const SCALES: { key: ScaleKey; factor: number; fa: string; en: string }[] = [
  { key: 'one', factor: 1, fa: '', en: '' },
  { key: 'thousand', factor: 1e3, fa: 'هزار', en: 'thousand' },
  { key: 'million', factor: 1e6, fa: 'میلیون', en: 'million' },
  { key: 'billion', factor: 1e9, fa: 'میلیارد', en: 'billion' },
];
export const DEFAULT_DISPLAY: MoneyDisplay = { currency: 'IRR', scale: 'million' };

/** ارزهای پایه — اگر فهرست سامانه خالی بود */
export const BASE_CURRENCIES: CurrencyRow[] = [
  { code: 'IRR', name: 'ریال', nameEn: 'IRR', rialRate: 1 },
  { code: 'IRT', name: 'تومان', nameEn: 'Toman', rialRate: 10 },
];
const SHORT_FA: Record<string, string> = { IRR: 'ریال', IRT: 'تومان', USD: 'دلار', EUR: 'یورو', AED: 'درهم', TRY: 'لیر', GBP: 'پوند' };

let current: MoneyDisplay = DEFAULT_DISPLAY;
let currencies: CurrencyRow[] = BASE_CURRENCIES;
let version = 0;
const listeners = new Set<() => void>();
const emit = () => { version++; listeners.forEach((l) => l()); };

/** AppShell هر بار تنظیم کاربر یا فهرست ارز عوض شد صدا می‌زند */
export function configureMoneyDisplay(d: Partial<MoneyDisplay> | null | undefined, list?: CurrencyRow[] | null) {
  const nextList = (list && list.length ? list : BASE_CURRENCIES)
    .filter((c) => c.code && (c.code === 'IRR' || (Number(c.rialRate) > 0)));
  if (!nextList.some((c) => c.code === 'IRR')) nextList.unshift(BASE_CURRENCIES[0]);
  if (!nextList.some((c) => c.code === 'IRT')) nextList.splice(1, 0, BASE_CURRENCIES[1]);
  const next: MoneyDisplay = { ...DEFAULT_DISPLAY, ...(d ?? {}) };
  if (!nextList.some((c) => c.code === next.currency)) next.currency = 'IRR';
  if (!SCALES.some((s) => s.key === next.scale)) next.scale = 'million';
  const changed = next.currency !== current.currency || next.scale !== current.scale
    || JSON.stringify(nextList.map((c) => [c.code, c.rialRate])) !== JSON.stringify(currencies.map((c) => [c.code, c.rialRate]));
  current = next; currencies = nextList;
  if (changed) emit();
}

export const getMoneyDisplay = () => current;
export const displayCurrencies = () => currencies;

/** ریال در هر «یک» واحد نمایش: نرخ ارز × مقیاس */
export function rialPerUnit(d: MoneyDisplay = current): number {
  const rate = d.currency === 'IRR' ? 1 : d.currency === 'IRT' ? 10 : Number(currencies.find((c) => c.code === d.currency)?.rialRate) || 1;
  return rate * (SCALES.find((s) => s.key === d.scale)?.factor ?? 1e6);
}
export const rialToDisplay = (rial: number, d: MoneyDisplay = current) => rial / rialPerUnit(d);
export const displayToRial = (v: number, d: MoneyDisplay = current) => v * rialPerUnit(d);
/** اعشار مناسب: ریال/تومان در مقیاس کوچک بی‌اعشار؛ ارز خارجی و مقیاس‌های بزرگ دو رقم */
export function displayDecimals(d: MoneyDisplay = current): number {
  const local = d.currency === 'IRR' || d.currency === 'IRT';
  if (local) return d.scale === 'billion' ? 2 : 0;
  return 2;
}

/** «میلیون ریال»، «هزار تومان»، «دلار»، «million USD» */
export function moneyUnitLabel(lang: 'fa' | 'en' = 'fa', d: MoneyDisplay = current): string {
  const s = SCALES.find((x) => x.key === d.scale)!;
  if (lang === 'en') {
    const cur = d.currency === 'IRT' ? 'Toman' : d.currency;
    return s.en ? `${s.en} ${cur}` : cur;
  }
  const cur = SHORT_FA[d.currency] ?? currencies.find((c) => c.code === d.currency)?.name ?? d.currency;
  return s.fa ? `${s.fa} ${cur}` : cur;
}
/** کوتاه برای محور نمودار و سرستون: «م.ریال»، «هزار تومان» */
export function moneyUnitShort(lang: 'fa' | 'en' = 'fa', d: MoneyDisplay = current): string {
  if (lang === 'fa' && d.currency === 'IRR' && d.scale === 'million') return 'م.ر';
  return moneyUnitLabel(lang, d);
}

/** React: هر تغییر انتخاب، مصرف‌کننده را دوباره رندر می‌کند */
export function useMoneyDisplay(): MoneyDisplay & { v: number } {
  const v = useSyncExternalStore(
    (cb) => { listeners.add(cb); return () => listeners.delete(cb); },
    () => version, () => 0,
  );
  return { ...current, v };
}
