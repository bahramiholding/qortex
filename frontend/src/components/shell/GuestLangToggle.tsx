'use client';
/* انتخاب زبان در صفحه‌های ورود/ثبت‌نام/بازیابی — پیش از ورود، زبان در مرورگر ذخیره می‌شود
   (lib/i18n › guestLang) و پس از ورود پیش‌فرضِ کاربری می‌شود که زبانی انتخاب نکرده. */
import { setGuestLang, useI18n } from '@/lib/i18n';

export function GuestLangToggle() {
  const { lang } = useI18n();
  return (
    <button type="button" className="topbar-btn" style={{ position: 'fixed', top: 12, insetInlineEnd: 12, zIndex: 20 }}
      onClick={() => { setGuestLang(lang === 'fa' ? 'en' : 'fa', true); window.dispatchEvent(new Event('qortex-lang')); }}
      title="Language" aria-label="Language">
      <span className="en font-bold" data-i18n-skip style={{ fontSize: 11 }}>{lang === 'fa' ? 'EN' : 'فا'}</span>
    </button>
  );
}
