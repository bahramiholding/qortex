'use client';
/* هدر و فوتر سایت.

   هدر: نشان برند در یک سر، ناوبری وسط، ابزارها در سر مقابل — با فاصلهٔ
   واقعی، نه چسبیده به لوگو. روی موبایل ناوبری به کشوی همبرگری می‌رود.

   ناوبری از `navLabel` هر بخش می‌آید نه از `title`: عنوان بخش می‌تواند
   توضیحی و بلند باشد («چه چیزی Qortex را متفاوت می‌کند») ولی همان متن
   در نوار بالا آن‌قدر پهن می‌شود که بقیهٔ آیتم‌ها بیرون می‌افتند.

   زبان: با زدن EN، *محتوا* هم ترجمه می‌شود نه فقط رابط. ترجمه از
   `content.i18n.en` می‌آید که سوپرادمین پرش می‌کند — تا امروز فقط
   کیت رابط انگلیسی می‌شد و متن‌های سایت فارسی می‌ماندند. */
import { createContext, useContext, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { Icon } from '@/components/ui/Icon';
import { I18nProvider } from '@/lib/i18n';
import { BrandMark, BrandWordmark } from './BrandMark';
import type { SiteContent } from '@/lib/site-content';
import { localizeSite, type Lang } from '@/lib/site-i18n';
import { parseBadgeCode } from '@/lib/site-media';

const LANG_KEY = 'qortex_site_lang';
const THEME_KEY = 'qortex_site_theme';

/* محتوای ترجمه‌شده به فرزندان می‌رسد.

   صفحهٔ سایت سرور-رندر است و خودش زبان را نمی‌داند؛ بدنه‌اش یک
   کامپوننت کلاینتی است که از همین‌جا نسخهٔ ترجمه‌شده را می‌گیرد.
   بدون این، زدنِ EN فقط هدر و فوتر را عوض می‌کرد و متنِ خودِ صفحه
   فارسی می‌ماند — چون روی سرور یک بار برای همیشه رندر شده بود. */
const SiteLangContext = createContext<{ lang: Lang; c: SiteContent } | null>(null);
export const useSiteLang = () => useContext(SiteLangContext);

export function SiteChrome({ content, children }: { content: SiteContent; children: React.ReactNode }) {
  const [lang, setLang] = useState<Lang>('fa');
  /* تا وقتی زبانِ ذخیره‌شده خوانده نشده، چیزی *نوشته* نمی‌شود.
     بدون این پرچم، افکتِ نوشتن در همان رندر اول با مقدار پیش‌فرض «fa»
     اجرا می‌شد و انتخابِ ذخیره‌شدهٔ کاربر را پاک می‌کرد — یعنی زبان
     هرگز بین بازدیدها نمی‌ماند. */
  const [restored, setRestored] = useState(false);
  const [open, setOpen] = useState(false);
  /* تم نباید با هر بازگشت به سایت به روشن برگردد.
     نسخهٔ قبل همیشه با `false` شروع می‌کرد، پس کاربری که تیره را
     انتخاب کرده بود، با هر رفرش دوباره صفحهٔ سفید می‌دید. حالا انتخاب
     ذخیره می‌شود و اگر انتخابی نبود، از ترجیح سیستم‌عامل می‌آید. */
  const [dark, setDark] = useState(false);

  /* انتخاب زبان باید بین بازدیدها بماند — کاربر انگلیسی‌زبان نباید هر
     بار دوباره EN بزند. */
  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(LANG_KEY);
      if (saved === 'en' || saved === 'fa') setLang(saved);
    } catch { /* حالت خصوصی */ }
    try {
      const savedTheme = window.localStorage.getItem(THEME_KEY);
      if (savedTheme === 'dark' || savedTheme === 'light') setDark(savedTheme === 'dark');
      else setDark(window.matchMedia('(prefers-color-scheme: dark)').matches);
    } catch { /* حالت خصوصی */ }
    setRestored(true);
  }, []);

  useEffect(() => {
    const d = document.documentElement;
    d.setAttribute('lang', lang);
    d.setAttribute('dir', lang === 'en' ? 'ltr' : 'rtl');
    if (!restored) return;
    // زبان سایت، زبان صفحهٔ ورود/ثبت‌نام همین مرورگر هم می‌شود (lib/i18n › guestLang)
    try { window.localStorage.setItem(LANG_KEY, lang); window.localStorage.setItem('qortex_lang', lang); } catch { /* بی‌اهمیت */ }
  }, [lang, restored]);

  useEffect(() => {
    if (!restored) return;
    document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
    try { window.localStorage.setItem(THEME_KEY, dark ? 'dark' : 'light'); } catch { /* بی‌اهمیت */ }
  }, [dark, restored]);

  // فونت سفارشی سایت — سوپرادمین آپلود می‌کند، اینجا تزریق می‌شود
  useEffect(() => {
    const { baseScale } = content.typography;
    // نام و نشانی فونت درون CSS می‌نشیند؛ نویسه‌هایی که می‌توانند از رشته بیرون بزنند حذف می‌شوند
    const fontFamily = String(content.typography.fontFamily ?? '').replace(/['"\\;{}<>]/g, '').slice(0, 60) || 'Vazirmatn';
    const rawUrl = String(content.typography.fontUrl ?? '');
    const fontUrl = /^(data:(font|application)\/[\w.+-]+;base64,[A-Za-z0-9+/=]+|https:\/\/[^'"\s()]+|\/[^'"\s()]*)$/.test(rawUrl) ? rawUrl : '';
    document.documentElement.style.setProperty('--font-scale', String(baseScale || 1));
    if (!fontUrl) return;
    const id = 'site-font';
    document.getElementById(id)?.remove();
    const style = document.createElement('style');
    style.id = id;
    style.textContent = `@font-face{font-family:'${fontFamily}';src:url('${fontUrl}');font-display:swap}
      body{font-family:'${fontFamily}',Vazirmatn,Tahoma,sans-serif}`;
    document.head.appendChild(style);
  }, [content.typography]);

  /* رنگ برند از پنل می‌آید — تا امروز `theme.accent` ذخیره می‌شد ولی
     هیچ‌جا اعمال نمی‌شد، یعنی تغییر رنگ در پنل هیچ اثری روی سایت نداشت. */
  useEffect(() => {
    const hex = (h?: string) => {
      const v = String(h ?? '').replace('#', '');
      if (!/^[0-9a-f]{6}$/i.test(v)) return null;
      return [0, 2, 4].map((i) => parseInt(v.slice(i, i + 2), 16)).join(' ');
    };
    const d = document.documentElement;
    const a = hex(content.theme.accent);
    const a2 = hex(content.theme.accent2);
    if (a) d.style.setProperty('--accent', a);
    if (a2) d.style.setProperty('--accent-2', a2);
  }, [content.theme.accent, content.theme.accent2]);

  const c = useMemo(() => localizeSite(content, lang), [content, lang]);

  const nav = [
    ['#features', c.features.navLabel || c.features.title],
    ['#plans', c.plansSection.navLabel || c.plansSection.title],
    ['#services', c.services.navLabel || c.services.title],
    ['#media', c.catalog.navLabel || c.catalog.title],
    ['#about', c.about.navLabel || c.about.title],
    ['#contact', c.contact.navLabel || c.contact.title],
  ] as const;

  const tx = (fa: string, en: string) => (lang === 'fa' ? fa : en);

  return (
    <I18nProvider lang={lang}>
      {/* پس‌زمینهٔ فضایی — فقط اگر سوپرادمین روشنش کرده باشد */}
      {c.theme.space !== false && <div className="bg-space" aria-hidden />}

      <div className="min-h-dvh flex flex-col">
        <header className="site-header">
          <div className="site-wrap flex items-center gap-3 py-2">
            <Link href="/" className="flex items-center gap-2 font-extrabold shrink-0" style={{ fontSize: 17 }}>
              {/* لوگوی آپلودی مقدم است؛ وگرنه نشانِ خودِ برند — نه یک
                  آیکون عمومی مثل ستاره که در هر سایتی دیده می‌شود. */}
              {c.brand.logo
                // eslint-disable-next-line @next/next/no-img-element
                ? <img src={c.brand.logo} alt={c.brand.name} style={{ height: c.brand.logoHeight ?? 30, width: 'auto' }} />
                : <>
                    <BrandMark size={c.brand.logoHeight ?? 30} title={c.brand.name} />
                    <span className="brand-wordmark">{c.brand.name}</span>
                  </>}
            </Link>

            {/* فاصلهٔ عمدی — ناوبری نباید به لوگو بچسبد */}
            <nav className="hidden lg:flex gap-1 flex-1" style={{ marginInlineStart: 20 }}>
              {nav.map(([href, label]) => <a key={href} href={href} className="btn btn-ghost btn-sm">{label}</a>)}
            </nav>
            <div className="flex-1 lg:hidden" />

            <div className="flex items-center gap-1 shrink-0">
              <button className="topbar-btn" onClick={() => setLang(lang === 'fa' ? 'en' : 'fa')}
                aria-label={tx('تغییر زبان', 'Change language')} title={tx('English', 'فارسی')}>
                <span className="en font-bold" data-i18n-skip style={{ fontSize: 11 }}>{lang === 'fa' ? 'EN' : 'فا'}</span>
              </button>
              <button className="topbar-btn" onClick={() => setDark((v) => !v)}
                aria-label={tx('تغییر تم', 'Toggle theme')}>
                <Icon name={dark ? 'sun' : 'moon'} size={16} />
              </button>
              <Link href="/register" className="btn btn-primary btn-sm">{tx('ثبت‌نام', 'Sign up')}</Link>
              <Link href="/login" className="btn btn-sm hidden sm:inline-flex">{tx('ورود', 'Log in')}</Link>
              <button className="topbar-btn lg:hidden" onClick={() => setOpen((v) => !v)}
                aria-label={tx('منو', 'Menu')} aria-expanded={open}>
                <Icon name={open ? 'x' : 'menu'} size={18} />
              </button>
            </div>
          </div>

          {open && (
            <nav className="site-wrap lg:hidden grid gap-1 pb-2 animate-in">
              {nav.map(([href, label]) => (
                <a key={href} href={href} className="btn btn-ghost justify-start" onClick={() => setOpen(false)}>{label}</a>
              ))}
              <Link href="/login" className="btn btn-ghost justify-start sm:hidden">{tx('ورود', 'Log in')}</Link>
            </nav>
          )}
        </header>

        <main className="flex-1">
          <SiteLangContext.Provider value={{ lang, c }}>{children}</SiteLangContext.Provider>
        </main>
        <SiteFooter content={c} lang={lang} />
      </div>
    </I18nProvider>
  );
}

function SiteFooter({ content, lang }: { content: SiteContent; lang: Lang }) {
  const f = content.footer;
  const hasBadges = (f.badges ?? []).length > 0;

  return (
    <footer style={{ borderTop: '1px solid rgb(var(--line))', marginTop: 24 }}>
      {/* موبایل: بلوک برند یک ردیف کامل، ستون‌های لینک کنار هم در سه ستون (گزارش مالک — فوتر عمودی و نامرتب بود).
          دسکتاپ: برند + ستون‌ها در یک ردیف. چیدمان در globals.css › .site-footer-grid */}
      <div className="site-wrap py-4 site-footer-grid" style={{
          ['--footer-cols' as string]: String(Math.max(1, Math.min(3, f.columns.length))),
          ['--footer-cols-lg' as string]: String(Math.max(1, Math.min(5, f.columns.length))),
        } as React.CSSProperties}>
        <div className="site-footer-brand">
          {/* نام‌نوشت به‌جای نامِ خامِ انگلیسی */}
          <div className="mb-2">
            {content.brand.wordmark
              // eslint-disable-next-line @next/next/no-img-element
              ? <img src={content.brand.wordmark} alt={content.brand.name}
                  style={{ height: content.brand.wordmarkHeight ?? 34, width: 'auto' }} />
              : <BrandWordmark name={content.brand.name} size={content.brand.wordmarkHeight ?? 34} />}
          </div>
          <p className="text-xs text-muted leading-relaxed" style={{ maxWidth: '34ch' }}>{f.about}</p>
          {f.social.length > 0 && (
            <div className="flex gap-1 mt-2">
              {f.social.map((s) => (
                <a key={s.href} href={s.href} className="btn btn-ghost btn-sm" target="_blank" rel="noreferrer">{s.label}</a>
              ))}
            </div>
          )}
        </div>
        {f.columns.map((col) => (
          <div key={col.title} className="site-footer-col">
            <div className="font-bold text-sm mb-2">{col.title}</div>
            <ul className="grid gap-1">
              {col.links.map((l) => (
                <li key={l.href}>
                  <Link href={l.href} className="text-xs text-muted hover:text-accent">{l.label}</Link>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      {/* نشان اعتماد و مجوز — با فاصلهٔ واقعی از نوار کپی‌رایت، نه
          چسبیده به خط پایین (گزارش مالک). */}
      {hasBadges && (
        <div className="site-wrap pt-4 pb-5" style={{ borderTop: '1px solid rgb(var(--line))' }}>
          <div className="flex flex-wrap gap-2 items-center justify-center">
            {f.badges.map((b, i) => {
              const inner = b.img
                // eslint-disable-next-line @next/next/no-img-element
                ? <img src={b.img} alt={b.name} loading="lazy" style={{ height: 66, width: 'auto', borderRadius: 8, display: 'block' }} />
                : <span className="grid place-items-center text-xs text-muted text-center"
                    style={{ height: 66, width: 66, borderRadius: 8, background: 'rgb(var(--text-2) / .1)', padding: 6, lineHeight: 1.5 }}>{b.name}</span>;
              const box = <span className="glass-sm grid place-items-center" style={{ padding: 8 }}>{inner}</span>;
              if (b.code && !b.img) {
                // بند ۷ — HTML خام درج نمی‌شود؛ فقط پیوند و تصویر HTTPS از کد نشان (lib/site-media › parseBadgeCode)
                const pb = parseBadgeCode(b.code);
                if (!pb) return null;
                // eslint-disable-next-line @next/next/no-img-element
                const im = pb.src ? <img src={pb.src} alt={pb.alt || b.name} loading="lazy" referrerPolicy="origin" style={{ height: 66, width: 'auto', display: 'block' }} /> : <span className="text-xs">{b.name}</span>;
                return pb.href
                  ? <a key={i} href={pb.href} target="_blank" rel="noopener nofollow" referrerPolicy="origin" className="glass-sm" style={{ padding: 8 }}>{im}</a>
                  : <span key={i} className="glass-sm" style={{ padding: 8 }}>{im}</span>;
              }
              return b.link
                ? <a key={i} href={b.link} target="_blank" rel="noopener nofollow">{box}</a>
                : <span key={i}>{box}</span>;
            })}
          </div>
          {f.badges.some((b) => b.img || b.code) && f.badgesNote && (
            <p className="text-xs text-muted text-center mt-3">{f.badgesNote}</p>
          )}
        </div>
      )}

      {/* نوار کپی‌رایت — وسط‌چین و بدون تکرار لینک‌های قانونی.
          همان سه لینک در ستون «قانونی» بالای همین فوتر هستند؛ تکرارشان
          اینجا فقط شلوغی بود (گزارش مالک). */}
      <div className="site-wrap py-3 text-xs text-muted text-center"
        style={{ borderTop: '1px solid rgb(var(--line))' }}>
        <span>© {toYear(lang)} — {f.copyright}</span>
        {f.showLegalLinks && (
          <span className="flex gap-2 flex-wrap justify-center mt-1">
            {content.legal.map((p) => (
              <Link key={p.slug} href={`/legal/${p.slug}`} className="hover:text-accent">{p.title}</Link>
            ))}
          </span>
        )}
      </div>
    </footer>
  );
}

const toYear = (lang: Lang) =>
  new Intl.DateTimeFormat(lang === 'fa' ? 'fa-IR-u-ca-persian' : 'en-US', { year: 'numeric' }).format(new Date());
