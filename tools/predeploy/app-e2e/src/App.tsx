/* کل برنامه (سایت، ورود/ثبت‌نام، کنسول) با کد واقعی apps/panel/src در حالت نمایشی (mock، دادهٔ localStorage)
   — مسیریاب کوچکی جای App Router نشسته: الگوی [id]، لایه‌های (auth)، کنسول و بودجه، و params به شکل Promise. */
import React, { Suspense, useSyncExternalStore } from 'react';
import { createRoot } from 'react-dom/client';
import { Providers } from '@/app/providers';
import ConsoleLayout from '@/app/(console)/app/layout';
import AuthLayout from '@/app/(auth)/layout';
import BudgetLayout from '@/app/(console)/app/budget/layout';
import BudgetIdLayout from '@/app/(console)/app/budget/[id]/layout';
import { ROUTES } from './routes.gen';

const sub = (f: () => void) => { window.addEventListener('popstate', f); const id = setInterval(f, 100); return () => { window.removeEventListener('popstate', f); clearInterval(id); }; };
const usePath = () => useSyncExternalStore(sub, () => location.pathname, () => location.pathname);

const promises = new Map<string, Promise<Record<string, string>>>();
function match(path: string) {
  const parts = path.replace(/\/+$/, '').split('/').filter(Boolean);
  let best: any = null;
  for (const r of ROUTES) {
    const pp = r.pattern.split('/').filter(Boolean);
    if (pp.length !== parts.length) continue;
    const params: Record<string, string> = {};
    let ok = true, score = 0;
    pp.forEach((seg, i) => { if (/^\[.+\]$/.test(seg)) params[seg.slice(1, -1)] = decodeURIComponent(parts[i]); else if (seg === parts[i]) score++; else ok = false; });
    if (ok && (!best || score > best.score)) best = { r, params, score };
  }
  return best;
}

class Boundary extends React.Component<{ k: string; children: React.ReactNode }, { err: string }> {
  state = { err: '' };
  static getDerivedStateFromError(e: any) { return { err: String(e?.stack ?? e) }; }
  componentDidUpdate(p: any) { if (p.k !== this.props.k && this.state.err) this.setState({ err: '' }); }
  componentDidCatch(e: any) { (window as any).__renderErrors = [...((window as any).__renderErrors ?? []), `${location.pathname}: ${e?.message ?? e}`]; }
  render() { return this.state.err ? <pre data-testid="render-error" style={{ whiteSpace: 'pre-wrap', color: 'crimson' }}>{this.state.err}</pre> : this.props.children; }
}

function AsyncPage({ load }: { load: () => Promise<React.ReactNode> }) {
  const [el, setEl] = React.useState<React.ReactNode>(null);
  React.useEffect(() => { let a = true; load().then((x) => a && setEl(x)); return () => { a = false; }; }, [load]);
  return <>{el}</>;
}

function Page() {
  const path = usePath();
  const m = match(path);
  if (!m) return <div data-testid="not-found">404 — {path}</div>;
  const key = path;
  if (!promises.has(key)) promises.set(key, Promise.resolve(m.params));
  (window as any).__params = m.params;
  const C = m.r.C as any;
  // صفحه‌های سرورِ async (سایت) همین‌جا await می‌شوند
  let el: React.ReactNode = C.constructor?.name === 'AsyncFunction'
    ? <AsyncPage key={key} load={() => C({ params: promises.get(key) })} />
    : <C params={promises.get(key)} />;
  const pat: string = m.r.pattern;
  if (pat.startsWith('/app/budget/[id]')) el = <BudgetIdLayout>{el}</BudgetIdLayout>;
  if (pat.startsWith('/app/budget')) el = <BudgetLayout>{el}</BudgetLayout>;
  if (pat.startsWith('/app')) el = <ConsoleLayout>{el}</ConsoleLayout>;
  if (m.r.group === '(auth)') el = <AuthLayout>{el}</AuthLayout>;
  return <Boundary k={key}><Suspense fallback={<div className="p-4">…</div>}>{el}</Suspense></Boundary>;
}

createRoot(document.getElementById('root')!).render(<Providers><Page /></Providers>);
