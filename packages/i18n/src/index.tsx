'use client';
/* i18n با «کلید فارسی» — تصمیم ۳.۸ CLAUDE.md.
   t('داشبورد') نه t('nav.dashboard'). اگر ترجمه نبود، همان فارسی
   برمی‌گردد؛ پس هیچ‌جا undefined دیده نمی‌شود و ترجمه تدریجی کامل
   می‌شود. next-intl عمداً استفاده نشد: کلیدهای فارسیِ دارای فاصله و
   نقطه با ساختار تودرتوی آن نمی‌خواند.

   v1.5.0: t() از موتور مشترک (engine.ts) می‌گذرد — الگوهای عددی/نقل‌قول و شکستن روی جداکننده‌ها — و
   <LiveTranslate> در حالت انگلیسی هر متنی را که از مسیر t() نگذشته (پیام سرور، متن ساخته‌شده با رشته،
   تکهٔ JSX) پیش از نقاشی صفحه ترجمه می‌کند. پیمایش انگلیسی (tools/e2e/ensweep.cjs) هر متن فارسیِ
   باقی‌مانده را گزارش می‌کند. */
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { buildCatalog, translateWith, latinize, hasFa } from '@/lib/i18n/engine';
import { setFormatLang, toFaDigits } from '@/lib/format';

export type Lang = 'fa' | 'en';
export const LANGS: Record<Lang, { label: string; dir: 'rtl' | 'ltr'; locale: string }> = {
  fa: { label: 'فارسی', dir: 'rtl', locale: 'fa-IR' },
  en: { label: 'English', dir: 'ltr', locale: 'en-US' },
};

interface Ctx { lang: Lang; dir: 'rtl' | 'ltr'; t: (fa: string) => string; tf: (fa: string, en: string) => string; d: (s: string | number) => string }
/* ── واژه‌نامهٔ انگلیسی: بارگذاری تنبل ─────────────────────────────
   دیکشنری نهایی = دمو + تکمیل‌های کنسول + بودجه + دیکشنری اصلی (i18n/en.json) — حدود ۴۸۰ کیلوبایت متن.
   پیش‌تر در *همهٔ* صفحه‌ها و برای *همهٔ* کاربران (حتی فارسی‌زبان که هرگز لازمش ندارند) در بستهٔ اول
   بارگذاری و پردازش می‌شد. حالا با import پویا در یک chunk جدا می‌آید و فقط وقتی زبان EN انتخاب شود. */
let CATALOG: ReturnType<typeof buildCatalog> | null = null;
let loading: Promise<void> | null = null;
const listeners = new Set<() => void>();

export function enCatalogReady(): boolean { return CATALOG !== null; }

export function ensureEnCatalog(): Promise<void> {
  if (CATALOG) return Promise.resolve();
  if (!loading) {
    loading = Promise.all([
      import('@/lib/generated/i18n-en'), import('@/lib/generated/i18n-extra'),
      import('@/lib/budget/i18n-en'), import('@/lib/i18n/catalog'),
    ]).then(([a, b, c, d]) => {
      CATALOG = buildCatalog({ ...a.I18N_EN, ...b.I18N_EN_EXTRA, ...c.I18N_EN_BUDGET, ...d.I18N_CATALOG });
      listeners.forEach((f) => f());
    }).catch((e) => { loading = null; throw e; });
  }
  return loading;
}

/** ترجمه بیرون از React (لایهٔ داده، پیام‌های toast، متن نمودار). تا واژه‌نامه نرسیده، همان فارسی
    برمی‌گردد و بارگذاری آغاز می‌شود؛ پس از رسیدن، Provider دوباره رندر می‌کند و LiveTranslate بقیه را ترجمه. */
export function translate(fa: string): string {
  if (!CATALOG) { void ensureEnCatalog(); return fa; }
  return translateWith(CATALOG, fa);
}

/* ── زبان پیش از ورود ──────────────────────────────────────────────
   ظاهر کنسول به‌ازای هر کاربر ذخیره می‌شود؛ صفحه‌های ورود/ثبت‌نام/بازیابی کاربری ندارند، پس زبانشان
   در localStorage مرورگر نگه داشته می‌شود و پس از ورود پیش‌فرضِ کاربری می‌شود که زبانی انتخاب نکرده. */
