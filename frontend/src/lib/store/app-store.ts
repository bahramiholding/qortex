'use client';
/* استور مرکزی — نشست، ظاهر و دادهٔ کاری.
   نکته: ظاهر «به‌ازای کاربر» ذخیره می‌شود (تصمیم ۳.۷). قبلاً سراسری بود
   و تم کارشناس روی مدیر سازمان اعمال می‌شد. */
import { useMemo } from 'react';
import { create } from 'zustand';
import { loadState, saveState, resetState, type DB } from './db';
import { localTwin } from '@/lib/auth';
import type { Role } from '@/lib/generated/features';
import type { Lang } from '@/lib/i18n';

/* فونت‌های در دسترس. مقدار = نام خانوادهٔ CSS که در globals.css
   @font-face دارد. «ایران‌سنس» تجاری است و فایلش همراه مخزن نیست؛
   available:false نگهش می‌داریم تا در فهرست دیده شود ولی انتخاب‌ناپذیر
   بماند — و اگر مالک مجوزش را داشت و فایل را گذاشت، فقط همین پرچم
   عوض می‌شود. */
export const FONT_OPTIONS = [
  { key: 'Vazirmatn', label: 'وزیرمتن',   note: 'پیش‌فرض — خوانا و متعادل', available: true },
  { key: 'Estedad',   label: 'استعداد',   note: 'مدرن، برای عنوان‌ها گیرا',  available: true },
  { key: 'Sahel',     label: 'ساحل',      note: 'ساده و فشرده',              available: true },
  { key: 'IRANSansX', label: 'ایران‌سنس', note: 'نیازمند مجوز تجاری',        available: false },
] as const;
export type FontKey = typeof FONT_OPTIONS[number]['key'];

export interface Appearance { theme: 'light' | 'dark'; accent: string; accent2: string; primary: string; fontScale: number; font: FontKey; lang: Lang }
/* رنگ پیش‌فرض = آبی لوگو، همان رنگ سایت (SiteChrome › content.theme). قبلاً پیش‌فرض کنسول طلایی بود و
   سایت در زمان اجرا آبی می‌گذاشت؛ نتیجه: صفحهٔ ورود زرد و پس از ورود آبی (گزارش مالک). */
export const APPEARANCE_DEFAULTS: Appearance = { theme: 'light', accent: '1E6BFF', accent2: '22C8FF', primary: '0B1A33', fontScale: 1, font: 'Vazirmatn', lang: 'fa' };

/** نسخهٔ قالب تنظیمات ظاهر. رکوردهای بی‌نسخه، پیش‌فرض‌های قدیم را هم ذخیره کرده بودند
    (setAppearance کلِ APPEARANCE_DEFAULTS را می‌نوشت) — طلاییِ قدیم انتخاب کاربر نبود. */
export const APPEARANCE_V = 2;
const LEGACY_GOLD = { accent: 'D4AF37', accent2: 'F5B041' };
export function normalizeAppearance(per: Record<string, unknown> | null | undefined): Partial<Appearance> {
  if (!per) return {};
  const out = { ...per } as Record<string, unknown>;
  if (out.v !== APPEARANCE_V && String(out.accent).toUpperCase() === LEGACY_GOLD.accent && String(out.accent2).toUpperCase() === LEGACY_GOLD.accent2) {
    delete out.accent; delete out.accent2;
  }
  delete out.v;
  return out as Partial<Appearance>;
}

/* `userId` شناسهٔ سرور است و `localUserId` قرینه‌اش در دادهٔ محلی.
   تا وقتی همهٔ صفحه‌ها به بک‌اند وصل نشده‌اند این دو یکی نیستند —
   `lib/auth.ts` › localTwin. نشست‌های قدیمیِ localStorage این کلید را
   ندارند، پس همیشه با `?? userId` بخوانش. */
export interface Session { userId: string; localUserId?: string; localOrgId?: string | null; role: Role; orgId: string | null; name: string; email: string; expiresAtMs: number; token: string }

