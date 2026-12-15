'use client';
/* کارت لایسنس روی داشبورد سازمان.
   بی‌لایسنس: مسیر چهارگامی (سازمان ← درخواست لایسنس ← تأیید ← شروع کار) با وضعیت درخواست جاری.
   با لایسنس: سهمیه‌ها در یک نگاه — طرح، بودجه، کاربر، زمان و قابلیت‌های باز. */
import { useEffect, useState } from 'react';
import Link from 'next/link';
import { Badge, Button, Card, Icon, SectionTitle } from '@/components/ui';
import { T } from '@/components/ui/T';
import { useAppStore } from '@/lib/store/app-store';
import { useEntitlement } from '@/lib/api/use-entitlement';
import { myRequestsAny, REQ_STATUS_FA } from '@/lib/api/purchase-flow';
import type { PurchaseRequestRow } from '@/lib/api/entitlement-service';
import { ORG_FEATURES } from '@/lib/generated/features';
import { fmt, toFaDigits, toJalali } from '@/lib/format';

export function LicenseStatusCard() {
  const { ent } = useEntitlement();
  const role = useAppStore((s) => s.session?.role);
  const reqVersion = useAppStore((s) => s.db.purchaseRequests);
  const [reqs, setReqs] = useState<PurchaseRequestRow[]>([]);
  useEffect(() => { if (role === 'org_admin') void myRequestsAny().then(setReqs).catch(() => setReqs([])); }, [role, reqVersion, ent?.licenseId]);
  if (!ent || ent.unlimited) return null;
  const pending = reqs.find((r) => r.status === 'awaiting_payment' || r.status === 'awaiting_approval');

  if (!ent.active) {
    const step = pending ? (pending.status === 'awaiting_payment' ? 2 : 3) : 2;
    const steps = ['ساخت سازمان', 'درخواست و پرداخت لایسنس', 'تأیید پشتیبانی', 'نگارش طرح، بودجه و دعوت اعضا'];
    return (
      <Card data-testid="license-status" className="grid gap-3">
        <SectionTitle icon="key" title={ent.status === 'expired' ? 'لایسنس سازمان منقضی شده است' : 'برای شروع، لایسنس سازمان را فعال کنید'}
          sub="تعداد طرح، بودجه، کاربر، مدت و قابلیت‌ها را همان لایسنس تعیین می‌کند" />
        <ol className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))' }}>
          {steps.map((s, i) => {
            const n = i + 1;
            const done = n < step; const now = n === step;
            return (
              <li key={s} className="glass-sm p-2 flex items-center gap-2" style={now ? { borderColor: 'rgb(var(--accent))' } : done ? undefined : { opacity: 0.6 }}>
                <span className="grid place-items-center rounded-full shrink-0 num" style={{ width: 26, height: 26, fontSize: 12,
                  background: done ? 'rgb(var(--success) / .15)' : now ? 'rgb(var(--accent) / .15)' : 'rgb(var(--line))',
                  color: done ? 'rgb(var(--success))' : 'rgb(var(--text))' }}>
                  {done ? <Icon name="check" size={13} /> : toFaDigits(n)}
                </span>
                <span className="text-sm font-semibold"><T>{s}</T></span>
              </li>
            );
          })}
        </ol>
        {pending && (
          <div className="text-sm">
            <T>درخواست جاری:</T> <b>{pending.planName ?? '—'}</b>{' '}
            <Badge tone="warning" dot>{REQ_STATUS_FA[pending.status] ?? pending.status}</Badge>
          </div>
        )}
        {role === 'org_admin' ? (
          <div className="flex gap-2 flex-wrap">
            <Link href={pending ? '/app/purchase?tab=history' : '/app/purchase?tab=plans'}>
              <Button variant="primary" icon="card">{pending ? <T>پیگیری درخواست</T> : <T>انتخاب پلن</T>}</Button>
            </Link>
          </div>
        ) : <div className="text-sm text-muted"><T>برای فعال‌سازی، از مدیر سازمان خود بخواهید.</T></div>}
      </Card>
    );
  }

  const labels = ORG_FEATURES.filter((f) => f.grantable && ent.features.includes(f.key) && f.key !== 'purchase');
  const cell = (label: string, value: string) => (
    <div className="glass-sm p-2"><div className="text-xs text-muted"><T>{label}</T></div><div className="num font-bold">{value}</div></div>
  );
  return (
    <Card data-testid="license-status" className="grid gap-2">
      <SectionTitle icon="key" title={`لایسنس فعال — ${ent.planName || '—'}`}
        sub={ent.expiresAtISO ? `تا ${toJalali(ent.expiresAtISO)}` : undefined}
        action={role === 'org_admin'
          ? <Link href="/app/purchase"><Button variant="soft" size="sm" icon="card"><T>تمدید / ارتقا</T></Button></Link>
          : undefined} />
      <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))' }}>
        {cell('طرح', `${toFaDigits(fmt(ent.proposalsUsed))} / ${toFaDigits(fmt(ent.maxProposals))}`)}
        {ent.features.includes('budget') && cell('بودجهٔ سالانه', toFaDigits(fmt(ent.maxBudgets ?? 0)))}
        {cell('کاربر', `${toFaDigits(fmt(ent.usersCount))} / ${toFaDigits(fmt(ent.maxUsers))}`)}
        {cell('روز باقی‌مانده', ent.daysLeft === null ? '—' : toFaDigits(fmt(Math.max(0, ent.daysLeft))))}
      </div>
      {labels.length > 0 && (
        <div className="flex gap-1 flex-wrap">{labels.map((f) => <Badge key={f.key} tone="success" dot>{f.label}</Badge>)}</div>
      )}
    </Card>
  );
}
