/* CSP دیگر اینجا نیست: با nonce تازه برای هر درخواست در src/middleware.ts ساخته می‌شود
   (src/lib/security/csp.ts). سرآیند ایستای قبلی script-src 'unsafe-inline' داشت. */

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // خروجی standalone برای دیپلوی روی VPS با کمترین حجم
  output: process.env.NEXT_OUTPUT === 'standalone' ? 'standalone' : undefined,
  // v8.3.8 (ممیزی QX-SEC-04): next/image در پروژه به کار نمی‌رود؛ الگوی «هر میزبان https» مسیر
  // /_next/image را به پراکسیِ باز تصویر بدل می‌کرد (درخواست از سرور به هر نشانی + بار CPU تغییر اندازه).
  // بدون remotePatterns، نشانی بیرونی با ۴۰۰ رد می‌شود.
  images: { remotePatterns: [] },
  // Restructure phase 5: shared code lives in packages/ (outside this app); compile it like the app's own files.
  experimental: { externalDir: true },
  async headers() {
    return [
      {
        // سرویس‌ورکر نباید کش شود وگرنه نسخهٔ جدید PWA هرگز نمی‌رسد
        source: '/sw.js',
        headers: [
          { key: 'Cache-Control', value: 'no-cache, no-store, must-revalidate' },
          { key: 'Service-Worker-Allowed', value: '/' },
        ],
      },
      {
        source: '/(.*)',
        headers: [
          { key: 'X-Frame-Options', value: 'SAMEORIGIN' },
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
          { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=(), payment=(), usb=()' },
        ],
      },
    ];
  },
};
export default nextConfig;
