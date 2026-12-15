'use client';
/* فهرست تیکت‌ها.

   در حالت api داده از بک‌اند می‌آید و سه چیزی که مالک خواسته بود
   واقعی‌اند: پیوست فایل و تصویر، نقش پاسخگو، و انتخاب کاربر پاسخگو.
   در حالت mock همان رفتار قبلی روی دادهٔ محلی می‌ماند و بخش‌هایی که
   بدون سرور معنا ندارند نمایش داده نمی‌شوند — دکمه‌ای که کلیکش قطعاً
   شکست می‌خورد، بدتر از نبودنش است. */
import { useCallback, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { T } from '@/components/ui/T';
import { Badge, Button, Card, Empty, Field, Input, Modal, Note, Pagination, Select, Skeleton, Table, Textarea, rowNumber } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { AttachmentPicker } from '@/components/tickets/Attachments';
import { isCancelled, latestOnly } from '@/lib/async';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { useT } from '@/lib/i18n';
import { fromNow, toFaDigits } from '@/lib/format';
import {
  FEATURES, createTicket, filesToLocalAttachments, fromLocal, listCategories, listTickets, myOrganizations,
  ticketError, ticketMode, uploadAttachments,
  type LocalTicket, type Membership, type TicketCategory, type TicketPriority, type TicketScope,
  type TicketStatus, type TicketSummary,
} from '@/lib/api/ticket-service';

const PRIORITY_TONE: Record<string, 'danger' | 'warning' | 'default' | 'accent'> = {
  urgent: 'danger', high: 'danger', medium: 'warning', low: 'default',
};
const PRIORITY_FA: Record<string, string> = {
  urgent: 'فوری', high: 'زیاد', medium: 'متوسط', low: 'کم',
};
const STATUS_FA: Record<string, string> = {
  open: 'باز', pending: 'در انتظار پاسخ', in_progress: 'در حال رسیدگی',
  resolved: 'حل شده', closed: 'بسته',
};
const STATUS_TONE: Record<string, 'success' | 'warning' | 'accent' | 'default'> = {
  open: 'success', pending: 'warning', in_progress: 'accent',
  resolved: 'accent', closed: 'default',
};

const EMPTY_FORM = {
  subject: '', body: '', priority: 'medium' as TicketPriority,
  categoryId: '', scope: 'platform' as TicketScope, orgId: '',
};

const PAGE_SIZE = 20;

export default function TicketsPage() {
  const t = useT();
  const router = useRouter();
  const db = useAppStore((s) => s.db);
  const session = useAppStore((s) => s.session)!;
  const scope = useLocalScope();   // شناسهٔ محلی، نه شناسهٔ سرور — app-store.ts › useLocalScope
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);

  const isApi = ticketMode === 'api';

  const [tickets, setTickets] = useState<TicketSummary[]>([]);
  const [cats, setCats] = useState<TicketCategory[]>([]);
  const [orgs, setOrgs] = useState<Membership[]>([]);
  const [loading, setLoading] = useState(isApi);
  const [loadError, setLoadError] = useState('');

  const [statusFilter, setStatusFilter] = useState<TicketStatus | ''>('');
  const [search, setSearch] = useState('');
  const [priorityFilter, setPriorityFilter] = useState('');
  const [page, setPage] = useState(1);
  /* جستجو با تأخیر می‌رود، نه با هر حرف: بدون این، تایپ «فاکتور» شش
     درخواست پشت‌سرهم می‌فرستد و پاسخ‌ها می‌توانند بی‌ترتیب برسند. */
  const [debouncedSearch, setDebouncedSearch] = useState('');

  const [open, setOpen] = useState(false);
  const [f, setF] = useState(EMPTY_FORM);
  const [files, setFiles] = useState<File[]>([]);
  const [sending, setSending] = useState(false);
  const [formError, setFormError] = useState('');

  /* ── بارگذاری ────────────────────────────────────── */
  const localTickets = useMemo<TicketSummary[]>(
    () => ((db.tickets ?? []) as LocalTicket[]).map(fromLocal),
    [db.tickets],
  );

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(search.trim()), 350);
    return () => clearTimeout(timer);
  }, [search]);

  /* switchMap: جست‌وجوی تازه درخواست قبلی را لغو می‌کند و پاسخ کهنه روی فهرست نمی‌نشیند (lib/async.ts) */
  const fetchTickets = useMemo(() => latestOnly((signal: AbortSignal, status: TicketStatus | '', q: string) =>
    listTickets({ status, search: q }, signal)), []);
  const reload = useCallback(async () => {
    if (!isApi) return;
    setLoadError('');
    try {
      const page = await fetchTickets(statusFilter, debouncedSearch);
      if (isCancelled(page)) return;
      setTickets(page.items);
    } catch (e) {
      setLoadError(ticketError(e, 'فهرست تیکت‌ها خوانده نشد.'));
    } finally {
      setLoading(false);
    }
  }, [isApi, statusFilter, debouncedSearch]);

  useEffect(() => { void reload(); }, [reload]);

  useEffect(() => {
    if (!isApi) {
      setCats((db.ticketCategories ?? []).map((c: Record<string, unknown>) => ({
        id: String(c.id), orgId: (c.orgId as string) ?? null, name: String(c.name),
        colorHex: String(c.colorHex ?? '#64748b'), isActive: c.isActive !== false,
      })));
      return;
    }
    // موضوع‌ها و سازمان‌ها یک بار خوانده می‌شوند — با هر فیلتر عوض نمی‌شوند
    void listCategories().then(setCats).catch(() => setCats([]));
    void myOrganizations().then(setOrgs).catch(() => setOrgs([]));
  }, [isApi, db.ticketCategories]);

  const rows = isApi ? tickets : localTickets;
  const catName = (id: string | null) => cats.find((c) => c.id === id)?.name ?? '—';

  /* مدیر سازمان و سوپرادمین به «تنظیمات تیکت» دسترسی دارند — همان‌جا
     نقش پاسخگو تعریف می‌شود. */
  const canOpenSettings = session.role === 'super_admin'
    || (FEATURES.responders ? orgs.some((o) => o.orgRole === 'org_admin') : session.role === 'org_admin');

  /* ── ثبت تیکت ────────────────────────────────────── */
  const scopeOptions = useMemo(() => {
    const list: { value: string; label: string }[] = [
      { value: 'platform:', label: t('پشتیبانی فنی سامانه') },
    ];
    for (const o of orgs) {
      if (!o.canTicketOrg) continue;
      list.push({ value: `organization:${o.orgId}`, label: `${t('سازمان')} — ${o.orgName}` });
    }
    return list;
  }, [orgs, t]);

  const submit = async () => {
    setFormError('');
    if (!isApi) {
      let localFiles: Awaited<ReturnType<typeof filesToLocalAttachments>> = [];
      try { localFiles = await filesToLocalAttachments(files); } catch (e) { setFormError(String((e as Error).message)); return; }
      commit((d) => {
        const n = (d.tickets ?? []).length + 1;
        d.tickets = [{
          id: `t${Date.now()}`, ticketNumber: `TCK-${String(n).padStart(6, '0')}`,
          subject: f.subject.trim(), categoryId: f.categoryId || cats[0]?.id, priority: f.priority,
          status: 'open', orgId: scope.orgId, createdByUserId: scope.userId,
          createdByName: session.name, createdAtISO: new Date().toISOString(),
          lastMessageAtISO: new Date().toISOString(),
          messages: [{
            id: `m${Date.now()}`, authorName: session.name, authorIsAgent: false,
            content: f.body.trim(), createdAtISO: new Date().toISOString(),
            attachments: localFiles,
          }],
        }, ...(d.tickets ?? [])];
      });
      setOpen(false); setF(EMPTY_FORM); setFiles([]);
      toast('تیکت ثبت شد.', 'success');
      return;
    }

    setSending(true);
    try {
      const created = await createTicket({
        subject: f.subject, body: f.body, scope: f.scope,
        orgId: f.orgId || null, categoryId: f.categoryId || null, priority: f.priority,
      });

      /* پیوست به *پیام اول* بسته می‌شود، نه به تیکت. اگر آپلود شکست
         بخورد تیکت را دور نمی‌ریزیم — متن ثبت شده و کاربر می‌تواند
         فایل را در صفحهٔ تیکت دوباره بفرستد. */
      if (files.length) {
        try {
          await uploadAttachments(created.id, created.messages[0]?.id ?? '', files);
        } catch (e) {
          toast(ticketError(e, 'تیکت ثبت شد ولی فایل‌ها فرستاده نشدند.'), 'error');
        }
      }

      setOpen(false); setF(EMPTY_FORM); setFiles([]);
      toast('تیکت ثبت شد.', 'success');
      router.push(`/app/tickets/${created.id}`);
    } catch (e) {
      setFormError(ticketError(e, 'ثبت تیکت انجام نشد.'));
    } finally {
      setSending(false);
    }
  };

  const canSubmit = f.subject.trim().length >= 3 && f.body.trim().length > 0 && !sending;

  /* صفحه‌بندی سمت مرورگر است چون فهرست تیکت از قبل کامل خوانده می‌شود
     (سرویس تیکت صفحه‌بندی سروری ندارد). با رشد داده باید به سرور
     منتقل شود — بند ۹ ROADMAP.md. */
  const shownRows = rows.filter((r) => !priorityFilter || r.priority === priorityFilter);
  const paged = shownRows.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  return (
    <div className="grid gap-3">
      <PageHeader icon="message" title="تیکت‌های پشتیبانی"
        sub={`${toFaDigits(shownRows.length)} ${t('تیکت')}`}
        action={
          <div className="flex gap-1 flex-wrap">
            {canOpenSettings && (
              <Link href="/app/tickets/settings">
                <Button variant="soft" icon="settings"><T>تنظیمات تیکت</T></Button>
              </Link>
            )}
            <Button variant="primary" icon="plus" onClick={() => { setFormError(''); setOpen(true); }}>
              <T>تیکت جدید</T>
            </Button>
          </div>
        } />

      {loadError && <Note tone="danger">{loadError}</Note>}

      <Card>
        <div className="flex gap-2 flex-wrap mb-3">
          <Field label="وضعیت" className="min-w-0">
            <Select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value as TicketStatus | ''); setPage(1); }}>
              <option value="">{t('همه')}</option>
              {Object.entries(STATUS_FA).map(([k, label]) => (
                <option key={k} value={k}>{t(label)}</option>
              ))}
            </Select>
          </Field>
          <Field label="اولویت" className="min-w-0">
            <Select value={priorityFilter} onChange={(e) => { setPriorityFilter(e.target.value); setPage(1); }}>
              <option value="">{t('همه')}</option>
              {Object.entries(PRIORITY_FA).map(([k, label]) => (
                <option key={k} value={k}>{t(label)}</option>
              ))}
            </Select>
          </Field>
          <Field label="جستجو" className="min-w-0">
            <Input value={search} onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              placeholder={t('موضوع یا شمارهٔ تیکت')} />
          </Field>
        </div>

        {loading ? (
          <div className="grid gap-2">
            {[0, 1, 2].map((i) => <Skeleton key={i} h={34} />)}
          </div>
        ) : (
          <>
          {/* گوشی: کارت به‌جای جدول ۹ستونه (شماره و موضوع بریده می‌شد) */}
          <div className="md:hidden grid gap-2">
            {paged.length === 0 && <Empty icon="message" title="تیکتی ندارید" hint="با دکمهٔ «تیکت جدید» اولین تیکت را ثبت کنید." />}
            {paged.map((row) => (
              <Link key={row.id} href={`/app/tickets/${row.id}`} className="glass-sm p-3 grid gap-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold min-w-0 truncate">{row.subject}</span>
                  <Badge tone={STATUS_TONE[row.status] ?? 'default'} dot>{t(STATUS_FA[row.status] ?? row.status)}</Badge>
                </div>
                <div className="flex items-center gap-2 flex-wrap text-xs text-muted">
                  <span className="num en">{row.number}</span>
                  <span>· {catName(row.categoryId)}</span>
                  <Badge tone={PRIORITY_TONE[row.priority] ?? 'default'}>{t(PRIORITY_FA[row.priority] ?? row.priority)}</Badge>
                  <span>· {row.lastMessageAtISO ? fromNow(row.lastMessageAtISO) : '—'}</span>
                </div>
              </Link>
            ))}
          </div>
          <div className="hidden md:block">
          <Table nowrapHead
            head={['#', 'شماره', 'موضوع', 'دسته', 'اولویت', 'وضعیت', 'پاسخگو', 'آخرین فعالیت', 'عملیات']}
            empty={<Empty icon="message" title="تیکتی ندارید"
              hint="با دکمهٔ «تیکت جدید» اولین تیکت را ثبت کنید." />}>
            {paged.map((row, i) => (
              <tr key={row.id}>
                <td className="num text-muted">{toFaDigits(rowNumber(page, PAGE_SIZE, i))}</td>
                <td className="num text-muted en">{row.number}</td>
                <td className="font-semibold">{row.subject}</td>
                <td>{catName(row.categoryId)}</td>
                <td>
                  <Badge tone={PRIORITY_TONE[row.priority] ?? 'default'}>
                    {t(PRIORITY_FA[row.priority] ?? row.priority)}
                  </Badge>
                </td>
                <td>
                  <Badge tone={STATUS_TONE[row.status] ?? 'default'} dot>
                    {t(STATUS_FA[row.status] ?? row.status)}
                  </Badge>
                </td>
                <td className="text-sm">
                  {row.assignedToName ?? <span className="text-faint">{t('تعیین نشده')}</span>}
                </td>
                <td className="text-muted text-sm">
                  {row.lastMessageAtISO ? fromNow(row.lastMessageAtISO) : '—'}
                </td>
                <td>
                  <Link href={`/app/tickets/${row.id}`}>
                    <Button size="sm" variant="ghost" icon="chevronLeft"><T>باز کردن</T></Button>
                  </Link>
                </td>
              </tr>
            ))}
          </Table>
          </div>
          <Pagination page={page} pageSize={PAGE_SIZE} total={shownRows.length} onPage={setPage} />
          </>
        )}
      </Card>

      <Modal open={open} onClose={() => setOpen(false)} title="تیکت جدید"
        footer={<>
          <Button variant="primary" icon="send" loading={sending} disabled={!canSubmit} onClick={() => void submit()}>
            <T>ارسال</T>
          </Button>
          <Button variant="ghost" onClick={() => setOpen(false)}><T>انصراف</T></Button>
        </>}>
        <div className="grid gap-2">
          {formError && <Note tone="danger">{formError}</Note>}

          {FEATURES.responders && (
            <Field label="ارسال به"
              hint={scopeOptions.length === 1
                ? t('شما هنوز عضو فعال هیچ سازمانی نیستید، پس فقط به پشتیبانی سامانه می‌توانید تیکت بزنید.')
                : undefined}>
              <Select value={`${f.scope}:${f.orgId}`} onChange={(e) => {
                const [scope, orgId] = e.target.value.split(':');
                setF({ ...f, scope: scope as TicketScope, orgId: orgId ?? '' });
              }}>
                {scopeOptions.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
              </Select>
            </Field>
          )}

          <Field label="موضوع">
            <Input value={f.subject} onChange={(e) => setF({ ...f, subject: e.target.value })} autoFocus />
          </Field>

          <div className="grid gap-2" style={{ gridTemplateColumns: '1fr 1fr' }}>
            <Field label="دسته">
              <Select value={f.categoryId} onChange={(e) => setF({ ...f, categoryId: e.target.value })}>
                <option value="">{t('انتخاب کنید')}</option>
                {cats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </Select>
            </Field>
            <Field label="اولویت">
              <Select value={f.priority} onChange={(e) => setF({ ...f, priority: e.target.value as TicketPriority })}>
                <option value="low">{t('کم')}</option>
                <option value="medium">{t('متوسط')}</option>
                <option value="high">{t('زیاد')}</option>
                <option value="urgent">{t('فوری')}</option>
              </Select>
            </Field>
          </div>

          <Field label="شرح مشکل">
            <Textarea value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} rows={4} />
          </Field>

          {FEATURES.attachments && (
            <Field label="پیوست">
              <AttachmentPicker files={files} onChange={setFiles} disabled={sending} />
            </Field>
          )}
        </div>
      </Modal>
    </div>
  );
}
