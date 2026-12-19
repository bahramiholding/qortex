import { T } from '@/components/ui/T';
import Link from 'next/link';
import { Icon } from '@/components/ui/Icon';

export const metadata = { title: 'آفلاین' };

export default function OfflinePage() {
  return (
    <div className="min-h-dvh grid place-items-center p-3">
      <div className="glass p-4 text-center max-w-md">
        <div className="grid place-items-center mb-2 text-muted"><Icon name="globe" size={34} /></div>
        <h1 className="text-lg font-bold mb-1"><T>اتصال اینترنت برقرار نیست</T></h1>
        <p className="text-sm text-muted mb-3">
          صفحه‌هایی که قبلاً باز کرده‌اید همچنان در دسترس‌اند. برای دیدن دادهٔ تازه، پس از وصل‌شدن دوباره تلاش کنید.
        </p>
        <Link href="/app/dashboard" className="btn btn-primary"><T>تلاش دوباره</T></Link>
      </div>
    </div>
  );
}
