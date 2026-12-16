'use client';
/* آدرس تصویر آواتار — یک کش مشترک برای کل برنامه.

   چرا لازم شد: عکس در سرور ذخیره می‌شد ولی آواتار هدر و منو عوض
   نمی‌شد. علتش این بود که پوسته `me.avatar` را از دادهٔ *محلی*
   می‌خواند، در حالی که AvatarPicker روی سرور می‌نوشت. دو منبع حقیقت،
   و هیچ‌کدام از تغییر دیگری خبر نداشت.

   چرا کش ماژولی و نه fetch در هر کامپوننت: آواتار در سه جا همزمان
   دیده می‌شود (منو، تاپ‌بار، پروفایل). بدون کش، هر رندر سه درخواست
   می‌زد و سه objectURL جدا می‌ساخت که هیچ‌کدام آزاد نمی‌شدند.

   objectURL عمداً تا پایان عمر صفحه نگه داشته می‌شود — تصویر آواتار
   چند کیلوبایت است و آزادکردنش وقتی هنوز سه کامپوننت نشانش می‌دهند،
   تصویر شکسته می‌سازد. فقط هنگام جایگزینی یا حذف آزاد می‌شود. */
import { useEffect, useState } from 'react';
import { API_BASE, ensureAccessToken } from './client';

type Entry = { url: string | null; loading: Promise<string | null> | null };

const cache = new Map<string, Entry>();
const listeners = new Set<() => void>();

function notify(): void {
  for (const fn of listeners) fn();
}

async function fetchAvatar(userId: string): Promise<string | null> {
  const at = await ensureAccessToken();
  if (!at) return null;
  try {
    const res = await fetch(`${API_BASE}/user-mgmt/users/${userId}/avatar`, {
      headers: { Authorization: `Bearer ${at}` },
    });
    // ۲۰۴ یعنی کاربر عکس ندارد — حالت عادی، نه خطا. (۴۰۴ هم پذیرفته
    // می‌شود چون سرورهای قدیمی‌تر همان را می‌دادند.)
    if (res.status === 204 || !res.ok) return null;
    const blob = await res.blob();
    // بدنهٔ خالی به objectURL تبدیل نشود — تصویر شکسته می‌سازد
    if (blob.size === 0) return null;
    return URL.createObjectURL(blob);
  } catch {
    return null;   // آفلاین — حروف اول نام نشان داده می‌شود
  }
}

/** آدرس آواتار یک کاربر. اولین بار می‌گیرد، بعد از کش می‌خواند. */
export function useAvatarUrl(userId: string | null | undefined): string | null {
  const [, force] = useState(0);

  useEffect(() => {
    const rerender = () => force((n) => n + 1);
    listeners.add(rerender);
    return () => { listeners.delete(rerender); };
  }, []);

  useEffect(() => {
    if (!userId) return;
    const hit = cache.get(userId);
    if (hit) return;   // یا دارد می‌آید یا آمده

    const loading = fetchAvatar(userId).then((url) => {
      cache.set(userId, { url, loading: null });
      notify();
      return url;
    });
    cache.set(userId, { url: null, loading });
  }, [userId]);

  return userId ? (cache.get(userId)?.url ?? null) : null;
}

/** بعد از آپلود — تصویر تازه را بدون رفت‌وبرگشت به سرور جا بینداز. */
export function setAvatarFromFile(userId: string, file: Blob): void {
  const prev = cache.get(userId)?.url;
  cache.set(userId, { url: URL.createObjectURL(file), loading: null });
  if (prev) URL.revokeObjectURL(prev);
  notify();
}

/** بعد از حذف — برگرد به حروف اول نام. */
export function clearAvatar(userId: string): void {
  const prev = cache.get(userId)?.url;
  cache.set(userId, { url: null, loading: null });
  if (prev) URL.revokeObjectURL(prev);
  notify();
}

/** هنگام خروج — کش کاربر قبلی نباید به نشست بعدی برسد. */
export function resetAvatarCache(): void {
  for (const { url } of cache.values()) if (url) URL.revokeObjectURL(url);
  cache.clear();
  notify();
}
