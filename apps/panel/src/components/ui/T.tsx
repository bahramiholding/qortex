'use client';
/* <T>متن</T> — ترجمهٔ متن آزاد داخل JSX.
   چرا کامپوننت و نه t(): این یکی در کامپوننت سرور هم کار می‌کند، چون
   خودش مرز کلاینت است. با t() باید هر فایل هوک بگیرد و کامپوننت‌های
   سرور (سایت و صفحات قانونی) می‌شکستند. */
import type React from 'react';
import type { ReactNode } from 'react';
import { useT } from '@/lib/i18n';

export function T({ children }: { children: ReactNode }) {
  const t = useT();
  return <>{typeof children === 'string' ? t(children) : children}</>;
}

/** <Opt> — همان <option> با ترجمهٔ متن. <option> فقط متن می‌پذیرد و <T> درونش «[object Object]» می‌شد؛
    اینجا تکه‌های رشته‌ای جدا ترجمه و به هم چسبانده می‌شوند (کد و عنوانِ دادهٔ کاربر دست نمی‌خورد). */
export function Opt({ children, ...rest }: { children?: ReactNode } & React.OptionHTMLAttributes<HTMLOptionElement>) {
  const t = useT();
  const parts = Array.isArray(children) ? children : [children];
  /* <option> فقط متن می‌پذیرد. فرزندِ عنصر (مثل <T>تا پایان</T>) پیش‌تر با String() به
     «[object Object]» تبدیل می‌شد (منوی ماه صفحهٔ پایش) — حالا متن درونش ترجمه و استفاده می‌شود. */
  const flat = (c: unknown): string => {
    if (typeof c === 'string') return t(c);
    if (typeof c === 'number') return String(c);
    if (c == null || c === false || c === true) return '';
    if (Array.isArray(c)) return c.map(flat).join('');
    if (typeof c === 'object' && c && 'props' in c) return flat((c as { props?: { children?: unknown } }).props?.children);
    return String(c);
  };
  const text = parts.map(flat).join('');
  return <option {...rest}>{text}</option>;
}
