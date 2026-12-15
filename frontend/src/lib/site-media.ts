/* نشانی ویدیو → نشانی قابلِ جاسازی.

   چرا تابع جدا و نه چند خط داخل کامپوننت: مدیر سایت نشانی را از نوار
   آدرس مرورگر کپی می‌کند، و آن نشانی *صفحهٔ تماشا* است نه نشانی
   جاسازی. اگر همان را داخل `<iframe src>` بگذاریم، یوتیوب و آپارات
   با «refused to connect» جواب می‌دهند و کاربر یک مستطیل سفید می‌بیند
   بدون هیچ خطایی که بگوید چه شد.

   شکل‌های واقعی که مدیر ممکن است بچسباند — همه پشتیبانی می‌شوند:
     https://www.youtube.com/watch?v=ID
     https://youtu.be/ID
     https://www.youtube.com/embed/ID          (از قبل درست)
     https://www.aparat.com/v/HASH
     https://www.aparat.com/video/video/embed/videohash/HASH/vt/frame
     https://cdn.example.com/film.mp4          (فایل مستقیم)

   الگویش را از دموی مرجع گرفته‌ایم (`siteEmbed` در
   `demo/dist/qortex-website.html`). */

export type VideoKind = 'embed' | 'file' | 'none';

/** نوع پخش‌کننده‌ای که این نشانی می‌خواهد. */
export function videoKind(url: string | undefined | null): VideoKind {
  const u = (url ?? '').trim();
  if (!u) return 'none';
  return /youtu|aparat/i.test(u) ? 'embed' : 'file';
}

/** نشانی جاسازی. برای فایل مستقیم، همان نشانی برمی‌گردد. */
export function videoEmbedUrl(url: string | undefined | null): string {
  const u = (url ?? '').trim();
  if (!u) return '';
  // بررسی امنیتی v1.5.2 (بند ۷): فقط نشانی http(s) در iframe — «javascript:» یا «data:» اسکریپت در صفحهٔ سایت اجرا می‌کرد
  if (!/^https?:\/\//i.test(u)) return '';

  const yt = u.match(/(?:youtube\.com\/(?:watch\?v=|embed\/)|youtu\.be\/)([\w-]{6,})/i);
  if (yt) return `https://www.youtube.com/embed/${yt[1]}`;

  // نشانی جاسازیِ آپارات از قبل درست است — دوباره نپیچانش
  if (/aparat\.com\/video\/video\/embed\//i.test(u)) return u;
  const ap = u.match(/aparat\.com\/v\/([\w-]+)/i);
  if (ap) return `https://www.aparat.com/video/video/embed/videohash/${ap[1]}/vt/frame`;

  return u;
}

/** دسته‌های موجود در لیست پخش، با «همه» در ابتدا. */
export function playlistCategories(
  videos: { cat?: string }[] | undefined | null,
): string[] {
  const set = new Set<string>();
  for (const v of videos ?? []) set.add(v.cat || 'other');
  return ['all', ...set];
}

/** فیلتر لیست پخش با دسته و جست‌وجوی متنی. اندیس اصلی حفظ می‌شود. */
export function filterPlaylist<T extends { title: string; cat?: string }>(
  videos: T[] | undefined | null,
  cat: string,
  query: string,
): { video: T; index: number }[] {
  const q = (query ?? '').trim().toLowerCase();
  return (videos ?? [])
    .map((video, index) => ({ video, index }))
    .filter(({ video }) => cat === 'all' || (video.cat || 'other') === cat)
    .filter(({ video }) => !q || video.title.toLowerCase().includes(q));
}

/** کد نشان اعتماد (مثل اینماد) — به‌جای درج HTML خام، فقط پیوند و تصویر HTTPS برداشته می‌شود (بند ۷، XSS ذخیره‌شده).
    کد رسمی اینماد «<a href=…><img src=… onclick=…></a>» است؛ پیوند و تصویر کار می‌کنند و onclick/اسکریپت حذف می‌شود. */
export function parseBadgeCode(code: string | undefined | null): { href: string; src: string; alt: string } | null {
  const c = String(code ?? '');
  const attr = (tag: string, name: string) => {
    const m = tag.match(new RegExp(`\\b${name}\\s*=\\s*(?:"([^"]*)"|'([^']*)'|([^\\s>]+))`, 'i'));
    return (m?.[1] ?? m?.[2] ?? m?.[3] ?? '').trim();
  };
  const safe = (u: string) => (/^https:\/\//i.test(u) ? u : '');
  const a = c.match(/<a\b[^>]*>/i)?.[0] ?? '';
  const img = c.match(/<img\b[^>]*>/i)?.[0] ?? '';
  const href = safe(attr(a, 'href'));
  const src = safe(attr(img, 'src'));
  if (!href && !src) return null;
  return { href, src, alt: attr(img, 'alt') };
}
