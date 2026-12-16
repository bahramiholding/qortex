'use client';
import { useEffect, useState } from 'react';
import { usePathname } from 'next/navigation';
import { I18nProvider, guestLang, takeGuestPick, type Lang } from '@/lib/i18n';
import { useAppStore, useAppearance } from '@/lib/store/app-store';
import { Toaster } from '@/components/shell/Toaster';
import { setSessionLostHandler } from '@/lib/api/client';
import { authMode, verifySession } from '@/lib/api/auth-service';

function hexToRgbTriplet(hex: string): string {
  const h = hex.replace('#', '');
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16) || 0).join(' ');
}

export function Providers({ children }: { children: React.ReactNode }) {
  const hydrate = useAppStore((s) => s.hydrate);
  const hydrated = useAppStore((s) => s.hydrated);
  const appearance = useAppearance();
  const pathname = usePathname();

  /* سایت معرفی ظاهر خودش را دارد.

     ظاهرِ اینجا «تنظیمات کاربرِ کنسول» است. روی سایت عمومی هیچ کاربری
     وارد نشده، پس مقدارش همیشه پیش‌فرض (فارسی/راست‌به‌چپ) بود و روی
     انتخاب زبانِ خودِ بازدیدکننده می‌نوشت — نتیجه: کاربر EN می‌زد،
     محتوا انگلیسی می‌شد، ولی با اولین رفرش جهت صفحه دوباره راست‌به‌چپ
     می‌شد. سایت و کنسول دو دنیای جدا هستند و نباید روی هم بنویسند. */
  const isSite = pathname === '/' || pathname.startsWith('/legal');

  useEffect(() => { hydrate(); }, [hydrate]);

  /* زبان: کاربر واردشده ← تنظیم خودش؛ پیش از ورود ← انتخاب همین مرورگر (qortex_lang).
     کاربری که هنوز زبانی ذخیره نکرده، زبانِ انتخاب‌شده در صفحهٔ ورود را می‌گیرد. */
  const session = useAppStore((s) => s.session);
  const explicitLang = useAppStore((s) => (s.session ? s.db.userSettings?.[s.session.userId]?.lang : undefined));
  const [guest, setGuest] = useState<Lang>('fa');
  useEffect(() => {
    const sync = () => setGuest(guestLang());
    sync();
    window.addEventListener('qortex-lang', sync);
    window.addEventListener('storage', sync);
    return () => { window.removeEventListener('qortex-lang', sync); window.removeEventListener('storage', sync); };
  }, []);
  useEffect(() => {
    if (!hydrated || !session) return;
    // انتخاب صریح در صفحهٔ ورود بر زبان ذخیره‌شده می‌نشیند؛ وگرنه فقط کاربرِ بی‌زبان، زبانِ مهمان را می‌گیرد
    if (takeGuestPick()) { if (explicitLang !== guest) useAppStore.getState().setAppearance({ lang: guest }); return; }
    if (!explicitLang && guest === 'en') useAppStore.getState().setAppearance({ lang: 'en' });
  }, [hydrated, session, explicitLang, guest]);
  const lang: Lang = session ? (explicitLang ?? guest) : guest;

  // اعمال ظاهرِ کاربر جاری روی ریشه (به‌ازای کاربر، نه سراسری — تصمیم ۳.۷)
  useEffect(() => {
    if (!hydrated || isSite) return;
    const d = document.documentElement;
    d.setAttribute('data-theme', appearance.theme);
    d.setAttribute('lang', lang);
    d.setAttribute('dir', lang === 'en' ? 'ltr' : 'rtl');
    d.style.setProperty('--accent', hexToRgbTriplet(appearance.accent));
    d.style.setProperty('--accent-2', hexToRgbTriplet(appearance.accent2));
    d.style.setProperty('--primary', hexToRgbTriplet(appearance.primary));
    d.style.setProperty('--font-scale', String(appearance.fontScale));
    d.style.setProperty('--font-body', `'${appearance.font}'`);
  }, [hydrated, isSite, appearance.theme, lang, appearance.accent, appearance.accent2, appearance.primary, appearance.fontScale, appearance.font]);

  // ثبت سرویس‌ورکر — فقط در پروडاکشن تا در dev کش گمراه‌کننده نسازد
  useEffect(() => {
    if (process.env.NODE_ENV !== 'production' || !('serviceWorker' in navigator)) return;
    navigator.serviceWorker.register('/sw.js').catch(() => { /* نصب‌نشدن PWA نباید اپ را بشکند */ });
  }, []);

  /* نشستِ ذخیره‌شده باید با سرور تأیید شود.

     در حالت api، وجود نشست در localStorage به‌تنهایی معنا ندارد: توکن
     ممکن است منقضی شده یا کاربر روی سرور غیرفعال شده باشد. بدون این
     بررسی، کاربر وارد پنل می‌شود و بعد هر درخواست ۴۰۱ می‌گیرد — یعنی
     «وارد شدم ولی هیچ‌چیز بار نمی‌شود».

     همچنین وقتی کلاینت نشست را از دست‌رفته اعلام می‌کند (۴۰۱ پس از
     تلاش ناموفق برای تازه‌سازی)، همین‌جا کاربر بیرون آورده می‌شود. */
  useEffect(() => {
    if (!hydrated || authMode !== 'api') return;
    let cancelled = false;

    setSessionLostHandler(() => {
      useAppStore.getState().logout();
      if (typeof window !== 'undefined') window.location.href = '/login';
    });

    if (useAppStore.getState().session) {
      verifySession().then((user) => {
        if (!cancelled && !user) useAppStore.getState().logout();
      });
    }

    return () => { cancelled = true; setSessionLostHandler(null); };
  }, [hydrated]);

  return (
    <I18nProvider lang={isSite ? 'fa' : lang}>
      {children}
      <Toaster />
    </I18nProvider>
  );
}
