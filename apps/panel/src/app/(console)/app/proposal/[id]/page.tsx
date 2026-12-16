'use client';
import { T } from '@/components/ui/T';
import { use, useMemo, useState } from 'react';
import Link from 'next/link';
import { Avatar, Badge, Button, Card, Empty, Field, Icon, Modal, Note, SectionTitle, StatCard, Table, Tabs, Textarea } from '@/components/ui';
import { CashFlowChart, ChartFrame, Donut, DonutLegend, Gauge } from '@/components/charts';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { canEditProposals, canManageObservers } from '@/lib/rbac';
import { normalizeWorkflow } from '@/lib/proposals/review-flow';
import { resubmitProposal, submitForReview } from '@/lib/proposals/actions';
import { computeDetailedKPIs } from '@/lib/engine/finance';
import { fmt, fmtDec, fromNow, toFaDigits, toJalali, fmtPct } from '@/lib/format';
import { WIZ_STEPS } from '@/lib/generated/wizard-schema';
import { getPath } from '@/lib/wizard/draft';
import { ProposalToBudgetButton } from '@/components/budget/ProposalToBudget';
import { AiAnalysisPanel } from '@/components/proposals/AiAnalysisPanel';
import { DocumentsPanel } from '@/components/proposals/DocumentsPanel';
import { MoneyDisplayPicker } from '@/components/ui/MoneyDisplayPicker';
import { mr, unitLabel } from '@/lib/budget/meta';
import { rialToDisplay, useMoneyDisplay } from '@/lib/money-display';

/** مبلغ طرح (میلیون ریال در موتور) به ارز و واحد نمایش کاربر — مثل «نمایش مبالغ بر حسب» دمو */
/* ترکیب هزینه هم به ارز/واحد نمایش کاربر (پیش‌تر همیشه میلیون ریال می‌ماند) */
const D = (million: number) => Math.round(rialToDisplay(million * 1_000_000));
const M = (million: number | null | undefined) => (million === null || million === undefined ? '—' : mr(million * 1_000_000));

const TONE: Record<string, any> = { 'تأییدشده': 'success', 'در حال بررسی': 'warning', 'ردشده': 'danger', 'رد شده': 'danger', 'نیازمند اصلاح': 'accent' };
const STEP_LABEL: Record<string, string> = { approved: 'تأییدشده', rejected: 'ردشده', revise: 'نیازمند اصلاح', pending: 'در انتظار تصمیم', idle: 'نوبت نرسیده' };
const STEP_TONE: Record<string, any> = { approved: 'success', rejected: 'danger', revise: 'accent', pending: 'warning', idle: 'default' };

