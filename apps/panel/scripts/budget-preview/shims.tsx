/* شیم‌های پیش‌نمایش — فقط جای Next.js و store سراسری را می‌گیرند.
   هر چیز دیگری (کیت UI، صفحه‌های بودجه، سرویس، قالب‌بندی، i18n) همان کد واقعی پروژه است. */
import React, { useSyncExternalStore } from 'react';

/* ── مسیریاب درون‌حافظه‌ای (قاب Artifact نشانی را دنبال نمی‌کند) ── */
type Loc = { path: string; query: URLSearchParams };
let loc: Loc = { path: '/app/budget', query: new URLSearchParams() };
const subs = new Set<() => void>();
const emit = () => subs.forEach((f) => f());
export function navigate(to: string) {
  const [p, q] = to.split('?');
  loc = { path: p, query: new URLSearchParams(q ?? '') };
  window.scrollTo({ top: 0 });
  emit();
}
/* برای آزمون خودکار و پیوند مستقیم: window.__qxNavigate('/app/budget/…') */
if (typeof window !== 'undefined') (window as any).__qxNavigate = navigate;
const subscribe = (f: () => void) => { subs.add(f); return () => subs.delete(f); };
export const useLoc = () => useSyncExternalStore(subscribe, () => loc, () => loc);

export const navigation = {
  useRouter: () => ({ push: navigate, replace: navigate, back: () => navigate('/app/budget'), refresh: () => emit() }),
  usePathname: () => useLoc().path,
  useSearchParams: () => useLoc().query,
  useParams: () => {
    const m = useLoc().path.match(/^\/app\/budget\/([^/]+)/);
    return m && !['new', 'settings'].includes(m[1]) ? { id: m[1] } : {};
  },
};

export function Link({ href, children, onClick, ...rest }: any) {
  return (
    <a href={href} {...rest} onClick={(e) => {
      onClick?.(e);
      if (e.defaultPrevented || e.metaKey || e.ctrlKey) return;
      e.preventDefault();
      navigate(href);
    }}>{children}</a>
  );
}

/* ── store حداقلی: فقط اعلان‌ها (toast) که صفحه‌های بودجه لازم دارند ── */
type Toast = { id: number; msg: string; type: 'success' | 'error' | 'info' };
let st = { toasts: [] as Toast[] } as any;
const ssubs = new Set<() => void>();
const setSt = (patch: any) => { st = { ...st, ...patch }; ssubs.forEach((f) => f()); };
st.toast = (msg: string, type: Toast['type'] = 'info') => {
  const id = Date.now() + Math.random();
  setSt({ toasts: [...st.toasts, { id, msg, type }] });
  setTimeout(() => st.dismissToast(id), 4200);
};
st.dismissToast = (id: number) => setSt({ toasts: st.toasts.filter((t: Toast) => t.id !== id) });
export function useAppStore(sel: (s: any) => any) {
  return useSyncExternalStore((f) => { ssubs.add(f); return () => ssubs.delete(f); }, () => sel(st), () => sel(st));
}
useAppStore.getState = () => st;
