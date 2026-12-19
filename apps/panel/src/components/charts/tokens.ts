'use client';
/* حل رنگ از متغیرهای CSS — Recharts رنگ را به‌صورت attribute روی SVG
   می‌گذارد و attribute هیچ‌وقت var() را نمی‌فهمد (همان تله‌ای که در دمو
   باعث می‌شد اولین برش دونات مشکی رسم شود). پس یک‌بار مقدار محاسبه‌شده
   را می‌خوانیم و به نمودار می‌دهیم — و با عوض‌شدن تم دوباره. */
import { useEffect, useState } from 'react';

export interface ChartTokens {
  accent: string; accent2: string; primary: string;
  success: string; danger: string; warning: string;
  text0: string; text1: string; text2: string; line: string; bg1: string;
  palette: string[];
}

/* پالت رسته‌ای — ثابت، اعتبارسنجی‌شده، و مستقل از تم.

   چرا ثابت و نه ساخته‌شده از توکن‌های تم: پالت قبلی از --primary و
   رنگ‌های وضعیت ساخته می‌شد. --primary سرمه‌ای «11 26 51» است؛ روی
   پس‌زمینهٔ تیره عملاً سیاهِ نامرئی می‌شد — همان «نمودارهای سیاه» که
   گزارش شد. اعتبارسنجی رسمی، پالت قبلی را در ۴ بررسی از ۵ رد کرد:
   دو رنگ خارج باند روشنایی/خاکستری، و جفت #16A2B8↔#8E7CC3 حتی برای
   دید عادی تفکیک‌ناپذیر (ΔE ۱۴.۵ زیر کف ۱۵).

   این هشت رنگ روی هر دو سطح (روشن #FBFCFD و تیره #131D33) هر پنج
   بررسی را پاس می‌کنند: باند روشنایی، کف اشباع، جدایی کوری رنگ
   (بدترین مجاور ΔE ۱۲.۸)، کف دید عادی (۲۰.۳)، و کنتراست.
   ⚠️ هر تغییری در این آرایه باید دوباره اعتبارسنجی شود؛ ترتیب هم مهم
   است چون بررسی روی جفت‌های *مجاور* انجام می‌شود.

   رنگ‌های وضعیت (success/danger/warning) عمداً بیرون این پالت‌اند —
   رزرو شده برای معنا، نه برای «سری چهارم». */
export const CATEGORICAL: readonly string[] = [
  '#ac9300', '#6254dd', '#b15000', '#b16af1',
  '#c51f5d', '#00a2b7', '#f24e71', '#a336ae',
];

const FALLBACK: ChartTokens = {
  accent: '#1E6BFF', accent2: '#22C8FF', primary: '#1D3B66',
  success: '#2ECC71', danger: '#E74C3C', warning: '#F39C12',
  text0: '#0F172A', text1: '#475569', text2: '#94A3B8', line: '#E6EDF5', bg1: '#FFFFFF',
  palette: [...CATEGORICAL],
};

function readVar(cs: CSSStyleDeclaration, name: string, fallback: string): string {
  const raw = cs.getPropertyValue(name).trim();
  if (!raw) return fallback;
  // توکن‌ها به شکل «11 26 51» ذخیره شده‌اند تا با rgb(x / alpha) کار کنند
  return /^[\d\s.]+$/.test(raw) ? `rgb(${raw})` : raw;
}

export function readChartTokens(): ChartTokens {
  if (typeof window === 'undefined') return FALLBACK;
  const cs = getComputedStyle(document.documentElement);
  const accent = readVar(cs, '--accent', FALLBACK.accent);
  const accent2 = readVar(cs, '--accent-2', FALLBACK.accent2);
  const primary = readVar(cs, '--primary', FALLBACK.primary);
  const success = readVar(cs, '--success', FALLBACK.success);
  const danger = readVar(cs, '--danger', FALLBACK.danger);
  const warning = readVar(cs, '--warning', FALLBACK.warning);
  return {
    accent, accent2, primary, success, danger, warning,
    text0: readVar(cs, '--text-0', FALLBACK.text0),
    text1: readVar(cs, '--text-1', FALLBACK.text1),
    text2: readVar(cs, '--text-2', FALLBACK.text2),
    line: readVar(cs, '--line', FALLBACK.line),
    bg1: readVar(cs, '--bg-1', FALLBACK.bg1),
    palette: [...CATEGORICAL],
  };
}

export function useChartTokens(): ChartTokens {
  const [tokens, setTokens] = useState<ChartTokens>(FALLBACK);
  useEffect(() => {
    const update = () => setTokens(readChartTokens());
    update();
    // تم/رنگ که عوض شود، data-theme یا style روی <html> تغییر می‌کند
    const obs = new MutationObserver(update);
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'style'] });
    return () => obs.disconnect();
  }, []);
  return tokens;
}

/** رنگ نیمه‌شفاف از یک توکن — هم `rgb(r g b)` را می‌فهمد هم `#rrggbb`.

    چرا لازم شد: جاهایی `${tk.accent}12` نوشته شده بود، یعنی ترفندِ
    چسباندن آلفا به هگز. ولی readVar برای توکن‌های عددی `rgb(212 175 55)`
    برمی‌گرداند نه هگز، پس نتیجه `"rgb(212 175 55)12"` می‌شد — رنگِ
    نامعتبر. SVG رنگ نامعتبر را **سیاه** رسم می‌کند، و چون این مقدار
    روی مستطیلِ زیرِ موس (cursor نمودار) و پس‌زمینهٔ گیج بود، نمودار
    با رفتن موس رویش سیاه می‌شد. */
export function alpha(color: string, a: number): string {
  const c = (color ?? '').trim();
  const m = /^rgba?\(([^)]+)\)$/i.exec(c);
  if (m) {
    // هم «212 175 55» و هم «212, 175, 55» و هم فرم دارای آلفا
    const nums = m[1].split(/[\s,/]+/).filter(Boolean).slice(0, 3);
    if (nums.length === 3) return `rgb(${nums.join(' ')} / ${a})`;
  }
  if (/^#([0-9a-f]{6}|[0-9a-f]{3})$/i.test(c)) {
    const h = c.slice(1);
    const full = h.length === 3 ? h.split('').map((x) => x + x).join('') : h;
    const [r, g, b] = [0, 2, 4].map((i) => parseInt(full.slice(i, i + 2), 16));
    return `rgb(${r} ${g} ${b} / ${a})`;
  }
  return c; // رنگ نام‌دار یا ناشناخته — دست‌نخورده برگردان
}