export default function ProposalDetail({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const db = useAppStore((s) => s.db);
  const session = useAppStore((s) => s.session)!;
  const scope = useLocalScope();   // شناسهٔ محلی، نه شناسهٔ سرور — app-store.ts › useLocalScope
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);
  const [tab, setTab] = useState('overview');
  useMoneyDisplay();   // تغییر ارز/واحد ⇒ رندر دوباره
  const [comment, setComment] = useState('');
  const [observerModal, setObserverModal] = useState(false);
  const canObservers = canManageObservers(session?.role);

  const p = (db.proposals ?? []).find((x: any) => x.id === id);
  const kpis = useMemo(() => (p?.wizard ? computeDetailedKPIs(p.wizard) : null), [p]);
  // شاخص‌های نمایشی: اگر طرح دادهٔ ویزارد دارد، از محاسبهٔ زنده خوانده می‌شود تا با
  // تب «مالی» یکی باشد؛ عددهای ذخیره‌شده فقط عکسِ لحظهٔ ذخیره‌اند و با تغییر موتور کهنه می‌شوند.
  const shown = kpis ? { npv: kpis.npv, irr: kpis.irr, bep: kpis.bep, invest: kpis.invest }
    : { npv: p?.npv, irr: p?.irr, bep: p?.bep, invest: p?.invest };
  const comments = (db.proposalComments ?? []).filter((c: any) => c.proposalId === id);
  const versions = db.proposalVersions?.[id] ?? [];
  const observers = (db.proposalObservers ?? []).filter((o: any) => o.proposalId === id);
  const wf = normalizeWorkflow(db.workflowByProposal?.[id]);
  const canEdit = canEditProposals(session?.role);
  const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<string>) => {
    setBusy(true);
    try { toast(await fn(), 'success'); } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); } finally { setBusy(false); }
  };
  const actor = { userId: scope.userId, role: session?.role ?? 'viewer', name: session?.name ?? '', orgId: scope.orgId };

  if (!p) {
    return <Card><Empty icon="alert" title="طرح پیدا نشد" hint="ممکن است حذف شده باشد یا به سازمان دیگری تعلق داشته باشد."
      action={<Link href="/app/proposals"><Button variant="primary"><T>بازگشت به فهرست</T></Button></Link>} /></Card>;
  }

  const addComment = () => {
    if (!comment.trim()) return;
    commit((d) => {
      d.proposalComments = [...(d.proposalComments ?? []), {
        id: `c${Date.now()}`, proposalId: id, authorId: scope.userId, authorName: session.name,
        content: comment.trim(), createdAtISO: new Date().toISOString(),
      }];
    });
    setComment(''); toast('نظر ثبت شد.', 'success');
  };

  const costData = kpis ? [
    { name: 'پرسنل', value: D(kpis.breakdown.personnel) },
    { name: 'مستقیم', value: D(kpis.breakdown.direct) },
    { name: 'انرژی', value: D(kpis.breakdown.energy) },
    { name: 'اجاره', value: D(kpis.breakdown.rent) },
    { name: 'استهلاک', value: D(kpis.breakdown.depreciation) },
    { name: 'سربار', value: D(kpis.breakdown.overhead) },
  ].filter((x) => x.value > 0) : [];

  return (
    <div className="grid gap-3">
      <PageHeader icon="file" title={p.title} sub={`آخرین بروزرسانی ${p.updated}`}
        action={<div className="flex gap-1 flex-wrap">
          <Badge tone={TONE[p.status] ?? 'default'} dot>{p.status}</Badge>
          <MoneyDisplayPicker compact />
          <Button size="sm" variant="soft" icon="print" onClick={() => window.print()}><T>چاپ</T></Button>
          {canEdit && (!wf || wf.status === 'revision') && ['پیش‌نویس', 'نیازمند اصلاح'].includes(p.status) && (
            <Link href={`/app/proposals/new?edit=${p.id}`}><Button size="sm" variant="soft" icon="edit"><T>ویرایش طرح</T></Button></Link>
          )}
          {canEdit && !wf && p.status === 'پیش‌نویس' && (
            <Button size="sm" variant="primary" icon="send" loading={busy} onClick={() => run(() => submitForReview(id, actor))}><T>ارسال برای بررسی</T></Button>
          )}
          {canEdit && wf?.status === 'revision' && (
            <Button size="sm" variant="primary" icon="send" loading={busy} onClick={() => run(() => resubmitProposal(id, actor))}><T>ارسال دوباره پس از اصلاح</T></Button>
          )}
          <Link href="/app/workflow"><Button size="sm" variant="soft" icon="workflow"><T>گردش‌کار</T></Button></Link>
          {/* کورتکس پلاس — سرمایهٔ ثابت طرح به پروژهٔ عمرانی بودجهٔ سالانه */}
          <ProposalToBudgetButton title={p.title} fixedCapitalMillion={kpis ? kpis.investment.fixedCapital : (p.invest ?? 0)}
            location={p.wizard ? [getPath(p.wizard, 'applicant.location.province'), getPath(p.wizard, 'applicant.location.county')].filter(Boolean).join('، ') || undefined : undefined} />
        </div>} />

      <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
        <StatCard icon="trend" value={M(shown.npv)} label={`NPV (${unitLabel()})`} tone={(shown.npv ?? 0) >= 0 ? 'success' : 'danger'} />
        <StatCard icon="percent" value={fmtPct(shown.irr)} label="IRR" tone={(shown.irr ?? 0) > 0 ? 'success' : 'danger'} />
        <StatCard icon="gauge" value={fmtPct(shown.bep)} label="نقطهٔ سربه‌سر" tone="warning" />
        <StatCard icon="currency" value={M(shown.invest)} label={`سرمایه‌گذاری (${unitLabel()})`} />
      </div>

      <Tabs active={tab} onChange={setTab} tabs={[
        { key: 'overview', label: 'نمای کلی', icon: 'dashboard' },
        { key: 'financial', label: 'مالی', icon: 'currency' },
        { key: 'content', label: 'محتوای طرح', icon: 'file' },
        { key: 'comments', label: 'نظرات', icon: 'message', badge: comments.length },
        { key: 'versions', label: 'تاریخچه', icon: 'clock', badge: versions.length },
        { key: 'observers', label: 'ناظران', icon: 'eye', badge: observers.length },
        { key: 'ai', label: 'تحلیل هوشمند', icon: 'sparkles' },
        { key: 'documents', label: 'اسناد', icon: 'paperclip' },
      ]} />

      {tab === 'ai' && <AiAnalysisPanel proposalId={id} title={p.title} kpis={kpis} wizard={p.wizard} />}
      {tab === 'documents' && <DocumentsPanel proposalId={id} canUpload={(session?.role ?? 'viewer') !== 'viewer'} />}

      {tab === 'overview' && (
        <div className="grid gap-3">
          {wf && (
            <Card>
              <SectionTitle icon="workflow" title="مسیر تأیید" sub={wf.pipelineName} />
              <div className="flex gap-2 overflow-x-auto scrollbar-none pb-1">
                {(wf.steps ?? []).map((s: any, i: number) => (
                  <div key={i} className="glass-sm p-2 shrink-0" style={{ minWidth: 170, maxWidth: 240, borderColor: s.status === 'approved' ? 'rgb(var(--success) / .5)' : s.status === 'pending' ? 'rgb(var(--accent) / .5)' : s.status === 'rejected' || s.status === 'revise' ? 'rgb(var(--danger) / .5)' : undefined }}>
                    <div className="flex items-center gap-1 mb-1">
                      <span className="badge num">{toFaDigits(i + 1)}</span>
                      <span className="font-semibold text-sm truncate">{toFaDigits(s.name)}</span>
                    </div>
                    <Badge tone={STEP_TONE[s.status] ?? 'default'} dot>{STEP_LABEL[s.status] ?? s.status}</Badge>
                    {s.decidedBy && <div className="text-xs text-muted mt-1 truncate">{s.decidedBy}{s.decidedAtISO ? ` — ${toJalali(s.decidedAtISO)}` : ''}</div>}
                    {s.note && <div className="text-xs mt-1" style={{ color: 'rgb(var(--danger))' }} data-i18n-skip>«{s.note}»</div>}
                  </div>
                ))}
              </div>
              {(wf.history ?? []).length > 0 && (
                <ul className="grid gap-1 mt-2 text-sm">
                  {wf.history.slice(0, 4).map((h: any, i: number) => (
                    <li key={i} className="flex items-center gap-2">
                      <Icon name={h.tone === 'danger' ? 'x' : h.tone === 'accent' ? 'send' : 'check'} size={14}
                        className={h.tone === 'danger' ? 'text-[rgb(var(--danger))]' : 'text-[rgb(var(--success))]'} />
                      <span>{toFaDigits(h.text)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          )}
          <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(300px, 100%), 1fr))' }}>
            <Card>
              <SectionTitle icon="gauge" title="سربه‌سر" />
              <div className="grid place-items-center"><Gauge value={shown.bep} size={160} sub="از ظرفیت" /></div>
            </Card>
            {costData.length > 0 && (
              <ChartFrame title="ترکیب هزینه" sub={unitLabel()} height={250}>
                <div className="grid gap-2" style={{ alignContent: 'center', height: '100%' }}>
                  <Donut data={costData} height={150} />
                  <DonutLegend data={costData} />
                </div>
              </ChartFrame>
            )}
          </div>
        </div>
      )}

      {tab === 'financial' && (
        kpis ? (
          <div className="grid gap-3">
            <ChartFrame title="جریان نقدی و بازگشت سرمایه" height={280}><CashFlowChart yearly={kpis.yearly} /></ChartFrame>
            <Card>
              <SectionTitle icon="currency" title="صورت مالی" sub={unitLabel()} action={<MoneyDisplayPicker compact />} />
              <Table nowrapHead head={['سال', 'درآمد', 'هزینهٔ متغیر', 'هزینهٔ ثابت', 'مالیات', 'سود خالص', 'جریان نقدی']}>
                {kpis.yearly.map((y) => (
                  <tr key={y.year}>
                    <td className="num">{toFaDigits(y.year)}</td>
                    <td className="num">{M(y.revenue)}</td>
                    <td className="num">{M(y.variableCost)}</td>
                    <td className="num">{M(y.fixedCost)}</td>
                    <td className="num">{M(y.tax)}</td>
                    <td className="num" style={{ color: y.netAfterTax >= 0 ? 'rgb(var(--success))' : 'rgb(var(--danger))' }}>{M(y.netAfterTax)}</td>
                    <td className="num">{M(y.cashFlow)}</td>
                  </tr>
                ))}
              </Table>
            </Card>
          </div>
        ) : <Note tone="info"><T>این طرح با ویزارد کامل ثبت نشده، پس صورت مالی تفصیلی ندارد. فقط KPIهای خلاصه موجود است.</T></Note>
      )}

      {tab === 'content' && (
        p.wizard ? (
          <div className="grid gap-2">
            {WIZ_STEPS.filter((s) => s.blocks.length).map((s) => {
              const filled = s.blocks.filter((b) => b.kind === 'field' && getPath(p.wizard, (b as any).key));
              if (!filled.length) return null;
              return (
                <Card key={s.key}>
                  <SectionTitle icon={s.icon} title={s.title} />
                  <dl className="grid gap-1" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))' }}>
                    {filled.map((b: any) => (
                      <div key={b.key} className="glass-sm p-2">
                        <dt className="text-xs text-muted">{b.label}</dt>
                        <dd className="text-sm">{String(getPath(p.wizard, b.key))}</dd>
                      </div>
                    ))}
                  </dl>
                </Card>
              );
            })}
          </div>
        ) : <Empty title="محتوای تفصیلی ثبت نشده" hint="این طرح پیش از افزودن ویزارد ۲۱ مرحله‌ای ساخته شده است." />
      )}

      {tab === 'comments' && (
        <Card>
          <SectionTitle icon="message" title="نظرات" sub="گفت‌وگوی تیمی روی این طرح" />
          <div className="grid gap-2 mb-3">
            {comments.length ? comments.map((c: any) => (
              <div key={c.id} className="glass-sm p-2 flex gap-2">
                <Avatar name={c.authorName} id={c.authorId} size={30} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-semibold text-sm">{c.authorName}</span>
                    <span className="text-xs text-muted">{fromNow(c.createdAtISO)}</span>
                  </div>
                  <p className="text-sm" data-i18n-skip>{c.content}</p>
                </div>
              </div>
            )) : <Empty icon="message" title="هنوز نظری ثبت نشده" />}
          </div>
          <Field label="نظر جدید">
            <Textarea value={comment} onChange={(e) => setComment(e.target.value)} rows={3} placeholder="نظرتان دربارهٔ این طرح…" />
          </Field>
          <Button variant="primary" icon="send" className="mt-2" onClick={addComment} disabled={!comment.trim()}><T>ثبت نظر</T></Button>
        </Card>
      )}

      {tab === 'versions' && (
        <Card>
          <SectionTitle icon="clock" title="تاریخچهٔ نسخه‌ها" />
          <Table nowrapHead head={['نسخه', 'ویرایش‌کننده', 'تاریخ', 'خلاصهٔ تغییر', 'NPV', 'IRR']}
            empty={<Empty title="هنوز نسخه‌ای ثبت نشده" />}>
            {versions.map((v: any) => (
              <tr key={v.version}>
                <td className="num">{toFaDigits(v.version)}</td>
                <td>{v.editedBy}</td>
                <td className="num text-muted">{v.date}</td>
                <td className="text-sm" data-i18n-skip>{v.summary}</td>
                <td className="num">{M(v.npv)}</td>
                <td className="num">{fmtPct(v.irr)}</td>
              </tr>
            ))}
          </Table>
        </Card>
      )}

      {tab === 'observers' && (
        <Card>
          <SectionTitle icon="eye" title="ناظران این طرح" sub="دسترسی فقط-خواندنی، مستقل از نقش سازمانی"
            action={canObservers ? <Button size="sm" variant="soft" icon="plus" onClick={() => setObserverModal(true)}><T>دعوت ناظر</T></Button> : undefined} />
          <Table nowrapHead head={['ناظر', 'وضعیت', 'دعوت‌شده در', '']} empty={<Empty icon="eye" title="ناظری تعیین نشده" />}>
            {observers.map((o: any) => {
              const u = (db.users ?? []).find((x: any) => x.id === o.userId);
              /* ناظرِ بیرونی کاربرِ سامانه نیست و userId ندارد — با ایمیل یا
                 موبایل دعوت می‌شود (backend: proposal_observers.contact_*). قبلاً
                 اینجا فقط userId خوانده می‌شد و تب «ناظران» با TypeError می‌افتاد. */
              const label = u?.name ?? o.contactEmail ?? o.contactPhone ?? o.userId ?? '—';
              return (
                <tr key={o.id}>
                  <td className="flex items-center gap-2"><Avatar name={label} id={o.userId ?? o.id} size={26} />{label}</td>
                  <td>
                    <Badge tone={o.status === 'active' ? 'success' : 'warning'}>{o.status === 'active' ? 'فعال' : 'در انتظار'}</Badge>
                    {o.inviteCode && o.status !== 'active' && <div className="text-xs text-muted mt-1"><T>کد دعوت:</T> <b className="en num" dir="ltr">{o.inviteCode}</b></div>}
                  </td>
                  <td className="num text-muted">{(o.invitedAtISO ?? o.createdAtISO) ? toJalali(o.invitedAtISO ?? o.createdAtISO) : '—'}</td>
                  <td>{canObservers && <Button size="sm" variant="danger" onClick={() => {
                    commit((d) => { d.proposalObservers = (d.proposalObservers ?? []).filter((x: any) => x.id !== o.id); });
                    toast('دسترسی ناظر لغو شد.', 'info');
                  }}><T>لغو</T></Button>}</td>
                </tr>
              );
            })}
          </Table>
        </Card>
      )}

      <Modal open={observerModal} onClose={() => setObserverModal(false)} title="دعوت ناظر">
        <div className="grid gap-1">
          {(db.users ?? []).filter((u: any) => u.orgId === scope.orgId && u.id !== scope.userId && !observers.some((o: any) => o.userId === u.id)).map((u: any) => (
            <button key={u.id} className="glass-sm p-2 flex items-center gap-2 text-start"
              onClick={() => {
                commit((d) => {
                  d.proposalObservers = [...(d.proposalObservers ?? []), { id: `ob${Date.now()}`, proposalId: id, userId: u.id, contactEmail: u.email, status: 'pending', invitedAtISO: new Date().toISOString() }];
                });
                setObserverModal(false); toast(`${u.name} به‌عنوان ناظر دعوت شد.`, 'success');
              }}>
              <Avatar name={u.name} id={u.id} size={28} />
              <span className="flex-1">{u.name}</span>
              <Icon name="plus" size={15} />
            </button>
          ))}
        </div>
      </Modal>
    </div>
  );
}
