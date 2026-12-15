// zustand حداقلی (create) — store واقعی پروژه (lib/store/app-store.ts) بدون نصب zustand
import { useSyncExternalStore } from 'react';
export function create<T>(init: (set: any, get: () => T) => T): any {
  let state: T;
  const subs = new Set<() => void>();
  const set = (p: any) => { const n = typeof p === 'function' ? p(state) : p; state = { ...state, ...n }; subs.forEach((f) => f()); };
  const get = () => state;
  state = init(set, get);
  const sub = (f: () => void) => { subs.add(f); return () => { subs.delete(f); }; };
  const useStore: any = (sel: (s: T) => any = (s) => s) => useSyncExternalStore(sub, () => sel(state), () => sel(state));
  useStore.getState = get; useStore.setState = set; useStore.subscribe = sub;
  return useStore;
}
