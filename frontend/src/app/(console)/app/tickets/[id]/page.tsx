'use client';
/* گفتگوی یک تیکت.

   سه چیزی که در گزارش مالک مانده بود، اینجا زندگی می‌کنند:
     • پیوست فایل و تصویر — هم در پاسخ‌های تازه، هم در پیام‌های قبلی
     • نقش پاسخگو — سرور با can_manage می‌گوید کاربر جاری کارشناس است
       یا درخواست‌دهنده؛ فرانت از روی نقش کنسول حدس نمی‌زند
     • انتخاب کاربر پاسخگو — فهرست نامزدها را همان سروری می‌دهد که
       هنگام ثبت هم بررسی‌اش می‌کند، پس گزینه‌ای که رد شود در منو نیست

   ترتیب هوک‌ها: همهٔ useState/useEffect پیش از هر return زودهنگام —
   یک بار در این پروژه هوکی بعد از «اگر پیدا نشد» افتاد و ترتیب هوک‌ها
   شکست. */
import { use, useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { T } from '@/components/ui/T';
import {
  Avatar, Badge, Button, Card, Empty, Field, Note, SectionTitle, Select, Skeleton, Switch, Textarea,
} from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { AttachmentList, AttachmentPicker } from '@/components/tickets/Attachments';
import { TicketModeration } from '@/components/tickets/TicketModeration';
import { useAppStore } from '@/lib/store/app-store';
import { useT } from '@/lib/i18n';
import { fromNow, toFaDigits } from '@/lib/format';
import {
  FEATURES, assignTicket, filesToLocalAttachments, fromLocal, getTicket, listAssignableUsers, replyToTicket,
  setPriority, setStatus, ticketError, ticketMode, uploadAttachments,
  type AssignableUser, type TicketDetail, type TicketPriority, type TicketStatus,
} from '@/lib/api/ticket-service';

const STATUS_FA: Record<string, string> = {
  open: 'باز', pending: 'در انتظار پاسخ', in_progress: 'در حال رسیدگی',
  resolved: 'حل شده', closed: 'بسته',
};
const STATUS_TONE: Record<string, 'success' | 'warning' | 'accent' | 'default'> = {
  open: 'success', pending: 'warning', in_progress: 'accent',
  resolved: 'accent', closed: 'default',
};
const PRIORITY_FA: Record<string, string> = {
  urgent: 'فوری', high: 'زیاد', medium: 'متوسط', low: 'کم',
};
const RESPONDER_FA: Record<string, string> = {
  org_admin: 'مدیر سازمان', staff: 'پاسخگوی تیکت', support: 'پشتیبانی فنی', member: 'عضو',
};

export default function TicketDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const t = useT();
  const db = useAppStore((s) => s.db);
  const session = useAppStore((s) => s.session)!;
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);

  const isApi = ticketMode === 'api';

  const [ticket, setTicket] = useState<TicketDetail | null>(null);
  const [loading, setLoading] = useState(isApi);
  const [loadError, setLoadError] = useState('');

  const [reply, setReply] = useState('');
  const [files, setFiles] = useState<File[]>([]);
  const [internalNote, setInternalNote] = useState(false);
  const [sending, setSending] = useState(false);
  const [replyError, setReplyError] = useState('');

  const [candidates, setCandidates] = useState<AssignableUser[]>([]);
  const [busyField, setBusyField] = useState<'' | 'assign' | 'priority' | 'status'>('');

  /* ── بارگذاری ────────────────────────────────────── */
  const localTicket = (db.tickets ?? []).find((x: { id: string }) => x.id === id);

  const load = useCallback(async () => {
    if (!isApi) return;
    setLoadError('');
    try {
      setTicket(await getTicket(id));
    } catch (e) {
      setLoadError(ticketError(e, 'تیکت خوانده نشد.'));
    } finally {
      setLoading(false);
    }
  }, [isApi, id]);

  useEffect(() => { void load(); }, [load]);

  /* فهرست پاسخگوها فقط برای کسی خوانده می‌شود که اجازهٔ تعیینش را
     دارد — وگرنه هر بازکردن تیکت یک ۴۰۳ بی‌فایده می‌زد. */
  useEffect(() => {
    if (!isApi || !ticket?.canManage) { setCandidates([]); return; }
    void listAssignableUsers(id).then(setCandidates).catch(() => setCandidates([]));
  }, [isApi, id, ticket?.canManage]);

  const shown: TicketDetail | null = isApi
    ? ticket
    : (localTicket ? fromLocal(localTicket as never) : null);

  /* ── کنش‌ها ──────────────────────────────────────── */
  const send = async () => {
    if (!reply.trim() && !files.length) return;
    setReplyError('');

    if (!isApi) {
      let localFiles: Awaited<ReturnType<typeof filesToLocalAttachments>> = [];
      try { localFiles = await filesToLocalAttachments(files); } catch (e) { setReplyError(String((e as Error).message)); return; }
      commit((d) => {
        const tk = (d.tickets ?? []).find((x: { id: string }) => x.id === id);
        if (!tk) return;
        tk.messages = [...(tk.messages ?? []), {
          id: `m${Date.now()}`, authorName: session.name,
          authorIsAgent: session.role === 'super_admin',
          content: reply.trim() || (localFiles.length ? 'فایل پیوست شد.' : ''), createdAtISO: new Date().toISOString(),
          attachments: localFiles,
        }];
        tk.status = 'open';
        tk.lastMessageAtISO = new Date().toISOString();
      });
      setReply(''); setFiles([]);
      toast('پاسخ ارسال شد.', 'success');
      return;
    }

    setSending(true);
    try {
      /* پیوست باید به یک پیام بچسبد، پس اگر کاربر فقط فایل فرستاده،
         یک متن کوتاه جای بدنهٔ خالی می‌نشیند — سرور بدنهٔ خالی را
         نمی‌پذیرد و بدون این، «ارسال فقط فایل» ۴۲۲ می‌گرفت. */
      const body = reply.trim() || (files.length ? 'فایل پیوست شد.' : '');
      const message = await replyToTicket(id, body, internalNote && FEATURES.internalNotes);
      if (files.length) await uploadAttachments(id, message.id, files);

      setReply(''); setFiles([]); setInternalNote(false);
      toast('پاسخ ارسال شد.', 'success');
      await load();
    } catch (e) {
      setReplyError(ticketError(e, 'ارسال پاسخ انجام نشد.'));
    } finally {
      setSending(false);
    }
  };

  const changeStatus = async (next: TicketStatus) => {
    if (!isApi) {
      commit((d) => {
        const tk = (d.tickets ?? []).find((x: { id: string }) => x.id === id);
        if (tk) tk.status = next === 'closed' ? 'closed' : 'open';
      });
      toast(next === 'closed' ? 'تیکت بسته شد.' : 'تیکت باز شد.', 'info');
      return;
    }
    setBusyField('status');
    try {
      await setStatus(id, next);
      await load();
      toast(next === 'closed' ? 'تیکت بسته شد.' : 'وضعیت تیکت به‌روز شد.', 'success');
    } catch (e) {
      toast(ticketError(e, 'تغییر وضعیت انجام نشد.'), 'error');
    } finally {
      setBusyField('');
    }
  };

  const changeAssignee = async (userId: string) => {
    if (!userId) return;
    setBusyField('assign');
    try {
      await assignTicket(id, userId);
      await load();
      toast('کاربر پاسخگو تعیین شد.', 'success');
    } catch (e) {
      toast(ticketError(e, 'تعیین پاسخگو انجام نشد.'), 'error');
    } finally {
      setBusyField('');
    }
  };

  const changePriority = async (priority: TicketPriority) => {
    setBusyField('priority');
    try {
      await setPriority(id, priority);
      await load();
    } catch (e) {
      toast(ticketError(e, 'تغییر اولویت انجام نشد.'), 'error');
    } finally {
      setBusyField('');
    }
  };

  /* ── رندر ────────────────────────────────────────── */
  if (loading) {
    return (
      <div className="grid gap-3">
        <Skeleton h={46} />
        <Card><div className="grid gap-2">{[0, 1, 2].map((i) => <Skeleton key={i} h={54} />)}</div></Card>
      </div>
    );
  }

  if (!shown) {
    return (
      <Card>
        <Empty icon="alert" title="تیکت پیدا نشد" hint={loadError || undefined}
          action={<Link href="/app/tickets"><Button variant="primary"><T>بازگشت</T></Button></Link>} />
      </Card>
    );
  }

  const closed = shown.status === 'closed';
  const canManage = isApi ? shown.canManage : false;
  const canReply = isApi ? shown.canReply : !closed;
  /* ماژول تیکت به بک‌اند وصل است، پس شناسهٔ سرور درست است — نه
     قرینهٔ محلی. (پل هویت: lib/auth.ts › localTwin) */
  const isRequester = shown.createdBy === session.userId;

  return (
    <div className="grid gap-3">
      <PageHeader icon="message" title={shown.subject} sub={shown.number}
        action={
          <div className="flex gap-1 items-center flex-wrap">
            {/* بازگشت فقط در شاخهٔ «تیکت پیدا نشد» بود، نه در خودِ
                تیکت — کاربر برای برگشتن به فهرست چاره‌ای جز دکمهٔ
                back مرورگر نداشت. آیکونِ جهت‌دار عمداً به کار نرفته:
                فلش در انگلیسی باید برعکس شود (تلهٔ ۲۴). */}
            <Link href="/app/tickets">
              <Button size="sm" variant="soft" icon="list"><T>بازگشت به فهرست</T></Button>
            </Link>
            <Badge tone={STATUS_TONE[shown.status] ?? 'default'} dot>
              {t(STATUS_FA[shown.status] ?? shown.status)}
            </Badge>
            {(canManage || isRequester) && (
              <Button size="sm" variant={closed ? 'soft' : 'danger'}
                icon={closed ? 'restore' : 'x'} loading={busyField === 'status'}
                onClick={() => void changeStatus(closed ? 'open' : 'closed')}>
                {closed ? t('بازکردن دوباره') : t('بستن تیکت')}
              </Button>
            )}
            {canManage && !closed && shown.status !== 'resolved' && (
              <Button size="sm" variant="soft" icon="check" loading={busyField === 'status'}
                onClick={() => void changeStatus('resolved')}>
                {t('علامت‌زدن به‌عنوان حل‌شده')}
              </Button>
            )}
          </div>
        } />

      {loadError && <Note tone="danger">{loadError}</Note>}

      {/* ── نوار پاسخگو و اولویت — فقط برای کارشناس ── */}
      {FEATURES.responders && canManage && (
        <Card>
          <SectionTitle icon="users" title="رسیدگی"
            sub="پاسخگو و اولویت این تیکت را اینجا تعیین کنید." />
          <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
            <Field label="کاربر پاسخگو"
              hint={shown.assignedToName
                ? `${t('اکنون')}: ${shown.assignedToName}`
                : t('هنوز کسی مسئول این تیکت نیست.')}>
              <Select value={shown.assignedTo ?? ''} disabled={busyField === 'assign'}
                onChange={(e) => void changeAssignee(e.target.value)}>
                <option value="">{t('تعیین نشده')}</option>
                {candidates.map((c) => (
                  <option key={c.userId} value={c.userId}>
                    {c.fullName} — {t(RESPONDER_FA[c.responderRole] ?? c.responderRole)}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="اولویت">
              <Select value={shown.priority} disabled={busyField === 'priority'}
                onChange={(e) => void changePriority(e.target.value as TicketPriority)}>
                {Object.entries(PRIORITY_FA).map(([k, label]) => (
                  <option key={k} value={k}>{t(label)}</option>
                ))}
              </Select>
            </Field>
          </div>
        </Card>
      )}

      {/* ── ناظران و گزارش تخلف (v1.5) ── */}
      {isApi && shown && <TicketModeration ticketId={id} canManage={canManage} candidates={candidates} myUserId={session.userId} />}

      {/* ── گفتگو ── */}
      <Card>
        <div className="grid gap-2">
          {shown.messages.length === 0 && <Empty icon="message" title="هنوز پیامی نیست" />}
          {shown.messages.map((m) => {
            const mine = m.senderId === session.userId;
            return (
              <div key={m.id} className="glass-sm p-2 flex gap-2"
                style={m.isInternalNote
                  ? { borderInlineStartWidth: 3, borderInlineStartColor: 'rgb(var(--warning))' }
                  : mine
                    ? { borderInlineStartWidth: 3, borderInlineStartColor: 'rgb(var(--accent))' }
                    : undefined}>
                <Avatar name={m.senderName} id={m.senderId || m.senderName} size={30} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-semibold text-sm">{m.senderName}</span>
                    {m.senderId === shown.assignedTo && m.senderId && (
                      <Badge tone="accent"><T>پاسخگو</T></Badge>
                    )}
                    {m.isInternalNote && <Badge tone="warning"><T>یادداشت داخلی</T></Badge>}
                    <span className="text-xs text-muted">
                      {m.createdAtISO ? fromNow(m.createdAtISO) : ''}
                    </span>
                  </div>
                  <p className="text-sm whitespace-pre-wrap" data-i18n-skip>{m.body}</p>
                  {FEATURES.attachments && (
                    <AttachmentList ticketId={shown.id} attachments={m.attachments} />
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </Card>

      {/* ── پاسخ ── */}
      {canReply ? (
        <Card>
          <SectionTitle icon="send" title="پاسخ" />
          {replyError && <Note tone="danger">{replyError}</Note>}
          <Field>
            <Textarea value={reply} onChange={(e) => setReply(e.target.value)} rows={3}
              placeholder={t('پاسخ خود را بنویسید…')} />
          </Field>

          {FEATURES.attachments && (
            <div className="mt-2">
              <AttachmentPicker files={files} onChange={setFiles} disabled={sending} />
            </div>
          )}

          {FEATURES.internalNotes && canManage && (
            <div className="mt-2">
              <Switch checked={internalNote} onChange={setInternalNote}
                label={t('یادداشت داخلی — درخواست‌دهنده آن را نمی‌بیند')} id="internal-note" />
            </div>
          )}

          <Button variant="primary" icon="send" className="mt-2" loading={sending}
            disabled={sending || (!reply.trim() && !files.length)}
            onClick={() => void send()}>
            <T>ارسال پاسخ</T>
          </Button>
        </Card>
      ) : (
        <Note tone="info">
          {closed
            ? t('این تیکت بسته است. برای ادامهٔ گفتگو ابتدا آن را دوباره باز کنید.')
            : t('امکان ارسال پیام در این تیکت برای شما وجود ندارد.')}
        </Note>
      )}

      {shown.reopenedCount > 0 && (
        <p className="text-xs text-faint">
          {t('این تیکت')} {toFaDigits(shown.reopenedCount)} {t('بار دوباره باز شده است.')}
        </p>
      )}
    </div>
  );
}
