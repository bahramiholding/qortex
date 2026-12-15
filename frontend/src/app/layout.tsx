import type { Metadata, Viewport } from 'next';
import { headers } from 'next/headers';
import '@/styles/globals.css';
import { Providers } from './providers';

export const metadata: Metadata = {
  title: { default: 'Qortex Plus — طرح تجاری و بودجهٔ سالانه', template: '%s · Qortex Plus' },
  description: 'کورتکس پلاس: تدوین و تحلیل مالی طرح‌های توجیهی و تجاری (ویزارد ۲۱ مرحله‌ای، NPV/IRR/BEP) و بودجهٔ سالانهٔ منابع و مصارف — تصویب، پایش ماهانه، تفریغ و مقایسهٔ چندساله.',
  applicationName: 'Qortex Plus',
  manifest: '/manifest.webmanifest',
  appleWebApp: { capable: true, statusBarStyle: 'black-translucent', title: 'Qortex Plus' },
  formatDetection: { telephone: false },
  icons: { icon: '/icons/icon-192.png', apple: '/icons/icon-192.png' },
  openGraph: { type: 'website', locale: 'fa_IR', siteName: 'Qortex' },
};

export const viewport: Viewport = {
  width: 'device-width', initialScale: 1, maximumScale: 5, viewportFit: 'cover',
  themeColor: [
    { media: '(prefers-color-scheme: light)', color: '#F4F6FA' },
    { media: '(prefers-color-scheme: dark)', color: '#080D1A' },
  ],
};

/* تم را قبل از اولین رنگ‌آمیزی اعمال می‌کنیم تا پرشِ سفید→تیره نبینیم.
   عمداً inline و کوچک است؛ در layout سرور اجرا می‌شود پس هیچ hydration
   mismatch نمی‌سازد چون فقط attribute روی <html> می‌گذارد. */
const THEME_BOOT = `(function(){try{
  var s=JSON.parse(localStorage.getItem('qortex_session_v1')||'null');
  var db=JSON.parse(localStorage.getItem('qortex_state_v1')||'null');
  var a=(s&&db&&db.userSettings&&db.userSettings[s.userId])||{};
  if(a.v!==2&&String(a.accent).toUpperCase()==='D4AF37'&&String(a.accent2).toUpperCase()==='F5B041'){a.accent=null;a.accent2=null;}
  var t=a.theme||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');
  var d=document.documentElement;
  d.setAttribute('data-theme',t);
  var L=a.lang||localStorage.getItem('qortex_lang')||'fa';
  d.setAttribute('lang',L);
  d.setAttribute('dir',(L==='en')?'ltr':'rtl');
  if(a.accent)d.style.setProperty('--accent',hex(a.accent));
  if(a.accent2)d.style.setProperty('--accent-2',hex(a.accent2));
  if(a.primary)d.style.setProperty('--primary',hex(a.primary));
  if(a.fontScale)d.style.setProperty('--font-scale',String(a.fontScale));
  if(a.font)d.style.setProperty('--font-body',"'"+a.font+"'");
  function hex(h){h=String(h).replace('#','');return [parseInt(h.slice(0,2),16),parseInt(h.slice(2,4),16),parseInt(h.slice(4,6),16)].join(' ');}
}catch(e){}})();`;

/* nonce همین پاسخ (src/middleware.ts) — بدون آن، CSP اسکریپت تم را مسدود می‌کند.
   خواندن headers() صفحه‌ها را پویا می‌کند؛ با CSP مبتنی بر nonce ناگزیر است. */
export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const nonce = (await headers()).get('x-nonce') ?? undefined;
  return (
    <html lang="fa" dir="rtl" suppressHydrationWarning>
      <head><script nonce={nonce} dangerouslySetInnerHTML={{ __html: THEME_BOOT }} /></head>
      <body>
        <div className="bg-canvas" aria-hidden />
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
