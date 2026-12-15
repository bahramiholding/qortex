/* next/link و next/navigation با History API — مسیریاب واقعی‌نمای کنسول در پیش‌نمایش. */
import React, { useSyncExternalStore } from 'react';
const subs = new Set<() => void>();
const emit = () => subs.forEach((f) => f());
window.addEventListener('popstate', emit);
const snapshot = () => location.pathname + location.search;
const sub = (f: () => void) => { subs.add(f); return () => { subs.delete(f); }; };
export function navigate(to: string, replace = false) {
  const u = new URL(to, location.origin);
  if (u.origin !== location.origin) { location.href = to; return; }
  (replace ? history.replaceState : history.pushState).call(history, null, '', u.pathname + u.search + u.hash);
  window.scrollTo({ top: 0 });
  emit();
}
(window as any).__nav = navigate;
const useLoc = () => useSyncExternalStore(sub, snapshot, snapshot);
const router = { push: (u: string) => navigate(u), replace: (u: string) => navigate(u, true), back: () => history.back(), refresh: () => emit(), prefetch() {} };
export const useRouter = () => router;
export const usePathname = () => useLoc().split('?')[0];
export const useSearchParams = () => new URLSearchParams(useLoc().split('?')[1] ?? '');
export const useParams = () => (window as any).__params ?? {};
export const notFound = () => { throw new Error('NEXT_NOT_FOUND'); };
export const redirect = (u: string) => navigate(u, true);
export default function Link({ href, children, onClick, prefetch: _p, replace, ...rest }: any) {
  const h = typeof href === 'string' ? href : (href?.pathname ?? '#');
  return <a href={h} {...rest} onClick={(e) => {
    onClick?.(e);
    if (e.defaultPrevented || e.metaKey || e.ctrlKey || rest.target === '_blank' || /^https?:/.test(h) || h.startsWith('#')) return;
    e.preventDefault(); navigate(h, !!replace);
  }}>{children}</a>;
}
