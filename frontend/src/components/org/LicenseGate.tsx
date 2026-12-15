'use client';
/* درِ بستهٔ لایسنس — جای فرمی که بدون لایسنس فعال (یا با سهمیهٔ تمام‌شده) به خطای سرور می‌خورد.
   مدیر سازمان مستقیم به «خرید و ارتقا» می‌رود؛ بقیه می‌دانند باید از مدیر سازمان بخواهند. */
import Link from 'next/link';
import { Button, Card, Icon } from '@/components/ui';
import { T } from '@/components/ui/T';
import { useAppStore } from '@/lib/store/app-store';

export function LicenseGate({ title, reason }: { title: string; reason: string }) {
  const role = useAppStore((s) => s.session?.role);
  return (
    <Card data-testid="license-gate" className="grid gap-3" style={{ maxWidth: 720 }}>
      <div className="flex items-center gap-2">
        <span className="grid place-items-center rounded-full" style={{ width: 40, height: 40, background: 'rgb(var(--warning) / .14)', color: 'rgb(var(--warning))' }}>
          <Icon name="lock" size={18} />
        </span>
        <div className="font-bold text-md"><T>{title}</T></div>
      </div>
      <div className="text-sm"><T>{reason}</T></div>
      {role === 'org_admin' ? (
        <div className="flex gap-2 flex-wrap">
          <Link href="/app/purchase?tab=plans"><Button variant="primary" icon="card"><T>خرید یا تمدید لایسنس</T></Button></Link>
          <Link href="/app/purchase?tab=history"><Button variant="ghost" icon="clock"><T>وضعیت درخواست‌ها</T></Button></Link>
        </div>
      ) : (
        <div className="text-sm text-muted"><T>برای فعال‌سازی، از مدیر سازمان خود بخواهید.</T></div>
      )}
    </Card>
  );
}
