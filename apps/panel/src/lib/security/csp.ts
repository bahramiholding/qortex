/* سیاست امنیت محتوا (CSP) مبتنی بر nonce — هر درخواست صفحه یک nonce تازه (src/middleware.ts).

   پیش از این script-src شامل 'unsafe-inline' بود: هر اسکریپتِ inline که به صفحه تزریق می‌شد
   (XSS ذخیره‌شده، افزونهٔ آلوده) اجرا می‌شد و چون توکن در localStorage بود، نشست را می‌دزدید.
   حالا فقط اسکریپت‌های دارای nonce همین پاسخ (چارچوب Next و THEME_BOOT در layout) و آنچه خودشان
   بار می‌کنند ('strict-dynamic') اجرا می‌شوند؛ رویدادهای inline مثل onerror=… هم بسته‌اند.

   style-src هنوز 'unsafe-inline' دارد: React ویژگیِ style={{…}} را inline می‌نویسد و nonce روی
   ویژگی style اثری ندارد. ریسک CSS-injection در برابر اجرای اسکریپت بسیار کم است. */

export function buildCsp(nonce: string): string {
  return [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'`,
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob: https:",
    "font-src 'self' data: https:",   // فونت سایت از پنل: آپلود (data:) یا نشانی https
    "connect-src 'self'",
    "media-src 'self' blob: https:",
    "frame-src https:",
    "worker-src 'self' blob:",
    "manifest-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'self'",
  ].join('; ');
}

/** nonce تصادفیِ ۱۲۸ بیتی (Base64) — در Edge runtime و مرورگر و Node 20+ کار می‌کند */
export function newNonce(): string {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  let bin = '';
  for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin);
}
