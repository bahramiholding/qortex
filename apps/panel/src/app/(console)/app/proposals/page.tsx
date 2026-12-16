'use client';
/* فهرست طرح‌ها.

   این فهرست عمداً *محلی و سازمانی* است: ویزارد، سطل‌زباله و ویرایش
   همه روی همان دادهٔ محلی کار می‌کنند و جداکردنشان یک کار دیگر است.

   ولی سوپرادمین سازمان ندارد، پس این فهرست برایش همیشه خالی بود — و
   ۶ طرح تجاریِ واقعی که روی سرور ساخته شده بودند هیچ‌جا دیده نمی‌شدند.
   برای او یک نمای «همهٔ طرح‌های پلتفرم» از سرور اضافه شد؛ فقط
   خواندنی، چون ویرایش هنوز به دادهٔ محلی گره خورده است. */
import { useT } from '@/lib/i18n';
import { T } from '@/components/ui/T';
import { useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { Badge, Button, Card, Empty, Field, Icon, Input, Modal, Note, Pagination, Select, Skeleton, Table, rowNumber } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useLocalScope, useSession } from '@/lib/store/app-store';
import { canDeleteProposal, canEditProposals } from '@/lib/rbac';
import { fmt, fmtDec, toFaDigits, toJalali, fmtPct } from '@/lib/format';
import { directoryIsLive, listProposals, type DirectoryProposal } from '@/lib/api/directory-service';
import { Sparkline } from '@/components/charts';
import { debounce, distinct, isCancelled, latestOnly } from '@/lib/async';
import { API_BASE, ensureAccessToken } from '@/lib/api/client';
import { saveBlob } from '@/lib/api/report-service';
import { formatLang } from '@/lib/format';
import { createSavedFilter, deleteSavedFilter, listSavedFilters, savedFiltersLive, type SavedFilter } from '@/lib/api/saved-filter-service';

const STATUSES = ['همه', 'پیش‌نویس', 'در حال بررسی', 'تأییدشده', 'ردشده', 'نیازمند اصلاح'];
const TONE: Record<string, any> = { 'تأییدشده': 'success', 'در حال بررسی': 'warning', 'ردشده': 'danger', 'نیازمند اصلاح': 'accent' };

/* وضعیت روی سرور انگلیسی است (`ProposalStatus` در
   `apps/api/app/models/proposal.py`) ولی رابط فارسی است. ترجمه همین‌جا
   انجام می‌شود تا «draft» خام در جدول فارسی ننشیند. */
const PLATFORM_PAGE_SIZE = 20;

const SERVER_STATUS: Record<string, string> = {
  draft: 'پیش‌نویس', in_progress: 'در حال تکمیل', under_review: 'در حال بررسی',
  approved: 'تأییدشده', rejected: 'ردشده', archived: 'بایگانی',
};

