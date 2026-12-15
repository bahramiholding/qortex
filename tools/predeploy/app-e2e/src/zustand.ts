// zustand حداقلی (create) — store واقعی پروژه (lib/store/app-store.ts) بدون نصب zustand
// subscribe مثل zustand واقعی (state, prevState) می‌دهد؛ startWorkspaceSync به prev.db تکیه دارد.
import { useSyncExternalStore } from 'react';
type L<T> = (s: T, prev: T) => void;
export function create<T>(init: (set: any, get: () => T) => T): any {
  let state: T;
  const subs = new Set<L<T>>();
  const set = (p: any) => {
    const n = typeof p === 'function' ? p(state) : p;
    const prev = state;
    state = { ...state, ...n };
    subs.forEach((f) => f(state, prev));
  };
  const get = () => state;
  state = init(set, get);
  const sub = (f: L<T>) => { subs.add(f); return () => { subs.delete(f); }; };
  const useStore: any = (sel: (s: T) => any = (s) => s) => useSyncExternalStore(sub as any, () => sel(state), () => sel(state));
  useStore.getState = get; useStore.setState = set; useStore.subscribe = sub;
  return useStore;
}
