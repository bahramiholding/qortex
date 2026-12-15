'use client';
/* گارد کنسول — دو لایه:
   ۱) نشست معتبر لازم است، وگرنه به ورود.
   ۲) دسترسیِ قابلیتی همان مسیر، چون کاربر می‌تواند URL را دستی بزند.
   مخفی‌کردن آیتم منو به‌تنهایی امنیت نیست. */
import { T } from '@/components/ui/T';
import { useEffect } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import { AppShell } from '@/components/shell/AppShell';
import { useAppStore, useGrants, useLocalScope } from '@/lib/store/app-store';
import { EMPTY_TOGGLES } from '@/lib/platform-toggles';
import { canAccessPath, featureForPath } from '@/lib/rbac';
import { ROLE_LABEL } from '@/lib/generated/features';
import { Card, Button, Icon } from '@/components/ui';
import Link from 'next/link';

export default function ConsoleLayout({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const hydrated = useAppStore((s) => s.hydrated);
  const session = useAppStore((s) => s.session);
  const grants = useGrants();
  const toggles = useAppStore((s) => s.db.platformToggles) ?? EMPTY_TOGGLES;
  /* پیش از هر return زودهنگام — ترتیب هوک‌ها نباید عوض شود. */
  const scope = useLocalScope();   // اعطاها با شناسهٔ محلی کلید خورده‌اند

  useEffect(() => {
    if (hydrated && !session) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [hydrated, session, router, pathname]);

  if (!hydrated) {
    return (
      <div className="min-h-dvh grid place-items-center">
        <div className="flex flex-col items-center gap-2 text-muted">
          <Icon name="sparkles" size={30} className="animate-pulse" />
          <span className="text-sm"><T>در حال بارگذاری…</T></span>
        </div>
      </div>
    );
  }
  if (!session) return null;

  /* کلیدهای سراسری هم باید در گارد مسیر بیایند، وگرنه قابلیتی که
     سوپرادمین در کل سامانه خاموش کرده، با تایپ‌کردن نشانی باز می‌شد. */
  const allowed = canAccessPath(pathname, session.role, scope.userId, grants, toggles);
  const feature = featureForPath(pathname);

  return (
    <AppShell>
      {allowed ? children : (
        <Card className="text-center animate-in max-w-lg mx-auto mt-6">
          <div className="grid place-items-center mb-2" style={{ color: 'rgb(var(--danger))' }}><Icon name="lock" size={30} /></div>
          <h2 className="text-lg font-bold mb-1"><T>دسترسی ندارید</T></h2>
          <p className="text-sm text-muted mb-3">
            {feature ? `بخش «${feature.label}»` : 'این بخش'} برای نقش {ROLE_LABEL[session.role]} فعال نیست.
            {feature?.grantable ? ' مدیر سازمان می‌تواند این دسترسی را برای شما فعال کند.' : ''}
          </p>
          <Link href="/app/dashboard"><Button variant="primary" icon="dashboard"><T>بازگشت به داشبورد</T></Button></Link>
        </Card>
      )}
    </AppShell>
  );
}