export default function ProposalsPage() {
  const t = useT();
  const db = useAppStore((s) => s.db);
  const session = useSession();
  const canCreate = canEditProposals(session?.role);
  const scope = useLocalScope();   // شناسهٔ محلی، نه شناسهٔ سرور — app-store.ts › useLocalScope
  const isPlatformView = directoryIsLive && session?.role === 'super_admin';
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);

  const [q, setQ] = useState('');
  const [status, setStatus] = useState('همه');
  const [sort, setSort] = useState<'npv' | 'irr' | 'title'>('npv');
  const [selected, setSelected] = useState<string[]>([]);
  const [saveFilter, setSaveFilter] = useState(false);
  /* فیلترهای ذخیره‌شده: سرور (هر کاربر فقط مال خودش) یا محلی همان کاربر */
  const [srvFilters, setSrvFilters] = useState<SavedFilter[]>([]);
  const reloadFilters = async () => { if (savedFiltersLive) { try { setSrvFilters(await listSavedFilters()); } catch { setSrvFilters([]); } } };
  useEffect(() => { void reloadFilters(); }, []);   // eslint-disable-line react-hooks/exhaustive-deps
  const filters: SavedFilter[] = savedFiltersLive ? srvFilters
    : ((db.savedFilters ?? []) as any[]).filter((f) => !f.userId || f.userId === scope.userId).map((f) => ({ id: f.id, name: f.name, q: f.q ?? '', status: f.status ?? 'همه' }));
  const removeFilter = async (id: string) => {
    if (savedFiltersLive) { try { await deleteSavedFilter(id); await reloadFilters(); } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); return; } }
    else commit((d) => { d.savedFilters = (d.savedFilters ?? []).filter((f: any) => f.id !== id); });
    toast('فیلتر حذف شد.', 'info');
  };
  const [filterName, setFilterName] = useState('');

  const [serverRows, setServerRows] = useState<DirectoryProposal[]>([]);
  const [serverLoading, setServerLoading] = useState(false);
  const [serverError, setServerError] = useState('');
  const [serverPage, setServerPage] = useState(1);
  const [serverStatus, setServerStatus] = useState('');

  /* FE-SYNC-03 — نمای پلتفرم: جست‌وجو روی سرور (عنوان، شرکت، سازمان)، با تأخیر ۳۵۰ میلی‌ثانیه (debounce)،
     فقط برای مقدار تازه (distinct) و فقط پاسخ آخرین درخواست (latestOnly — درخواست قبلی لغو می‌شود). */
  const fetchPlatform = useMemo(() => latestOnly((signal: AbortSignal, query: string) => listProposals({ pageSize: 100, q: query, signal })), []);
  const searchPlatform = useMemo(() => debounce(distinct((query: string) => {
    setServerLoading(true);
    void fetchPlatform(query)
      .then((page) => { if (isCancelled(page)) return; setServerRows(page.items); setServerError(''); setServerLoading(false); })
      .catch((e) => { setServerError(e?.message || 'فهرست طرح‌ها از سرور نیامد.'); setServerLoading(false); });
  }), 350), [fetchPlatform]);
  useEffect(() => {
    if (!isPlatformView) return;
    searchPlatform(q.trim());
  }, [isPlatformView, q, searchPlatform]);
  useEffect(() => () => { searchPlatform.cancel(); fetchPlatform.cancel(); }, [searchPlatform, fetchPlatform]);

  const all = (db.proposals ?? []).filter((p: any) => p.orgId === scope.orgId);
  const list = useMemo(() => {
    let r = all;
    if (q.trim()) r = r.filter((p: any) => p.title.includes(q.trim()));
    if (status !== 'همه') r = r.filter((p: any) => p.status === status);
    return [...r].sort((a: any, b: any) => (sort === 'title' ? a.title.localeCompare(b.title, 'fa') : (b[sort] ?? 0) - (a[sort] ?? 0)));
  }, [all, q, status, sort]);

  const remove = (id: string, title: string) => {
    commit((d) => {
      const p = (d.proposals ?? []).find((x: any) => x.id === id);
      d.proposals = (d.proposals ?? []).filter((x: any) => x.id !== id);
      d.trashedProposals = [{ ...p, deletedAtISO: new Date().toISOString(), deletedBy: scope.userId }, ...(d.trashedProposals ?? [])];
    });
    toast(`«${title}» به سطل‌زباله رفت — از آنجا قابل بازیابی است.`, 'info');
  };

  if (isPlatformView) {
    // متن جست‌وجو را سرور اعمال کرده؛ اینجا فقط وضعیت
    const matched = serverRows.filter((p) => !serverStatus || p.status === serverStatus);
    const shown = matched.slice((serverPage - 1) * PLATFORM_PAGE_SIZE, serverPage * PLATFORM_PAGE_SIZE);
    return (
      <div className="grid gap-3">
        <PageHeader icon="file" title="طرح‌های پلتفرم"
          sub={`${toFaDigits(fmt(serverRows.length))} طرح روی همهٔ سازمان‌ها`} />
        {serverError && <Note tone="danger">{serverError}</Note>}
        <Card>
          <Note tone="info">
            <T>این نمای سوپرادمین است و مستقیم از سرور می‌آید — همهٔ طرح‌های همهٔ سازمان‌ها. ویرایش و ویزارد از پنل خودِ سازمان انجام می‌شود.</T>
          </Note>
          <div className="grid gap-2 mt-2 mb-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
            <Field label="جست‌وجو">
              <Input value={q} onChange={(e) => { setQ(e.target.value); setServerPage(1); }}
                placeholder="عنوان طرح یا نام سازمان…" />
            </Field>
            <Field label="وضعیت">
              <Select value={serverStatus} onChange={(e) => { setServerStatus(e.target.value); setServerPage(1); }}>
                <option value="">{t('همه')}</option>
                {Object.entries(SERVER_STATUS).map(([k, label]) => <option key={k} value={k}>{label}</option>)}
              </Select>
            </Field>
          </div>
          {serverLoading ? (
            <div className="grid gap-2">{Array.from({ length: 6 }, (_, i) => <Skeleton key={i} h={38} />)}</div>
          ) : (
            <>
            <Table nowrapHead head={['#', 'عنوان', 'سازمان', 'شرکت', 'صنعت', 'وضعیت', 'NPV', 'IRR', 'آخرین تغییر']}
              empty={<Empty icon="file" title="طرحی روی سرور نیست" />}>
              {shown.map((p, i) => (
                <tr key={p.id}>
                  <td className="num text-muted">{toFaDigits(rowNumber(serverPage, PLATFORM_PAGE_SIZE, i))}</td>
                  <td className="font-semibold">{p.title}</td>
                  <td>{p.orgName ?? '—'}</td>
                  <td className="text-muted">{p.companyName ?? '—'}</td>
                  <td className="text-muted">{p.industry ?? '—'}</td>
                  <td><Badge tone={TONE[SERVER_STATUS[p.status] ?? p.status] ?? 'default'}>
                    {SERVER_STATUS[p.status] ?? p.status ?? '—'}</Badge></td>
                  <td className="num">{p.npv != null ? toFaDigits(fmt(Math.round(p.npv))) : '—'}</td>
                  <td className="num">{p.irr != null ? toFaDigits(fmtDec(p.irr, 1)) : '—'}</td>
                  <td className="num">{p.updatedAtISO ? toJalali(p.updatedAtISO) : '—'}</td>
                </tr>
              ))}
            </Table>
            <Pagination page={serverPage} pageSize={PLATFORM_PAGE_SIZE} total={matched.length} onPage={setServerPage} />
            </>
          )}
        </Card>
      </div>
    );
  }

  return (
    <div className="grid gap-3">
      <PageHeader icon="file" title="طرح‌ها" sub={`${toFaDigits(fmt(all.length))} طرح در این سازمان`}
        action={canCreate ? <Link href="/app/proposals/new"><Button variant="primary" icon="plus"><T>طرح جدید</T></Button></Link> : undefined} />

      <Card>
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}>
          <Field label="جست‌وجو"><Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="عنوان طرح…" /></Field>
          <Field label="وضعیت"><Select value={status} onChange={(e) => setStatus(e.target.value)}>{STATUSES.map((s) => <option key={s} value={s}>{t(s)}</option>)}</Select></Field>
          <Field label="مرتب‌سازی">
            <Select value={sort} onChange={(e) => setSort(e.target.value as any)}>
              <option value="npv">{t('بیشترین NPV')}</option><option value="irr">{t('بیشترین IRR')}</option><option value="title">{t('عنوان')}</option>
            </Select>
          </Field>
          <div className="flex items-end gap-1">
            <Button variant="soft" icon="filter" onClick={() => setSaveFilter(true)}><T>ذخیرهٔ فیلتر</T></Button>
            {savedFiltersLive && session?.role === 'super_admin' && (
              <Button variant="soft" icon="download" onClick={async () => {
                try {
                  const at = await ensureAccessToken();
                  const qs = new URLSearchParams({ ...(q ? { q } : {}), ...(status !== 'همه' ? { status } : {}), page_size: '100' });
                  const res = await fetch(`${API_BASE}/proposals/search/export.csv?${qs}`, { headers: { 'X-Lang': formatLang(), ...(at ? { Authorization: `Bearer ${at}` } : {}) } });
                  if (!res.ok) throw new Error('خروجی CSV ناموفق بود.');
                  saveBlob(await res.blob(), 'proposals.csv');
                } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
              }}><T>خروجی CSV کل پلتفرم</T></Button>
            )}
          </div>
        </div>
        {filters.length > 0 && (
          <div className="flex gap-1 flex-wrap mt-2">
            {filters.map((f) => (
              <span key={f.id} className="badge badge-accent" style={{ gap: 4 }}>
                <button type="button" className="flex items-center gap-1" onClick={() => { setQ(f.q ?? ''); setStatus(f.status || 'همه'); }}>
                  <Icon name="filter" size={11} />{f.name}
                </button>
                <button type="button" aria-label={`حذف فیلتر ${f.name}`} onClick={() => removeFilter(f.id)}><Icon name="x" size={11} /></button>
              </span>
            ))}
          </div>
        )}
      </Card>

      <Card>
        <div className="flex items-center gap-2 mb-2 flex-wrap">
          <span className="text-sm text-muted num">{toFaDigits(fmt(list.length))} نتیجه</span>
          <div className="flex-1" />
          <Link href={selected.length >= 2 ? `/app/compare?ids=${selected.join(',')}` : '#'}>
            <Button size="sm" variant="soft" icon="trend" disabled={selected.length < 2}>
              مقایسه ({toFaDigits(selected.length)})
            </Button>
          </Link>
        </div>
        <Table nowrapHead head={['', 'عنوان طرح', 'وضعیت', 'NPV (میلیون ریال)', 'IRR', 'BEP', 'بروزرسانی', '']}
          empty={<Empty title="طرحی پیدا نشد" hint={canCreate ? 'فیلترها را تغییر دهید یا طرح تازه‌ای بسازید.' : 'فیلترها را تغییر دهید.'}
            action={canCreate ? <Link href="/app/proposals/new"><Button size="sm" variant="primary" icon="plus"><T>طرح جدید</T></Button></Link> : undefined} />}>
          {list.map((p: any) => (
            <tr key={p.id}>
              <td><input type="checkbox" checked={selected.includes(p.id)}
                onChange={(e) => setSelected((s) => (e.target.checked ? [...s, p.id] : s.filter((x) => x !== p.id)))} aria-label={`${t('انتخاب')} ${p.title}`} /></td>
              <td>
                <Link href={`/app/proposal/${p.id}`} className="font-semibold hover:text-accent">{p.title}</Link>
                <div style={{ width: 90, marginTop: 2 }}><Sparkline values={[p.npv * 0.3, p.npv * 0.55, p.npv * 0.8, p.npv, p.npv * 1.05]} height={22} /></div>
              </td>
              <td><Badge tone={TONE[p.status] ?? 'default'} dot>{p.status}</Badge></td>
              <td className="num">{toFaDigits(fmt(p.npv))}</td>
              <td className="num" style={{ color: 'rgb(var(--success))' }}>{fmtPct(p.irr)}</td>
              <td className="num">{fmtPct(p.bep)}</td>
              <td className="num text-muted">{p.updated}</td>
              <td>
                <div className="flex gap-1">
                  <Link href={`/app/proposal/${p.id}`}><Button size="sm" variant="ghost"><Icon name="eye" size={14} /></Button></Link>
                  {canDeleteProposal(session?.role, scope.userId, p.createdByUserId ?? p.createdBy) &&
                    <Button size="sm" variant="danger" onClick={() => remove(p.id, p.title)}><Icon name="trash" size={14} /></Button>}
                </div>
              </td>
            </tr>
          ))}
        </Table>
      </Card>

      <Modal open={saveFilter} onClose={() => setSaveFilter(false)} title="ذخیرهٔ فیلتر"
        footer={<>
          <Button variant="primary" icon="save" onClick={async () => {
            const name = filterName.trim() || 'فیلتر بی‌نام';
            if (savedFiltersLive) {
              try { await createSavedFilter(name, q, status); await reloadFilters(); }
              catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); return; }
            } else {
              commit((d) => { d.savedFilters = [...(d.savedFilters ?? []), { id: `f${Date.now()}`, name, q, status, userId: scope.userId }]; });
            }
            setSaveFilter(false); setFilterName(''); toast('فیلتر ذخیره شد.', 'success');
          }}><T>ذخیره</T></Button>
          <Button variant="ghost" onClick={() => setSaveFilter(false)}><T>انصراف</T></Button>
        </>}>
        <Field label="نام فیلتر" hint="مثلاً «طرح‌های در انتظار بررسی»">
          <Input value={filterName} onChange={(e) => setFilterName(e.target.value)} autoFocus />
        </Field>
      </Modal>
    </div>
  );
}
