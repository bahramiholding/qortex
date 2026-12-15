'use client';
import { BudgetProvider } from '@/components/budget/shared';

export default function BudgetIdLayout({ children }: { children: React.ReactNode }) {
  return <BudgetProvider>{children}</BudgetProvider>;
}
