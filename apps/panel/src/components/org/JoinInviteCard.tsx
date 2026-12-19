'use client';
/* پیوستن به سازمان با لینک دعوت — برای کسی که از قبل حساب دارد (v8.4.1).

   پیش‌تر لینک دعوت فقط در فرم ثبت‌نام کار می‌کرد. کاربری که اول ثبت‌نام کرده بود و بعد لینک گرفت (یا عضو
   سازمان دیگری بود) با همان لینک «این ایمیل قبلاً ثبت شده است» می‌دید؛ کارت «ساخت سازمان» هم می‌گفت «با همان
   لینک ثبت‌نام کنید» که برای او ممکن نبود، و مدیر سازمان هم نمی‌توانست اضافه‌اش کند. حالا خودِ کاربر، واردشده،
   لینک یا کد را می‌پذیرد. سرور: POST /user-mgmt/referral-links/redeem (همان رضایتِ خودِ کاربر؛ عضوِ معلق یا
   برداشته‌شده با لینک برنمی‌گردد). */
import { useState } from 'react';
import { useRouter } from 'next/navigation';
import { Button, Card, Field, Input, Note } from '@/components/ui';
import { T } from '@/components/ui/T';
import { ApiError } from '@/lib/api/client';
import { authMode, refreshCurrentUser } from '@/lib/api/auth-service';
import { localEntitlement } from '@/lib/api/local-entitlement';
import { inviteCodeFrom, joinWithInvite } from '@/lib/api/team-service';
import { buildSession } from '@/lib/auth';
import { useAppStore } from '@/lib/store/app-store';

export function JoinInviteCard({ initialCode = '' }: { initialCode?: string }) {
  const router = useRouter();
  const session = useAppStore((s) => s.session);
  const setSession = useAppStore((s) => s.setSession);
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);
  const [value, setValue] = useState(initialCode);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  /** حالت نمایشی: همان قاعده‌های سرور روی دادهٔ محلی (services/membership_rules.py › invite_join_decision) */
  const joinLocal = (code: string): string | null => {
    const db = useAppStore.getState().db;
    const meId = session?.localUserId ?? session?.userId;
    const me = (db.users ?? []).find((u: any) => u.id === meId);
    if (!me) return 'نشست معتبر نیست؛ دوباره وارد شوید.';
    const link = (db.referralLinks ?? []).find((l: any) => (l.code ?? l.token) === code && l.isActive !== false
      && (l.maxUses == null || (l.uses ?? 0) < l.maxUses));
    if (!link) return 'لینک دعوت معتبر نیست یا ظرفیتش پر شده است.';
    const prior = (db.memberships ?? []).find((m: any) => m.userId === me.id && m.orgId === link.orgId);
    if (prior?.status === 'active') return 'شما از قبل عضو فعال این سازمان هستید';
    if (prior && prior.status !== 'left') {
      return 'دسترسی شما به این سازمان را مدیر سازمان بسته است؛ برای بازگشت با مدیر همان سازمان هماهنگ کنید';
    }
    const e = localEntitlement(db, link.orgId, 'viewer');
    if (!e.active || (e.seatsLeft ?? 0) <= 0) return 'ظرفیت این سازمان برای عضو تازه تکمیل است؛ با مدیر سازمان هماهنگ کنید.';
    const orgRole = link.defaultOrgRole === 'org_admin' ? 'org_admin' : 'viewer';
    commit((d) => {
      d.memberships = prior
        ? (d.memberships ?? []).map((m: any) => (m === prior || m.id === prior.id
          ? { ...m, status: 'active', orgRole, joinedAtISO: new Date().toISOString().slice(0, 10) } : m))
        : [...(d.memberships ?? []), {
          id: `mb${Date.now()}`, userId: me.id, orgId: link.orgId, orgRole, status: 'active',
          joinedAtISO: new Date().toISOString().slice(0, 10),
        }];
      d.referralLinks = (d.referralLinks ?? []).map((l: any) => (l.id === link.id ? { ...l, uses: (l.uses ?? 0) + 1 } : l));
      if (!me.orgId) {   // بی‌سازمان: همین سازمان اصلی می‌شود (مثل ثبت‌نام با لینک)
        d.users = (d.users ?? []).map((u: any) => (u.id === me.id
          ? { ...u, orgId: link.orgId, role: orgRole, departmentId: link.defaultDepartmentId ?? null } : u));
      }
    });
    const db2 = useAppStore.getState().db;
    const user = (db2.users ?? []).find((u: any) => u.id === me.id);
    setSession(buildSession(user, db2.memberships ?? [], db2.sessionMinutes ?? 60, Date.now(), db2.users ?? []));
    return null;
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    const code = inviteCodeFrom(value);
    if (!code) return setError('کد یا لینک دعوت معتبر نیست.');
    setBusy(true);
    try {
      if (authMode === 'mock') {
        const err = joinLocal(code);
        if (err) return setError(err);
      } else {
        await joinWithInvite(code);
        const me = await refreshCurrentUser();
        if (me) setSession(buildSession(me, [], 60, Date.now(), []));
      }
      toast('به سازمان پیوستید.', 'success');
      router.push('/app/dashboard');
    } catch (err) {
      setError((err as ApiError).message || 'پیوستن به سازمان انجام نشد.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="animate-in" data-testid="join-invite-card">
      <h2 className="text-lg font-extrabold mb-1"><T>پیوستن به سازمان با لینک دعوت</T></h2>
      <p className="text-sm text-muted mb-3">
        <T>اگر مدیر سازمانی برایتان لینک یا کد دعوت فرستاده، همین‌جا بچسبانید؛ با همین حساب عضو آن سازمان می‌شوید.</T>
      </p>
      {error && <div className="mb-2"><Note tone="danger"><span data-testid="join-invite-error">{error}</span></Note></div>}
      <form onSubmit={submit} className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
        <Field label="لینک یا کد دعوت">
          <Input value={value} onChange={(e) => { setValue(e.target.value); setError(''); }} required ltr
            maxLength={300} data-testid="join-invite-code" />
        </Field>
        <div className="flex items-end">
          <Button type="submit" variant="primary" icon="users" loading={busy} className="w-full" data-testid="join-invite-submit">
            <T>پیوستن به سازمان</T>
          </Button>
        </div>
      </form>
    </Card>
  );
}
