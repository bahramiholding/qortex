'use client';
/* بخش بودجه — زمینهٔ کاربر بودجه (نقش، قابلیت‌ها) یک بار برای همهٔ زیرصفحه‌ها.
   گارد مسیر کورتکس (قابلیت «budget») در layout کنسول اجرا شده؛ اینجا لایهٔ
   دوم است: نقش بودجه‌ای که سرویس بودجه برمی‌گرداند. */
import { BudgetMeProvider } from '@/components/budget/shared';

export default function BudgetLayout({ children }: { children: React.ReactNode }) {
  return <BudgetMeProvider>{children}</BudgetMeProvider>;
}
