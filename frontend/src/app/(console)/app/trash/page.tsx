'use client';
import { T } from '@/components/ui/T';
import { Button, Card, Empty, Table } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { syncIsLive } from '@/lib/api/workspace-sync';
import { fmt, fromNow, toFaDigits } from '@/lib/format';

export default function TrashPage() {
  const db = useAppStore((s) => s.db);
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);
  const scope = useLocalScope();
  /* فقط سطل زبالهٔ سازمانِ جاری. پیش‌تر همهٔ ردیف‌ها نمایش داده می‌شد — یعنی طرح حذف‌شدهٔ یک سازمان
     در سطل سازمان دیگر دیده می‌شد. ردیف نمونهٔ بی‌سازمانِ دمو فقط در حالت بدون سرور. */
  const items = (db.trashedProposals ?? []).filter((p: any) => p.orgId ? p.orgId === scope.orgId : !syncIsLive);
  const userName = (id: string) => (db.users ?? []).find((u: any) => u.id === id)?.name;
  const retention = db.orgTrashSettings?.retentionDays ?? 30;

  return (
    <div className="grid gap-3">
      <PageHeader icon="trash" title="سطل‌زباله" sub={`طرح‌های حذف‌شده تا ${toFaDigits(retention)} روز قابل بازیابی‌اند`} />
      <Card>
        <Table nowrapHead head={['عنوان', 'حذف‌شده', 'توسط / دلیل', 'NPV (میلیون ریال)', '']} empty={<Empty icon="trash" title="سطل‌زباله خالی است" />}>
          {items.map((p: any) => (
            <tr key={p.id}>
              <td className="font-semibold">{p.title}</td>
              <td className="text-muted text-sm">{p.deletedAtISO ? fromNow(p.deletedAtISO) : '—'}</td>
              <td className="text-sm">
                <div>{p.deletedByName ?? userName(p.deletedBy) ?? '—'}</div>
                {p.deleteReason && <div className="text-xs text-muted">{p.deleteReason}</div>}
              </td>
              <td className="num">{toFaDigits(fmt(p.npv ?? 0))}</td>
              <td>
                <div className="flex gap-1">
                  <Button size="sm" variant="soft" icon="restore" onClick={() => {
                    commit((d) => {
                      d.trashedProposals = (d.trashedProposals ?? []).filter((x: any) => x.id !== p.id);
                      const { deletedAtISO, deletedBy, ...rest } = p;
                      d.proposals = [rest, ...(d.proposals ?? [])];
                    });
                    toast(`«${p.title}» بازیابی شد.`, 'success');
                  }}><T>بازیابی</T></Button>
                  <Button size="sm" variant="danger" icon="trash" onClick={() => {
                    if (!confirm(`«${p.title}» برای همیشه حذف شود؟ این کار برگشت‌پذیر نیست.`)) return;
                    commit((d) => { d.trashedProposals = (d.trashedProposals ?? []).filter((x: any) => x.id !== p.id); });
                    toast('برای همیشه حذف شد.', 'info');
                  }}><T>حذف قطعی</T></Button>
                </div>
              </td>
            </tr>
          ))}
        </Table>
      </Card>
    </div>
  );
}
