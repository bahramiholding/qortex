// next/link و next/navigation — مسیریاب ساختگی برای پیش‌نمایش
import React from 'react';
export const pushed: string[] = [];
(window as any).__pushed = pushed;
const router = { push: (u: string) => pushed.push(u), replace: (u: string) => pushed.push(u), back() {}, refresh() {}, prefetch() {} };
export const useRouter = () => router;
export const usePathname = () => (window as any).__path ?? '/app';
export const useSearchParams = () => new URLSearchParams(location.hash.split('?')[1] ?? '');
export const useParams = () => ({});
export const notFound = () => { throw new Error('notFound'); };
export const redirect = (u: string) => pushed.push(u);
export default function Link({ href, children, ...rest }: any) { return <a href={typeof href === 'string' ? href : '#'} {...rest}>{children}</a>; }
