'use client';
/* کورتکس پلاس — زیرصفحه‌های بودجه: یک منبع برای زبانه‌های قاب بودجه و زیرمنوی کناری.
   «آخرین بودجهٔ بازشده» فقط یک راحتی برای همین مرورگر است (localStorage) — اگر نبود یا خالی بود،
   زیرمنو فقط فهرست، بودجهٔ تازه و تنظیمات را نشان می‌دهد. */
export const BUDGET_TABS = [
  { seg: '', label: 'جدول بودجه', icon: 'grid' },
  { seg: 'compare', label: 'مقایسه با سال قبل', icon: 'layers' },
  { seg: 'projects', label: 'پروژه‌های عمرانی', icon: 'building' },
  { seg: 'changes', label: 'تغییرات', icon: 'workflow' },
  { seg: 'monitor', label: 'پایش و هشدار', icon: 'gauge' },
  { seg: 'closing', label: 'تفریغ', icon: 'archive' },
] as const;

export const BUDGET_GENERAL = [
  { path: '/app/budget', label: 'فهرست بودجه‌ها', icon: 'list' },
  { path: '/app/budget/compare', label: 'مقایسهٔ بودجه‌ها', icon: 'trend' },
  { path: '/app/budget/new', label: 'بودجهٔ تازه', icon: 'plus' },
  { path: '/app/budget/pipelines', label: 'خطوط نظارت بودجه', icon: 'workflow' },
  { path: '/app/budget/settings', label: 'تنظیمات بودجه', icon: 'settings' },
] as const;

const KEY = 'qortex_last_budget_v1';
const RESERVED = new Set(['new', 'settings', 'compare', 'pipelines']);

export function rememberBudget(id: string, title?: string): void {
  if (!id || RESERVED.has(id)) return;
  try { localStorage.setItem(KEY, JSON.stringify({ id, title: title ?? '' })); } catch { /* حالت خصوصی */ }
}

export function lastBudget(): { id: string; title: string } | null {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) || 'null');
    return v && typeof v.id === 'string' && !RESERVED.has(v.id) ? v : null;
  } catch { return null; }
}

/** شناسهٔ بودجه از مسیر جاری: /app/budget/<id>/… */
export function budgetIdFromPath(pathname: string): string | null {
  const m = /^\/app\/budget\/([^/]+)/.exec(pathname);
  return m && !RESERVED.has(m[1]) ? m[1] : null;
}
