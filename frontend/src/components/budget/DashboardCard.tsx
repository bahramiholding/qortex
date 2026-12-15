'use client';
/* کورتکس پلاس — کارت «بودجهٔ سالانه» در داشبورد اصلی کنسول.
   فقط وقتی دیده می‌شود که کاربر به مسیر /app/budget دسترسی دارد (همان سه لایهٔ پلتفرم ← نقش ← اعطا)
   و سرویس بودجه هم او را بشناسد. اگر بودجه در لایسنس نیست، کارت بی‌صدا پنهان می‌ماند — تبلیغِ خرید
   کار صفحهٔ «خرید و ارتقا» است، نه داشبورد. */
import { useEffect, useState } from 'react';
import Link from 'next/link';
import { Badge, Button, Card, SectionTitle } from '@/components/ui';
import { T } from '@/components/ui/T';
import { useI18n } from '@/lib/i18n';
import { useAppStore, useGrants, useLocalScope } from '@/lib/store/app-store';
import { EMPTY_TOGGLES } from '@/lib/platform-toggles';
import { canAccessPath } from '@/lib/rbac';
import { budgetApi } from '@/lib/budget/service';
import { STATUS_LABEL, STATUS_TONE, faNum, mr, pctOf, toNum, budgetTitle, unitLabel } from '@/lib/budget/meta';
import type { Budget, Monitor } from '@/lib/budget/types';
import { useBudgetInbox } from './FlowInbox';

export function BudgetDashboardCard() {
  const session = useAppStore((s) => s.session);
  const toggles = useAppStore((s) => s.db.platformToggles) ?? EMPTY_TOGGLES;
  const grants = useGrants();
  const scope = useLocalScope();
  const { lang } = useI18n();
  // سوپرادمین سازمان ندارد؛ بودجه را فقط از «حالت پشتیبانی» صفحهٔ بودجه می‌بیند (v1.4.2)
  const allowed = !!session && session.role !== 'super_admin' && canAccessPath('/app/budget', session.role, scope.userId, grants, toggles);
  const [state, setState] = useState<{ b: Budget | null; mon: Monitor | null } | null>(null);
  const inbox = useBudgetInbox();

  useEffect(() => {
    if (!allowed) return;
    let alive = true;
    (async () => {
      try {
        const list = await budgetApi.budgets();
        /* بودجهٔ «جاری»: در اجرا مقدم است، وگرنه تازه‌ترین سال */
        const order = ['in_execution', 'closing', 'approved', 'in_review', 'submitted', 'draft', 'returned', 'closed'];
        const b = [...list].sort((x, y) => y.fiscal_year - x.fiscal_year || order.indexOf(x.status) - order.indexOf(y.status))
          .sort((x, y) => (x.status === 'in_execution' ? -1 : 0) - (y.status === 'in_execution' ? -1 : 0))[0] ?? null;
        let mon: Monitor | null = null;
        if (b && ['in_execution', 'closing', 'approved'].includes(b.status)) mon = await budgetApi.monitor(b.id).catch(() => null);
        if (alive) setState({ b, mon });
      } catch { if (alive) setState(null); }   // ۴۰۲/۴۰۳/۵۰۳: کارت نمایش داده نمی‌شود
    })();
    return () => { alive = false; };
  }, [allowed]);

  if (!allowed || !state) return null;
  const { b, mon } = state;
  return (
    <Card>
      <SectionTitle icon="wallet" title="بودجهٔ سالانه" sub={b ? `${budgetTitle(b.title, lang)}` : 'منابع و مصارف، تصویب، پایش و تفریغ'}
        action={<Link href={b ? `/app/budget/${b.id}${mon ? '/monitor' : ''}` : '/app/budget'}><Button variant="soft" size="sm" icon="wallet"><T>{b ? 'باز کردن' : 'شروع بودجه'}</T></Button></Link>} />
      {inbox && inbox.length > 0 && (
        <Link href="/app/workflow" className="glass-sm p-2 mb-2 flex items-center justify-between gap-2 text-sm" data-budget-inbox>
          <span><T>لایحهٔ بودجه منتظر تصمیم شما در خط نظارت</T></span>
          <Badge tone="warning" dot>{faNum(inbox.length, lang)}</Badge>
        </Link>
      )}
      {!b ? (
        <p className="text-sm text-muted"><T>هنوز بودجه‌ای ساخته نشده؛ از طرح‌های تجاری هم می‌توانید پروژهٔ عمرانی بودجه بسازید.</T></p>
      ) : (
        <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))' }}>
          <div><div className="text-xs text-muted"><T>وضعیت</T></div><Badge tone={STATUS_TONE[b.status]} dot>{STATUS_LABEL[b.status]}</Badge></div>
          {mon ? (
            <>
              <div><div className="text-xs text-muted"><T>مصوب جاری مصارف</T></div><b className="num">{mr(mon.cards.approved_current_uses, lang)}</b> <span className="text-xs text-muted">{unitLabel(lang)}</span></div>
              <div><div className="text-xs text-muted"><T>تحقق منابع تا امروز</T></div><b className="num">{pctOf(mon.cards.sources_realization, lang)}</b></div>
              <div><div className="text-xs text-muted"><T>جذب مصارف تا امروز</T></div><b className="num">{pctOf(mon.cards.uses_absorption, lang)}</b></div>
              <div>
                <div className="text-xs text-muted"><T>{toNum(mon.cards.forecast_balance) >= 0 ? 'پیش‌بینی مازاد پایان سال' : 'پیش‌بینی کسری پایان سال'}</T></div>
                <b className="num" style={{ color: `rgb(var(--${toNum(mon.cards.forecast_balance) >= 0 ? 'success' : 'danger'}))` }}>{mr(Math.abs(toNum(mon.cards.forecast_balance)), lang)}</b>
              </div>
            </>
          ) : (
            <div><div className="text-xs text-muted"><T>سال مالی</T></div><b className="num">{faNum(b.fiscal_year, lang)}</b></div>
          )}
        </div>
      )}
    </Card>
  );
}
