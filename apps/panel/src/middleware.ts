/* CSP با nonce تازه برای هر درخواست صفحه (src/lib/security/csp.ts).

   Next.js (App Router) nonce را از سرآیند Content-Security-Policyِ همین درخواست می‌خواند و روی
   اسکریپت‌های چارچوب می‌گذارد؛ layout.tsx هم آن را از x-nonce برای اسکریپت تم برمی‌دارد. برای همین
   صفحه‌ها پویا رندر می‌شوند (nonce نمی‌تواند در HTML ایستا باشد). فایل‌های ایستا (_next/static،
   فونت، آیکون، سرویس‌ورکر) از این میان‌افزار نمی‌گذرند. */
import { NextResponse, type NextRequest } from 'next/server';
import { buildCsp, newNonce } from '@/lib/security/csp';

export function middleware(request: NextRequest) {
  if (process.env.NODE_ENV !== 'production') return NextResponse.next();   // HMR در توسعه eval می‌خواهد
  const nonce = newNonce();
  const csp = buildCsp(nonce);
  const requestHeaders = new Headers(request.headers);
  requestHeaders.set('x-nonce', nonce);
  requestHeaders.set('Content-Security-Policy', csp);
  const response = NextResponse.next({ request: { headers: requestHeaders } });
  response.headers.set('Content-Security-Policy', csp);
  return response;
}

export const config = {
  matcher: [
    {
      source: '/((?!api/|_next/static|_next/image|favicon\\.ico|icons/|fonts/|sw\\.js|manifest\\.webmanifest|robots\\.txt|sitemap\\.xml).*)',
      // پیش‌واکشی‌های روتر HTML کامل نیستند و nonce لازم ندارند
      missing: [
        { type: 'header', key: 'next-router-prefetch' },
        { type: 'header', key: 'purpose', value: 'prefetch' },
      ],
    },
  ],
};
