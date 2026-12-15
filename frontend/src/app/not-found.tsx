import { T } from '@/components/ui/T';
import Link from 'next/link';
import { Icon } from '@/components/ui/Icon';

export default function NotFound() {
  return (
    <div className="min-h-dvh grid place-items-center p-3">
      <div className="glass p-4 text-center max-w-md">
        <div className="grid place-items-center mb-2" style={{ color: 'rgb(var(--accent))' }}><Icon name="search" size={34} /></div>
        <h1 className="text-lg font-bold mb-1"><T>صفحه پیدا نشد</T></h1>
        <p className="text-sm text-muted mb-3"><T>نشانی را بررسی کنید یا از منوی کناری ادامه بدهید.</T></p>
        <div className="flex gap-2 justify-center">
          <Link href="/app/dashboard" className="btn btn-primary"><T>داشبورد</T></Link>
          <Link href="/" className="btn"><T>صفحهٔ اصلی</T></Link>
        </div>
      </div>
    </div>
  );
}
