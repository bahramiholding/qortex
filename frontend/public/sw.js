/* سرویس‌ورکر Qortex
   راهبرد عمدی:
     • ناوبری  → شبکه اول، افت به کش، سپس صفحهٔ آفلاین
       (دادهٔ مالی کهنه بدتر از پیام «آفلاینی» است)
     • دارایی‌های ثابت → کش اول (سریع و کم‌مصرف)
     • درخواست API → هرگز کش نمی‌شود
     • استثنا: خواندن‌های ماژول بودجه (GET /api/v1/budget/*) → شبکه اول و
       در قطعی آخرین پاسخ با سرآیند X-Qortex-Offline تا صفحه نوار «آفلاین —
       آخرین نسخهٔ ذخیره‌شده» نشان دهد. نوشتن هرگز. خروج کاربر این کش را
       پاک می‌کند (CLEAR_BUDGET_CACHE) تا دادهٔ مالی به کاربر بعدی نرسد.
*/
const VERSION = 'qortex-plus-v1.4.2';
const STATIC_CACHE = `${VERSION}-static`;
const PAGE_CACHE = `${VERSION}-pages`;
const BUDGET_CACHE = `${VERSION}-budget`;
const OFFLINE_URL = '/offline';

const PRECACHE = ['/', '/offline', '/manifest.webmanifest', '/icons/icon-192.png'];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(STATIC_CACHE).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => !k.startsWith(VERSION)).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/v1/budget/') && !/\.(xlsx|pdf)$/.test(url.pathname)) {
    event.respondWith(
      fetch(request)
        .then((res) => {
          if (res.ok) { const copy = res.clone(); caches.open(BUDGET_CACHE).then((c) => c.put(request, copy)); }
          return res;
        })
        .catch(() => caches.open(BUDGET_CACHE).then((c) => c.match(request)).then((hit) => {
          if (!hit) return new Response(JSON.stringify({ detail: 'آفلاین هستید و نسخهٔ ذخیره‌شده‌ای از این داده نیست.' }),
            { status: 503, headers: { 'Content-Type': 'application/json' } });
          const h = new Headers(hit.headers); h.set('X-Qortex-Offline', '1');
          return hit.blob().then((b) => new Response(b, { status: hit.status, headers: h }));
        })),
    );
    return;
  }
  if (url.pathname.startsWith('/api/')) return;          // API هرگز کش نشود

  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then((res) => {
          const copy = res.clone();
          caches.open(PAGE_CACHE).then((c) => c.put(request, copy));
          return res;
        })
        .catch(() => caches.match(request).then((hit) => hit || caches.match(OFFLINE_URL))),
    );
    return;
  }

  if (/\.(?:js|css|png|jpg|jpeg|svg|webp|woff2?|ico)$/.test(url.pathname) || url.pathname.startsWith('/_next/static/')) {
    event.respondWith(
      caches.match(request).then((hit) => hit || fetch(request).then((res) => {
        const copy = res.clone();
        caches.open(STATIC_CACHE).then((c) => c.put(request, copy));
        return res;
      })),
    );
  }
});

self.addEventListener('message', (e) => {
  if (e.data === 'SKIP_WAITING') self.skipWaiting();
  if (e.data === 'CLEAR_BUDGET_CACHE') e.waitUntil(caches.delete(BUDGET_CACHE));
});