export interface User { id: string; name: string; email: string; role: Role; orgId: string | null; mobile?: string; displayId?: string; isActive?: boolean; twoFactor?: boolean; password?: string }

interface AppState {
  db: DB;
  session: Session | null;
  hydrated: boolean;
  toasts: { id: number; msg: string; type: 'success' | 'error' | 'info' }[];

  hydrate: () => void;
  commit: (mutator: (db: DB) => void) => void;
  setSession: (s: Session | null) => void;
  logout: () => void;
  reset: () => void;

  appearanceFor: (userId: string | null) => Appearance;
  setAppearance: (patch: Partial<Appearance>) => void;

  currentUser: () => User | null;
  grants: () => Record<string, string[]>;
  toast: (msg: string, type?: 'success' | 'error' | 'info') => void;
  dismissToast: (id: number) => void;
}

const SESSION_KEY = 'qortex_session_v1';
/* مرجع ثابت — «?? {}» در انتخابگر یعنی هر رندر یک شیء تازه */
const EMPTY_GRANTS: Record<string, string[]> = {};

export const useAppStore = create<AppState>((set, get) => ({
  db: {},
  session: null,
  hydrated: false,
  toasts: [],

  hydrate: () => {
    if (get().hydrated) return;
    const db = loadState();
    let session: Session | null = null;
    try {
      const raw = localStorage.getItem(SESSION_KEY);
      if (raw) {
        const s = JSON.parse(raw) as Session;
        if (s.expiresAtMs > Date.now()) session = s;
      }
    } catch { /* نشست خراب = بدون نشست */ }
    set({ db, session, hydrated: true });
  },

  commit: (mutator) => {
    const db = structuredClone(get().db);
    mutator(db);
    saveState(db);
    set({ db });
  },

  setSession: (s) => {
    if (typeof window !== 'undefined') {
      if (s) localStorage.setItem(SESSION_KEY, JSON.stringify(s));
      else localStorage.removeItem(SESSION_KEY);
    }
    set({ session: s });
  },

  logout: () => { get().setSession(null); },

  reset: () => { const db = resetState(); get().setSession(null); set({ db }); },

  /* ⚠️ این تابع شیء تازه می‌سازد؛ هرگز مستقیم داخل useAppStore(...) صدا
     زده نشود وگرنه useSyncExternalStore هر رندر یک مرجع تازه می‌بیند و
     React هشدار حلقه می‌دهد. از هوک useAppearance() پایین استفاده کنید. */
  appearanceFor: (userId) => {
    const per = userId ? get().db.userSettings?.[userId] : null;
    return { ...APPEARANCE_DEFAULTS, ...normalizeAppearance(per as Record<string, unknown> | null) };
  },

  setAppearance: (patch) => {
    const { session } = get();
    // زبانِ انتخاب‌شده، زبانِ صفحه‌های ورود/ثبت‌نام همین مرورگر هم می‌شود (lib/i18n › guestLang)
    if (patch.lang) { try { localStorage.setItem('qortex_lang', patch.lang); } catch { /* حالت خصوصی */ } }
    if (!session) return;
    get().commit((db) => {
      db.userSettings = db.userSettings ?? {};
      // فقط آنچه کاربر عوض کرده ذخیره می‌شود؛ بقیه از پیش‌فرض جاری می‌آید (تغییر برند بعدی به همه می‌رسد)
      db.userSettings[session.userId] = { ...normalizeAppearance(db.userSettings[session.userId]), ...patch, v: APPEARANCE_V };
    });
  },

  currentUser: () => {
    const { db, session } = get();
    if (!session) return null;
    return (db.users as User[] | undefined)?.find((u) => u.id === session.userId) ?? null;
  },

  grants: () => get().db.featureGrants ?? EMPTY_GRANTS,

  toast: (msg, type = 'info') => {
    const id = Date.now() + Math.random();
    set((s) => ({ toasts: [...s.toasts, { id, msg, type }] }));
    setTimeout(() => get().dismissToast(id), 4200);
  },
  dismissToast: (id) => set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
}));

