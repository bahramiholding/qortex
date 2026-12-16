'use client';
/* فعالیت اعضای سازمان — کورتکس پلاس.
   حالت api: از لاگ حسابرسیِ سرور (GET /admin/org/{org}/activity — فقط رخدادهای همین سازمان، مدیر
   سازمان یا سوپرادمین). پیش‌تر در حالت api هم دادهٔ نمونهٔ محلی نشان داده می‌شد («خط تولید بسته‌بندی
   هوشمند» در هر سازمانی). حالت mock: همان دادهٔ محلی. */
import { T } from '@/components/ui/T';
import { useEffect, useMemo, useState } from 'react';
import { Badge, Button, Card, Empty, Note, Table } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { fromNow, toFaDigits, toJalali } from '@/lib/format';
import { api } from '@/lib/api/client';
import { errText, syncIsLive } from '@/lib/api/workspace-sync';

const RESOURCE_FA: Record<string, string> = {
  proposal_observer: 'ناظر طرح', ticket: 'تیکت', ticket_message: 'پیام تیکت', user: 'کاربر', organization: 'سازمان',
  license: 'لایسنس', api_key: 'کلید API', budget: 'بودجه',
};
const DOC_FA: Record<string, string> = { reviewPipelines: 'خطوط نظارت', validationRules: 'قوانین اعتبارسنجی', orgValidationOverrides: 'تنظیم سازمانی قوانین' };
const ACTION_FA: Record<string, string> = {
  'proposal.created': 'ساخت طرح', 'proposal.updated': 'ویرایش طرح', 'proposal.deleted': 'حذف طرح',
  'proposal.calculated': 'محاسبهٔ طرح', 'proposal.status.changed': 'تغییر وضعیت طرح', 'proposal.trashed': 'انتقال به سطل زباله',
  'proposal.restored': 'بازیابی طرح', 'proposal.purged': 'پاک‌سازی نهایی', 'proposal.exported': 'خروجی طرح',
  'observer.invited': 'دعوت ناظر', 'observer.revoked': 'لغو ناظر', 'observer.redeemed': 'فعال‌سازی ناظر',
  'org.settings.changed': 'تغییر تنظیمات', 'auth.login': 'ورود', 'auth.login.success': 'ورود', 'auth.logout': 'خروج',
  'auth.login.failed': 'ورود ناموفق', 'auth.token.refresh': 'تمدید نشست', 'auth.password.changed': 'تغییر رمز',
  'auth.2fa.enabled': 'فعال‌سازی ورود دومرحله‌ای', 'user.created': 'ساخت کاربر', 'user.updated': 'ویرایش کاربر',
  'user.role.changed': 'تغییر نقش', 'user.deactivated': 'غیرفعال‌سازی کاربر', 'file.uploaded': 'بارگذاری فایل',
  'license.purchase.created': 'درخواست خرید', 'payment.verified': 'پرداخت موفق',
  'ticket.created': 'ثبت تیکت', 'ticket.updated': 'ویرایش تیکت', 'ticket.status_changed': 'تغییر وضعیت تیکت',
  'ticket.message.added': 'پیام تیکت', 'ticket.attachment.uploaded': 'پیوست تیکت', 'ticket.assigned': 'ارجاع تیکت',
  /* کورتکس پلاس v1.4.0 — رخدادهای سرویس بودجه (services/budget › _emit) */
  'budget.submitted': 'تقدیم لایحهٔ بودجه', 'budget.returned': 'برگشت لایحهٔ بودجه', 'budget.approved': 'تصویب بودجه',
  'budget.flow_advanced': 'تأیید مرحلهٔ خط نظارت بودجه', 'budget.flow_approved': 'تکمیل خط نظارت بودجه',
  'budget.change_requested': 'درخواست تغییر میان‌سال بودجه', 'budget.closed': 'بستن و تفریغ بودجه',
};
interface Row { id: string; actor: string; action: string; detail: string; at: string | null; ok: boolean }

export default function OrgActivityPage() {
  const db = useAppStore((s) => s.db);
  const scope = useLocalScope();
  const [rows, setRows] = useState<Row[] | null>(null);
  const [err, setErr] = useState('');
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const userName = useMemo(() => new Map((db.users ?? []).map((u: any) => [u.id, u.name])), [db.users]);
  const proposalTitle = useMemo(() => new Map([...(db.proposals ?? []), ...(db.trashedProposals ?? [])].map((p: any) => [p.id, p.title])), [db.proposals, db.trashedProposals]);

  useEffect(() => {
    if (!syncIsLive || !scope.orgId) return;   // در حالت api دامنهٔ محلی همان شناسهٔ سرور است
    let alive = true;
    api.get<{ items: any[]; total: number }>(`/admin/org/${scope.orgId}/activity`, { page, page_size: 50 })
      .then((r) => {
        if (!alive) return;
        setTotal(r.total);
        setRows(r.items.map((x) => ({
          id: x.id, actor: userName.get(x.user_id) ?? x.user_email ?? '—',
          action: ACTION_FA[x.action] ?? x.action,
          detail: x.resource_type === 'proposal' ? (proposalTitle.get(x.resource_id) ?? 'طرح') : x.resource_type === 'workspace' ? `پیکربندی «${DOC_FA[x.resource_id] ?? x.resource_id}»` : (RESOURCE_FA[x.resource_type] ?? x.resource_type ?? ''),
          at: x.created_at, ok: x.success !== false,
        })));
      })
      .catch((e) => { if (alive) setErr(errText(e)); });
    return () => { alive = false; };
  }, [scope.orgId, page, userName, proposalTitle]);

  const local: Row[] = (db.orgActivityLog ?? []).filter((l: any) => !l.orgId || l.orgId === scope.orgId)
    .map((l: any, i: number) => ({ id: l.id ?? String(i), actor: l.actor ?? l.userName ?? '—', action: l.action, detail: l.detail, at: l.timeISO ?? null, ok: true }));
  const list = syncIsLive ? rows ?? [] : local;

  return (
    <div className="grid gap-3">
      <PageHeader icon="shield" title="فعالیت اعضا" sub="مجزا از لاگ حسابرسی سراسری پلتفرم" />
      {err && <Note tone="danger">{err}</Note>}
      <Card>
        <Table nowrapHead head={['کاربر', 'اقدام', 'جزئیات', 'زمان']} empty={<Empty icon="shield" title={syncIsLive && rows === null && !err ? 'در حال بارگذاری…' : 'فعالیتی ثبت نشده'} />}>
          {list.map((l) => (
            <tr key={l.id}>
              <td className="font-semibold">{l.actor}</td>
              <td><Badge tone={l.ok ? 'accent' : 'danger'}>{l.action}</Badge></td>
              <td className="text-sm">{l.detail}</td>
              <td className="text-muted text-sm" title={l.at ? toJalali(l.at, { hour: '2-digit', minute: '2-digit' }) : undefined}>{l.at ? fromNow(l.at) : '—'}</td>
            </tr>
          ))}
        </Table>
        {syncIsLive && total > 50 && (
          <div className="flex gap-2 items-center justify-center mt-2">
            <Button size="sm" variant="ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}><T>قبلی</T></Button>
            <span className="text-sm num">{toFaDigits(page)} / {toFaDigits(Math.ceil(total / 50))}</span>
            <Button size="sm" variant="ghost" disabled={page * 50 >= total} onClick={() => setPage(page + 1)}><T>بعدی</T></Button>
          </div>
        )}
      </Card>
    </div>
  );
}