export const GUEST_LANG_KEY = 'qortex_lang';
export function guestLang(): Lang {
  try { return (typeof window !== 'undefined' && window.localStorage.getItem(GUEST_LANG_KEY) === 'en') ? 'en' : 'fa'; } catch { return 'fa'; }
}
export function setGuestLang(l: Lang, picked = false) {
  try {
    window.localStorage.setItem(GUEST_LANG_KEY, l);
    // انتخاب صریح در صفحهٔ ورود، پس از ورود بر زبان ذخیره‌شدهٔ کاربر هم می‌نشیند (یک‌بار)
    if (picked) window.localStorage.setItem(GUEST_LANG_KEY + '_picked', '1');
  } catch { /* حالت خصوصی */ }
}
/** انتخاب زبانِ صفحهٔ ورود که هنوز روی کاربر ننشسته — خواندن آن را مصرف می‌کند */
export function takeGuestPick(): boolean {
  try {
    const v = window.localStorage.getItem(GUEST_LANG_KEY + '_picked') === '1';
    if (v) window.localStorage.removeItem(GUEST_LANG_KEY + '_picked');
    return v;
  } catch { return false; }
}

/** زبان جاری برای لایهٔ داده (سرآیند X-Lang درخواست‌ها) */
let CURRENT: Lang = 'fa';
export const currentLang = (): Lang => CURRENT;

const I18nContext = createContext<Ctx>({ lang: 'fa', dir: 'rtl', t: (s) => s, tf: (fa) => fa, d: (s) => toFaDigits(s) });

export function I18nProvider({ lang, children }: { lang: Lang; children: ReactNode }) {
  // پیش از رندر فرزندان، تا قالب‌بندی عدد/تاریخ همان زبان را ببیند
  CURRENT = lang; setFormatLang(lang);
  const [ready, setReady] = useState(enCatalogReady());
  useEffect(() => {
    if (lang !== 'en' || ready) return;
    const on = () => setReady(true);
    listeners.add(on);
    void ensureEnCatalog().then(on, () => { /* شبکه قطع: متن فارسی می‌ماند */ });
    return () => { listeners.delete(on); };
  }, [lang, ready]);
  // ready در وابستگی‌هاست تا پس از رسیدن واژه‌نامه همهٔ t()ها دوباره اجرا شوند
  const t = useCallback((fa: string) => (lang === 'en' ? translate(fa) : fa), [lang, ready]); // eslint-disable-line react-hooks/exhaustive-deps
  const tf = useCallback((fa: string, en: string) => (lang === 'en' ? en : fa), [lang]);
  const d = useCallback((s: string | number) => (lang === 'en' ? latinize(String(s)) : toFaDigits(s)), [lang]);
  const value = useMemo(() => ({ lang, dir: LANGS[lang].dir, t, tf, d }), [lang, t, tf, d]);
  return (
    <I18nContext.Provider value={value}>
      <LiveTranslate active={lang === 'en' && ready} />
      {children}
    </I18nContext.Provider>
  );
}

export const useI18n = () => useContext(I18nContext);
/** میان‌بر پرکاربرد: const t = useT() */
export const useT = () => useContext(I18nContext).t;

/** پوشش ترجمه — در تست‌ها استفاده می‌شود تا افت ترجمه دیده شود (پیش از آن: await ensureEnCatalog()) */
export function translationCoverage(keys: string[]): { total: number; translated: number; missing: string[] } {
  const missing = keys.filter((k) => hasFa(translate(k)));
  return { total: keys.length, translated: keys.length - missing.length, missing };
}

/* ── ترجمهٔ زنده ─────────────────────────────────────────────────────
   در انگلیسی، هر گرهٔ متنی و ویژگی placeholder/title/aria-label/alt که فارسی دارد ترجمه می‌شود
   (MutationObserver پیش از نقاشی اجرا می‌شود، پس پرش دیده نمی‌شود). مقدار ورودی‌ها (دادهٔ کاربر)
   و هرچه زیر [data-i18n-skip] است دست نمی‌خورد. با برگشت به فارسی، متن‌های اصلی بازگردانده می‌شوند. */
const ATTRS = ['placeholder', 'title', 'aria-label', 'alt'] as const;
const SKIP_SEL = 'script,style,textarea,[contenteditable="true"],[data-i18n-skip]';
// ویژگی‌ها (placeholder…) روی خودِ textarea هم ترجمه می‌شوند؛ فقط محتوای آن (دادهٔ کاربر) دست نمی‌خورد
const SKIP_ATTR_SEL = 'script,style,[contenteditable="true"],[data-i18n-skip]';

