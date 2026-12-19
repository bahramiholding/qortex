'use client';
/* «بودجه — منتظر تصمیم شما»: صندوق گردش‌کار برای خط نظارت بودجه (v1.4.0).
   در صفحهٔ «گردش‌کار تأیید» کنار طرح‌ها، و به‌صورت یک خط در کارت بودجهٔ داشبورد.
   فقط وقتی مسیر بودجه برای کاربر باز است (پلتفرم ← نقش ← اعطا)؛ سرور دوباره نوبت را می‌سنجد. */
import { useEffect, useState } from 'react';
import Link from 'next/link';
import { Badge, Button, Card, SectionTitle } from '@/components/ui';
import { T } from '@/components/ui/T';
import { useAppStore, useGrants, useLocalScope } from '@/lib/store/app-store';
import { EMPTY_TOGGLES } from '@/lib/platform-toggles';
import { canAccessPath } from '@/lib/rbac';
import { toFaDigits } from '@/lib/format';
import { budgetApi } from '@/lib/budget/service';
import { STATUS_LABEL, STATUS_TONE, budgetTitle } from '@/lib/budget/meta';
import { useI18n } from '@/lib/i18n';
import type { FlowInboxItem } from '@/lib/budget/types';

export function useBudgetInbox(): FlowInboxItem[] | null {
  const session = useAppStore((s) => s.session);
  const toggles = useAppStore((s) => s.db.platformToggles) ?? EMPTY_TOGGLES;
  const grants = useGrants();
  const scope = useLocalScope();
  // سوپرادمین سازمان ندارد؛ بودجه را فقط از «حالت پشتیبانی» صفحهٔ بودجه می‌بیند (v1.4.2)
  const allowed = !!session && session.role !== 'super_admin' && canAccessPath('/app/budget', session.role, scope.userId, grants, toggles);
  const [items, setItems] = useState<FlowInboxItem[] | null>(null);
  useEffect(() => {
    if (!allowed) { setItems(null); return; }
    let alive = true;
    budgetApi.flowInbox().then((x) => { if (alive) setItems(x); }).catch(() => { if (alive) setItems(null); });
    return () => { alive = false; };
  }, [allowed]);
  return items;
}

export function BudgetFlowInbox() {
  const items = useBudgetInbox();
  const { lang } = useI18n();
  if (items === null) return null;
  return (
    <Card>
      <SectionTitle icon="wallet" title="بودجه — منتظر تصمیم شما" sub={items.length ? `${toFaDigits(items.length)} لایحه` : 'لایحه‌ای منتظر شما نیست'}
        action={<Link href="/app/budget/pipelines"><Button size="sm" variant="ghost" icon="settings"><T>خطوط نظارت بودجه</T></Button></Link>} />
      {items.length > 0 && (
        <div className="grid gap-2">
          {items.map((b) => (
            <div key={b.id} className="glass-sm p-2 flex items-center justify-between gap-2 flex-wrap" data-inbox={b.id}>
              <div className="min-w-0">
                <div className="font-semibold text-sm">{budgetTitle(b.title, lang)} — <T>نسخهٔ</T> {toFaDigits(b.version_no)}</div>
                <div className="text-xs text-muted">
                  {b.pipeline} — <T>مرحلهٔ</T> {toFaDigits(b.stage_index ?? 0)}/{toFaDigits(b.stages)}: {b.stage}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Badge tone={STATUS_TONE[b.status]} dot>{STATUS_LABEL[b.status]}</Badge>
                <Link href={`/app/budget/${b.id}`}><Button size="sm" variant="primary" icon="eye"><T>بررسی</T></Button></Link>
              </div>
            </div>
          ))}
        </div>
      )}
    </Card>
  );
}
