'use client';
/* بررسی گزارش‌های تخلف تیکت (v1.5) — مدیر سازمان: تیکت‌های سازمان خودش؛ سوپرادمین: همه. */
import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { Button, Card, Empty, SectionTitle, Table } from '@/components/ui';
import { T } from '@/components/ui/T';
import { useAppStore } from '@/lib/store/app-store';
import { fromNow } from '@/lib/format';
import { ABUSE_REASONS, listAbuseReports, reviewAbuseReport, type AbuseReport } from '@/lib/api/ticket-moderation';
import { AbuseStatusBadge } from './TicketModeration';

export function AbuseReportsCard({ orgId }: { orgId: string | null }) {
  const toast = useAppStore((s) => s.toast);
  const [rows, setRows] = useState<AbuseReport[]>([]);
  const reload = useCallback(async () => { try { setRows(await listAbuseReports(orgId)); } catch { setRows([]); } }, [orgId]);
  useEffect(() => { void reload(); }, [reload]);
  const act = async (id: string, status: 'reviewed' | 'actioned' | 'dismissed') => {
    try { await reviewAbuseReport(id, status); await reload(); toast('وضعیت گزارش ثبت شد.', 'success'); }
    catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
  };
  return (
    <Card>
      <SectionTitle icon="alert" title="گزارش‌های تخلف" sub="گزارش‌هایی که کاربران روی تیکت‌ها ثبت کرده‌اند" />
      <Table nowrapHead head={['تیکت', 'دلیل', 'توضیح', 'زمان', 'وضعیت', 'اقدام']} empty={<Empty icon="shield" title="گزارشی ثبت نشده است" />}>
        {rows.map((r) => (
          <tr key={r.id}>
            <td><Link href={`/app/tickets/${r.ticketId}`} className="text-accent"><T>مشاهدهٔ تیکت</T></Link></td>
            <td>{ABUSE_REASONS.find(([k]) => k === r.reason)?.[1] ?? r.reason}</td>
            <td className="text-sm">{r.description ?? '—'}</td>
            <td className="text-sm text-muted">{fromNow(r.createdAtISO)}</td>
            <td><AbuseStatusBadge status={r.status} /></td>
            <td>
              {r.status === 'open' ? (
                <div className="flex gap-1">
                  <Button size="sm" variant="soft" onClick={() => act(r.id, 'reviewed')}><T>بررسی شد</T></Button>
                  <Button size="sm" variant="danger" onClick={() => act(r.id, 'actioned')}><T>اقدام شد</T></Button>
                  <Button size="sm" variant="ghost" onClick={() => act(r.id, 'dismissed')}><T>رد</T></Button>
                </div>
              ) : '—'}
            </td>
          </tr>
        ))}
      </Table>
    </Card>
  );
}