/** انتخابگرهای پرکاربرد — همه مرجع پایدار برمی‌گردانند */
export const useSession = () => useAppStore((s) => s.session);
export const useDb = () => useAppStore((s) => s.db);
export const useToast = () => useAppStore((s) => s.toast);
export const useGrants = () => useAppStore((s) => s.db.featureGrants ?? EMPTY_GRANTS);

/** تمی که همین حالا روی صفحه است — پیش از آنکه تنظیمات کاربر برسد.

    چرا لازم شد: `APPEARANCE_DEFAULTS.theme` سخت «light» بود. کاربری که
    تم تیره داشت ولی هنوز تنظیماتش خوانده نشده (یا تازه ثبت‌نام کرده و
    اصلاً تنظیماتی ندارد)، یک‌باره صفحهٔ سفید می‌دید — و همین باعث
    می‌شد تم با هر ورود و بازگشت عوض شود. اسکریپت بوت در layout همان
    اول `data-theme` را درست می‌گذارد؛ اینجا فقط همان را می‌خوانیم تا
    رویش ننویسیم. */
function currentTheme(): Appearance['theme'] {
  if (typeof document === 'undefined') return APPEARANCE_DEFAULTS.theme;
  const attr = document.documentElement.getAttribute('data-theme');
  if (attr === 'dark' || attr === 'light') return attr;
  try {
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  } catch {
    return APPEARANCE_DEFAULTS.theme;
  }
}

/** دامنهٔ دادهٔ محلی — کدام «کاربر» و کدام «سازمان» را در `db` بگردیم.

    نشست از بک‌اند می‌آید و شناسه‌هایش UUID اند؛ دادهٔ محلی هنوز «u1» و
    «o1» است. تا وقتی این صفحه‌ها به API وصل نشده‌اند، فیلترکردن دادهٔ
    محلی با شناسهٔ سرور یعنی «هیچ ردیفی پیدا نشد» — بدون خطا و بدون
    لاگ. تطبیق با ایمیل انجام می‌شود (تنها کلید مشترک) و چون اینجا
    مشتق می‌شود نه ذخیره، نشست‌های قدیمیِ localStorage هم درست
    می‌شوند بی‌آنکه کاربر مجبور به ورود دوباره باشد.

    در حالت mock قرینه خودِ کاربر است، پس هیچ‌چیز عوض نمی‌شود. */
export function useLocalScope(): { userId: string; orgId: string | null } {
  const session = useAppStore((s) => s.session);
  const users = useAppStore((s) => s.db.users) as { id: string; email: string; orgId: string | null }[] | undefined;
  return useMemo(() => {
    if (!session) return { userId: '', orgId: null };
    const twin = localTwin(session.email, users ?? []);
    /* ترتیب مهم است: مقدار صریحِ نشست اول می‌آید چون «سازمان جاری»
       با تعویض سازمان عوض می‌شود و نباید هر بار به سازمانِ خانگیِ
       قرینه برگردد. قرینه فقط برای نشست‌های قدیمی است که این کلیدها
       را ندارند. */
    return {
      userId: session.localUserId ?? twin?.id ?? session.userId,
      orgId: session.localOrgId ?? twin?.orgId ?? session.orgId ?? null,
    };
  }, [session, users]);
}

/** ظاهرِ کاربر جاری — با useMemo تا مرجع فقط با تغییر واقعی عوض شود */
export function useAppearance(): Appearance {
  const userId = useAppStore((s) => s.session?.userId ?? null);
  const settings = useAppStore((s) => (userId ? s.db.userSettings?.[userId] : undefined));
  return useMemo(
    () => {
      const per = normalizeAppearance(settings as Record<string, unknown> | undefined);
      return { ...APPEARANCE_DEFAULTS, theme: per.theme ?? currentTheme(), ...per };
    },
    [settings],
  );
}