function LiveTranslate({ active }: { active: boolean }) {
  useEffect(() => {
    if (!active || typeof document === 'undefined' || typeof MutationObserver === 'undefined') return;
    const origText = new WeakMap<Text, string>();      // متن اصلی (فارسی) هر گره
    const written = new WeakMap<Text, string>();       // آخرین متنی که خودمان نوشتیم
    const origAttr = new WeakMap<Element, Record<string, string>>();
    const touched = new Set<WeakRef<Node>>();
    const skip = (el: Element | null) => !!el && !!el.closest(SKIP_SEL);
    const skipAttr = (el: Element | null) => !!el && !!el.closest(SKIP_ATTR_SEL);

    const doText = (n: Text) => {
      const v = n.nodeValue ?? '';
      if (written.get(n) === v) return;
      if (!hasFa(v) || skip(n.parentElement)) return;
      const out = translate(v);
      if (out === v) return;
      origText.set(n, v); written.set(n, out); touched.add(new WeakRef(n));
      n.nodeValue = out;
    };
    const doAttrs = (el: Element) => {
      if (skipAttr(el)) return;
      for (const a of ATTRS) {
        const v = el.getAttribute(a);
        if (!v || !hasFa(v)) continue;
        const out = translate(v);
        if (out === v) continue;
        const rec = origAttr.get(el) ?? {};
        rec[a] = v; origAttr.set(el, rec); touched.add(new WeakRef(el));
        el.setAttribute(a, out);
      }
    };
    const walk = (root: Node) => {
      if (root.nodeType === Node.TEXT_NODE) { doText(root as Text); return; }
      if (root.nodeType !== Node.ELEMENT_NODE && root.nodeType !== Node.DOCUMENT_FRAGMENT_NODE) return;
      if (root.nodeType === Node.ELEMENT_NODE) { doAttrs(root as Element); if (skip(root as Element)) return; }
      const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
      let n: Node | null;
      while ((n = w.nextNode())) {
        if (n.nodeType === Node.TEXT_NODE) doText(n as Text);
        else doAttrs(n as Element);
      }
    };
    let lastTitle = '';
    const doTitle = () => {
      const cur = document.title;
      if (cur === lastTitle || !hasFa(cur)) return;
      const out = translate(cur);
      lastTitle = out;
      if (out !== cur) document.title = out;
    };

    walk(document.body); doTitle();
    // پنجره‌های confirm/alert/prompt مرورگر از DOM نمی‌گذرند
    const w = window as unknown as { confirm: (m?: string) => boolean; alert: (m?: unknown) => void; prompt: (m?: string, d?: string) => string | null };
    const orig = { confirm: w.confirm, alert: w.alert, prompt: w.prompt };
    w.confirm = (m?: string) => orig.confirm.call(window, m != null ? translate(String(m)) : m);
    w.alert = (m?: unknown) => orig.alert.call(window, m != null ? translate(String(m)) : m);
    w.prompt = (m?: string, d?: string) => orig.prompt.call(window, m != null ? translate(String(m)) : m, d);
    const mo = new MutationObserver((muts) => {
      for (const m of muts) {
        if (m.type === 'characterData') doText(m.target as Text);
        else if (m.type === 'attributes') doAttrs(m.target as Element);
        else m.addedNodes.forEach(walk);
      }
      doTitle();
    });
    mo.observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: [...ATTRS] });
    const head = document.querySelector('title');
    const mt = head ? new MutationObserver(doTitle) : null;
    if (head && mt) mt.observe(head, { childList: true, characterData: true, subtree: true });

    return () => {
      mo.disconnect(); mt?.disconnect();
      w.confirm = orig.confirm; w.alert = orig.alert; w.prompt = orig.prompt;
      // بازگرداندن متن فارسی — React گره‌هایی را که propsشان عوض نشده دوباره نمی‌نویسد
      for (const ref of touched) {
        const n = ref.deref();
        if (!n) continue;
        if (n.nodeType === Node.TEXT_NODE) {
          const t = n as Text; const o = origText.get(t);
          if (o != null && written.get(t) === t.nodeValue) t.nodeValue = o;
        } else {
          const rec = origAttr.get(n as Element);
          if (rec) for (const [a, v] of Object.entries(rec)) (n as Element).setAttribute(a, v);
        }
      }
    };
  }, [active]);
  return null;
}
