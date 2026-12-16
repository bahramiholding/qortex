'use client';
/* ناظران تیکت و «گزارش تخلف» — صفحهٔ هر تیکت (حالت سرور). */
import { useCallback, useEffect, useState } from 'react';
import { useT } from '@/lib/i18n';
import { Badge, Button, Card, Field, Modal, Note, SectionTitle, Select, Textarea } from '@/components/ui';
import { T } from '@/components/ui/T';
import { useAppStore } from '@/lib/store/app-store';
import { ABUSE_REASONS, addWatcher, listWatchers, removeWatcher, reportAbuse, type Watcher } from '@/lib/api/ticket-moderation';
import type { AssignableUser } from '@/lib/api/ticket-service';

export function TicketModeration({ ticketId, canManage, candidates, myUserId }: {
  ticketId: string; canManage: boolean; candidates: AssignableUser[]; myUserId: string;
}) {
  const t = useT();
  const toast = useAppStore((s) => s.toast);
  const [watchers, setWatchers] = useState<Watcher[]>([]);
  const [pick, setPick] = useState('');
  const [report, setReport] = useState(false);
  const [reason, setReason] = useState('spam');
  const [desc, setDesc] = useState('');
  const [busy, setBusy] = useState(false);
  const err = (e: unknown) => toast(e instanceof Error ? e.message : String(e), 'error');

  const reload = useCallback(async () => { try { setWatchers(await listWatchers(ticketId)); } catch { setWatchers([]); } }, [ticketId]);
  useEffect(() => { void reload(); }, [reload]);
  const options = candidates.filter((c) => !watchers.some((w) => w.userId === c.userId));

  return (
    <Card>
      <SectionTitle icon="eye" title="ناظران تیکت" sub="ناظر پیام‌های این تیکت را می‌بیند و از تغییرات باخبر می‌شود"
        action={<Button size="sm" variant="ghost" icon="alert" onClick={() => setReport(true)}><T>گزارش تخلف</T></Button>} />
      <div className="flex gap-1 flex-wrap">
        {watchers.length === 0 && <span className="text-muted text-sm"><T>ناظری اضافه نشده است.</T></span>}
        {watchers.map((w) => (
          <span key={w.userId} className="badge" style={{ gap: 4 }}>
            {w.fullName}
            {(canManage || w.userId === myUserId) && (
              <button type="button" aria-label={`${t('برداشتن')} ${w.fullName}`} onClick={async () => {
                try { await removeWatcher(ticketId, w.userId); await reload(); } catch (e) { err(e); }
              }}>×</button>
            )}
          </span>
        ))}
      </div>
      {canManage && options.length > 0 && (
        <div className="flex gap-1 mt-2 flex-wrap items-end">
          <Field label="افزودن ناظر" className="flex-1 min-w-0">
            <Select value={pick} onChange={(e) => setPick(e.target.value)}>
              <option value="">— انتخاب کاربر —</option>
              {options.map((c) => <option key={c.userId} value={c.userId}>{c.fullName}</option>)}
            </Select>
          </Field>
          <Button size="sm" variant="soft" icon="plus" disabled={!pick} onClick={async () => {
            try { await addWatcher(ticketId, pick); setPick(''); await reload(); toast('ناظر اضافه شد.', 'success'); } catch (e) { err(e); }
          }}><T>افزودن</T></Button>
        </div>
      )}

      <Modal open={report} onClose={() => setReport(false)} title="گزارش تخلف در این تیکت"
        footer={<>
          <Button variant="danger" icon="alert" loading={busy} onClick={async () => {
            setBusy(true);
            try { await reportAbuse(ticketId, reason, desc); setReport(false); setDesc(''); toast('گزارش ثبت شد و برای مدیر ارسال شد.', 'success'); }
            catch (e) { err(e); } finally { setBusy(false); }
          }}><T>ثبت گزارش</T></Button>
          <Button variant="soft" onClick={() => setReport(false)}><T>انصراف</T></Button>
        </>}>
        <div className="grid gap-2">
          <Note tone="info"><T>گزارش برای مدیر سازمان مقصد (یا مدیر پلتفرم) ثبت می‌شود و در «تنظیمات تیکت» بررسی می‌شود.</T></Note>
          <Field label="دلیل">
            <Select value={reason} onChange={(e) => setReason(e.target.value)}>
              {ABUSE_REASONS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
            </Select>
          </Field>
          <Field label="توضیح (اختیاری)"><Textarea rows={3} value={desc} onChange={(e) => setDesc(e.target.value)} maxLength={1000} /></Field>
        </div>
      </Modal>
    </Card>
  );
}

export function AbuseStatusBadge({ status }: { status: string }) {
  const tone = status === 'open' ? 'warning' : status === 'actioned' ? 'danger' : status === 'dismissed' ? 'default' : 'success';
  const label: Record<string, string> = { open: 'باز', reviewed: 'بررسی‌شده', actioned: 'اقدام‌شده', dismissed: 'ردشده' };
  return <Badge tone={tone as any}>{label[status] ?? status}</Badge>;
}
