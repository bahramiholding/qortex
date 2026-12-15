'use client';
/* پیوست تیکت — کش آدرس blob، به همان دلیل avatar-store.

   مسیر دانلود پیوست توکن Bearer می‌خواهد و مرورگر روی درخواستِ
   <img src=…> یا <a href=…> هدر نمی‌گذارد. پس فایل را یک بار خودمان
   می‌گیریم و به objectURL تبدیل می‌کنیم.

   چرا کش ماژولی: یک تصویر ممکن است هم در بند گفتگو و هم در نمای
   بزرگ‌شده دیده شود. بدون کش، هر رندر یک درخواست تازه و یک objectURL
   نشتی می‌ساخت.

   objectURL تا پایان عمر صفحه نگه داشته می‌شود — آزادکردنش وقتی هنوز
   کامپوننتی نشانش می‌دهد، تصویر شکسته می‌سازد. با خروج از حساب پاک
   می‌شود تا پیوست‌های کاربر قبلی به نشست بعدی نرسند. */
import { useEffect, useState } from 'react';
import { API_BASE, ensureAccessToken } from './client';
import { ticketsApi } from './endpoints';

type Entry = { url: string | null; failed: boolean };

const cache = new Map<string, Entry>();
const inflight = new Map<string, Promise<string | null>>();
const listeners = new Set<() => void>();

function notify(): void {
  for (const fn of listeners) fn();
}

async function fetchAttachment(ticketId: string, attachmentId: string): Promise<string | null> {
  const at = await ensureAccessToken();
  if (!at) return null;
  try {
    const res = await fetch(`${API_BASE}${ticketsApi.attachmentPath(ticketId, attachmentId)}`, {
      headers: { Authorization: `Bearer ${at}` },
    });
    if (!res.ok) return null;
    return URL.createObjectURL(await res.blob());
  } catch {
    return null;   // آفلاین — به‌جای تصویر، نشان فایل دیده می‌شود
  }
}

function load(ticketId: string, attachmentId: string): void {
  const key = `${ticketId}/${attachmentId}`;
  if (cache.has(key) || inflight.has(key)) return;
  const p = fetchAttachment(ticketId, attachmentId).then((url) => {
    cache.set(key, { url, failed: url === null });
    inflight.delete(key);
    notify();
    return url;
  });
  inflight.set(key, p);
}

/** آدرس محلی یک پیوست. اولین بار می‌گیرد، بعد از کش می‌خواند. */
export function useAttachmentUrl(
  ticketId: string | null | undefined,
  attachmentId: string | null | undefined,
  enabled = true,
): { url: string | null; loading: boolean; failed: boolean } {
  const [, force] = useState(0);

  useEffect(() => {
    const rerender = () => force((n) => n + 1);
    listeners.add(rerender);
    return () => { listeners.delete(rerender); };
  }, []);

  useEffect(() => {
    if (!enabled || !ticketId || !attachmentId) return;
    load(ticketId, attachmentId);
  }, [enabled, ticketId, attachmentId]);

  if (!ticketId || !attachmentId) return { url: null, loading: false, failed: false };
  const key = `${ticketId}/${attachmentId}`;
  const hit = cache.get(key);
  if (!hit) return { url: null, loading: enabled, failed: false };
  return { url: hit.url, loading: false, failed: hit.failed };
}

/** دانلود دستی — بدون کش، چون کاربر می‌خواهد فایل ذخیره شود نه نمایش. */
export async function downloadAttachment(
  ticketId: string, attachmentId: string, filename: string,
): Promise<boolean> {
  const key = `${ticketId}/${attachmentId}`;
  let url = cache.get(key)?.url ?? null;
  if (!url) {
    url = await fetchAttachment(ticketId, attachmentId);
    if (url) {
      cache.set(key, { url, failed: false });
      notify();
    }
  }
  if (!url) return false;

  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  return true;
}

/** هنگام خروج — پیوست‌های کاربر قبلی نباید به نشست بعدی برسند. */
export function resetAttachmentCache(): void {
  for (const { url } of cache.values()) if (url) URL.revokeObjectURL(url);
  cache.clear();
  inflight.clear();
  notify();
}
