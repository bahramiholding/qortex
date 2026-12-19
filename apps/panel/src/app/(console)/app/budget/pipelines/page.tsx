'use client';
/* خطوط نظارت بودجه — همتای «خطوط نظارت و تأیید» طرح‌ها (/app/pipelines) برای لایحهٔ بودجه.

   فهرست خط‌ها + «خط نظارت جدید» + ویرایش/کپی/حذف. هر مرحله یا «نقش بودجه‌ای» دارد (هر عضوی با آن
   نقش می‌تواند تصمیم بگیرد) یا «بازبین مشخص» (فقط همان افراد؛ حالت «همه» = چندامضایی).
   داده در سرویس بودجه است (GET/POST/PUT/DELETE /pipelines) و گارد واقعی آنجاست: ساخت و ویرایش با
   قابلیت budget.manage. پنهان کردن دکمه‌ها اینجا فقط راهنمایی است. */
import { useCallback, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { Badge, Button, Card, Empty, Field, Icon, Input, Modal, Note, SectionTitle, Select, StatCard, Switch, Table, Textarea } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { T } from '@/components/ui/T';
import { useT } from '@/lib/i18n';
import { toEnDigits, toFaDigits } from '@/lib/format';
import { budgetApi } from '@/lib/budget/service';
import { ROLE_LABEL } from '@/lib/budget/meta';
import { STAGE_ROLES } from '@/lib/budget/review-flow';
import type { BudgetPipeline, Member, PipelineStage, StageRole } from '@/lib/budget/types';
import { useBudgetMe, useToast } from '@/components/budget/shared';

type StageDraft = Omit<PipelineStage, 'slaDays'> & { slaDays: number | ''; by: 'role' | 'users' };
interface Draft {
  id?: string; rowVersion?: number; name: string; description: string; isActive: boolean; isDefault: boolean; priority: number;
  years: string; creatorUserIds: string[]; minAmount: number | ''; maxAmount: number | ''; stages: StageDraft[];
}

const MODES = {
  any: { label: 'هر یک نفر کافی است', hint: 'اولین بازبینی که تصمیم بگیرد، مرحله را می‌بندد' },
  all: { label: 'همه باید تأیید کنند', hint: 'مرحله تا امضای همهٔ بازبین‌ها باز می‌ماند' },
} as const;
const PERMS = [['canReject', 'رد'], ['canRequestRevision', 'درخواست اصلاح']] as const;

const newStage = (n: number, role: StageRole = 'council_member'): StageDraft => ({
  id: `s${Date.now()}${n}`, name: `مرحلهٔ ${toFaDigits(n)}`, by: 'role', role, reviewerUserIds: [], mode: 'any',
  canApprove: true, canReject: true, canRequestRevision: true, slaDays: 7,
});

function toDraft(p: BudgetPipeline): Draft {
  return {
    id: p.id, rowVersion: p.rowVersion, name: p.name, description: p.description ?? '', isActive: p.isActive, isDefault: p.isDefault,
    priority: p.priority, years: (p.filter?.fiscalYears ?? []).join('، '), creatorUserIds: p.filter?.creatorUserIds ?? [],
    minAmount: p.filter?.minAmount ?? '', maxAmount: p.filter?.maxAmount ?? '',
    stages: p.stages.map((s) => ({ ...s, slaDays: s.slaDays ?? '', by: s.reviewerUserIds.length ? 'users' : 'role' })),
  };
}

const parseYears = (s: string) => [...new Set(toEnDigits(s).split(/[^\d]+/).filter(Boolean).map(Number).filter((y) => y >= 1300 && y <= 1600))];

export default function BudgetPipelinesPage() {
  const t = useT();
  const { can, me } = useBudgetMe();
  const notify = useToast();
  const [items, setItems] = useState<BudgetPipeline[] | null>(null);
  const [canManage, setCanManage] = useState(false);
  const [members, setMembers] = useState<Member[]>([]);
  const [users, setUsers] = useState<{ id: string; full_name: string }[]>([]);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    budgetApi.pipelines().then((r) => { setItems(r.items); setCanManage(r.can_manage); }).catch((e) => { setItems([]); notify(e); });
  }, [notify]);
  useEffect(load, [load]);
  useEffect(() => {
    budgetApi.members().then(setMembers).catch(() => {});
    if (can('budget.manage')) budgetApi.directory().then((d) => setUsers(d.users)).catch(() => {});
  }, [can]);

  const reviewers = useMemo(() => members.filter((m) => m.role !== 'viewer'), [members]);
  const nameOf = (id: string) => members.find((m) => m.user_id === id)?.display_name || users.find((u) => u.id === id)?.full_name || '—';
  const list = useMemo(() => (items ?? []).slice().sort((a, b) => a.priority - b.priority), [items]);
  const orphan = list.filter((p) => p.stages.some((s) => s.reviewerUserIds.length === 0 && !reviewers.some((m) => m.role === (s.role ?? 'council_member'))));
  const hasDefault = list.some((p) => p.isDefault && p.isActive);

  const patch = (fn: (d: Draft) => void) => setDraft((d) => {
    if (!d) return d;
    const c: Draft = { ...d, creatorUserIds: [...d.creatorUserIds], stages: d.stages.map((s) => ({ ...s, reviewerUserIds: [...s.reviewerUserIds] })) };
    fn(c);
    return c;
  });
  const patchStage = (i: number, fn: (s: StageDraft) => void) => patch((d) => fn(d.stages[i]));
  const move = (i: number, delta: number) => patch((d) => {
    const j = i + delta;
    if (j < 0 || j >= d.stages.length) return;
    const [s] = d.stages.splice(i, 1);
    d.stages.splice(j, 0, s);
  });

  const openNew = () => {
    setErr('');
    setDraft({
      name: '', description: '', isActive: true, isDefault: !hasDefault, priority: (list.length + 1) * 10,
      years: '', creatorUserIds: [], minAmount: '', maxAmount: '',
      stages: [{ ...newStage(1, 'budget_expert'), name: 'بررسی کارشناسی بودجه' }, { ...newStage(2, 'council_member'), name: 'کمیسیون برنامه و بودجه' }],
    });
  };

  const save = async () => {
    const d = draft;
    if (!d) return;
    const name = d.name.trim();
    if (!name) return setErr('نام خط نظارت را وارد کنید');
    if (!d.stages.length) return setErr('حداقل یک مرحلهٔ بررسی اضافه کنید');
    const noName = d.stages.findIndex((s) => !s.name.trim());
    if (noName >= 0) return setErr(`نام مرحلهٔ ${toFaDigits(noName + 1)} خالی است`);
    const noRev = d.stages.findIndex((s) => s.by === 'users' && !s.reviewerUserIds.length);
    if (noRev >= 0) return setErr(`مرحلهٔ «${d.stages[noRev].name}» بازبین ندارد`);
    if (d.minAmount !== '' && d.maxAmount !== '' && +d.minAmount > +d.maxAmount) return setErr('کمینهٔ مبلغ از بیشینه بیشتر است');
    const body: Partial<BudgetPipeline> = {
      name, description: d.description.trim(), isActive: d.isActive, isDefault: d.isDefault, priority: d.priority,
      /* خط پیش‌فرض catch-all است؛ فیلتر روی آن بی‌معناست (همان تصمیم خطوط طرح) */
      filter: d.isDefault ? { fiscalYears: [], creatorUserIds: [], minAmount: null, maxAmount: null } : {
        fiscalYears: parseYears(d.years), creatorUserIds: d.creatorUserIds,
        minAmount: d.minAmount === '' ? null : +d.minAmount, maxAmount: d.maxAmount === '' ? null : +d.maxAmount,
      },
      stages: d.stages.map(({ by, slaDays, ...s }) => ({
        ...s, name: s.name.trim(), role: by === 'role' ? s.role ?? 'council_member' : null,
        reviewerUserIds: by === 'users' ? s.reviewerUserIds : [], slaDays: slaDays === '' ? null : +slaDays,
      })),
    };
    setBusy(true);
    try {
      await budgetApi.savePipeline(body, d.id, d.rowVersion);
      notify(null, `خط نظارت «${name}» ذخیره شد`);
      setDraft(null);
      load();
    } catch (e) { notify(e); load(); } finally { setBusy(false); }
  };

  const remove = async (p: BudgetPipeline) => {
    if (!window.confirm(t(`خط نظارت «${p.name}» حذف شود؟ لایحه‌هایی که هم‌اکنون در این خط هستند دست‌نخورده می‌مانند.`))) return;
    try { await budgetApi.deletePipeline(p.id); notify(null, 'خط نظارت حذف شد'); load(); } catch (e) { notify(e); }
  };
  const clone = async (p: BudgetPipeline) => {
    try {
      await budgetApi.savePipeline({ ...p, id: undefined, name: `${p.name} (کپی)`, isDefault: false, priority: Math.min(999, p.priority + 1) });
      notify(null, 'خط نظارت کپی شد'); load();
    } catch (e) { notify(e); }
  };

  const summary = (p: BudgetPipeline) => {
    if (p.isDefault) return t('بدون فیلتر — همهٔ لایحه‌ها');
    const parts: string[] = [];
    if (p.filter.fiscalYears?.length) parts.push(`${t('سال')} ${toFaDigits(p.filter.fiscalYears.join('، '))}`);
    if (p.filter.minAmount != null) parts.push(`${t('مصارف ≥')} ${toFaDigits(p.filter.minAmount.toLocaleString('en'))}`);
    if (p.filter.maxAmount != null) parts.push(`${t('مصارف ≤')} ${toFaDigits(p.filter.maxAmount.toLocaleString('en'))}`);
    if (p.filter.creatorUserIds?.length) parts.push(`${t('سازنده:')} ${p.filter.creatorUserIds.map(nameOf).join('، ')}`);
    return parts.length ? parts.join('؛ ') : t('بدون فیلتر');
  };

  if (!can('budget.view') && !can('budget.manage')) return <Note tone="warning"><T>برای ماژول بودجه نقشی به شما داده نشده است.</T></Note>;

  return (
    <div className="grid gap-3 min-w-0">
      <PageHeader icon="workflow" title="خطوط نظارت بودجه" sub="مسیر بررسی لایحهٔ بودجه را شما تعریف می‌کنید"
        action={canManage ? <Button variant="primary" icon="plus" onClick={openNew}><T>خط نظارت جدید</T></Button> : undefined} />
      <Note tone="info"><T>هنگام «تقدیم لایحه»، خطی با کمترین «اولویت» که فیلترش (سال مالی، سازنده، جمع مصارف به میلیون ریال) جور باشد اجرا می‌شود؛ اگر هیچ‌کدام جور نبود خط پیش‌فرض، و اگر خطی نبود همان گردش کلاسیک «بررسی و تصویب شورا». پس از تأیید همهٔ مراحل، مصوبهٔ رسمی (شماره، تاریخ، فایل) ثبت و بودجه قفل می‌شود.</T></Note>

      <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))' }}>
        <StatCard icon="workflow" value={toFaDigits(list.length)} label="خط نظارت" />
        <StatCard icon="check" value={toFaDigits(list.reduce((a, p) => a + p.stages.length, 0))} label="مرحلهٔ بررسی" />
        <StatCard icon="users" value={toFaDigits(reviewers.length)} label="عضو بودجه (قابل انتخاب)" />
        <StatCard icon="alert" value={toFaDigits(orphan.length)} label="خط با مرحلهٔ بی‌بازبین" tone={orphan.length ? 'danger' : 'success'} />
      </div>
      {!reviewers.length && (
        <Note tone="warning"><T>هنوز عضوی با نقش بودجه‌ای ندارید؛ اول از</T>{' '}<Link href="/app/budget/settings" className="text-accent font-semibold"><T>تنظیمات بودجه › اعضا و نقش‌ها</T></Link>{' '}<T>عضو اضافه کنید.</T></Note>
      )}

      <Card pad={false}>
        <Table nowrapHead head={['نام', 'اولویت', 'مراحل', 'وضعیت', 'مسیریابی', '']}
          empty={items === null ? <div className="p-4 text-sm text-muted"><T>در حال بارگذاری…</T></div>
            : <Empty icon="workflow" title="خط نظارتی برای بودجه تعریف نشده" hint={canManage ? 'با دکمهٔ «خط نظارت جدید» شروع کنید.' : 'تعریف خط با مدیر مالی است.'} />}>
          {list.map((p) => (
            <tr key={p.id} data-pipeline={p.id}>
              <td className="font-semibold">
                {p.name}
                {p.isDefault && <span style={{ marginInlineStart: 6 }}><Badge tone="accent"><T>پیش‌فرض</T></Badge></span>}
                {p.description && <div className="text-xs text-muted font-normal">{p.description}</div>}
              </td>
              <td className="num text-muted">{toFaDigits(p.priority)}</td>
              <td>
                <div className="flex gap-1 flex-wrap">
                  {p.stages.map((s, i) => (
                    <span key={s.id} className="badge" title={s.slaDays ? t(`مهلت ${s.slaDays} روز`) : MODES[s.mode].hint}>
                      {toFaDigits(i + 1)}. {s.name}
                      <span className="text-faint">{' — '}{s.reviewerUserIds.length
                        ? `${toFaDigits(s.reviewerUserIds.length)} ${t('نفر')}${s.mode === 'all' ? ` (${t('همه')})` : ''}`
                        : t(ROLE_LABEL[s.role ?? 'council_member'])}</span>
                    </span>
                  ))}
                </div>
              </td>
              <td><Badge tone={p.isActive ? 'success' : 'default'} dot>{p.isActive ? t('فعال') : t('غیرفعال')}</Badge></td>
              <td className="text-xs text-muted">{summary(p)}</td>
              <td>
                {canManage && (
                  <div className="flex gap-1">
                    <Button size="sm" variant="soft" icon="edit" onClick={() => { setErr(''); setDraft(toDraft(p)); }}><T>ویرایش</T></Button>
                    <Button size="sm" variant="ghost" icon="copy" aria-label="کپی" title={t('کپی')} onClick={() => clone(p)} />
                    <Button size="sm" variant="danger" icon="trash" aria-label="حذف" title={t('حذف')} onClick={() => remove(p)} />
                  </div>
                )}
              </td>
            </tr>
          ))}
        </Table>
      </Card>

      <Modal open={!!draft} onClose={() => setDraft(null)} title={draft?.id ? 'ویرایش خط نظارت بودجه' : 'خط نظارت جدید بودجه'} wide
        footer={<>
          <Button variant="primary" icon="save" loading={busy} onClick={save}><T>ذخیرهٔ خط نظارت</T></Button>
          <Button variant="soft" onClick={() => setDraft(null)}><T>انصراف</T></Button>
        </>}>
        {draft && (
          <div className="grid gap-3">
            <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
              <Field label="نام خط نظارت">
                <Input value={draft.name} autoFocus placeholder="مثلاً بررسی لایحهٔ سالانه — شورا"
                  onChange={(e) => patch((d) => { d.name = e.target.value; })} />
              </Field>
              <Field label="اولویت" hint="عدد کمتر = زودتر بررسی می‌شود">
                <Input ltr type="number" min={1} max={999} value={draft.priority}
                  onChange={(e) => patch((d) => { d.priority = Math.max(1, Math.min(999, parseInt(e.target.value, 10) || 100)); })} />
              </Field>
            </div>
            <Field label="توضیح (اختیاری)">
              <Textarea rows={2} value={draft.description} onChange={(e) => patch((d) => { d.description = e.target.value; })} />
            </Field>
            <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))' }}>
              <div className="glass-sm p-2"><Switch checked={draft.isActive} onChange={(v) => patch((d) => { d.isActive = v; })} label="این خط فعال باشد" /></div>
              <div className="glass-sm p-2">
                <Switch checked={draft.isDefault} onChange={(v) => patch((d) => { d.isDefault = v; })} label="خط پیش‌فرض — هر لایحه‌ای که خط دیگری نگرفت" />
                <p className="text-xs text-muted mt-1"><T>با فعال‌کردن این گزینه، فیلترهای مسیریابی نادیده گرفته می‌شوند.</T></p>
              </div>
            </div>

            {!draft.isDefault && (
              <div className="glass-sm p-3 grid gap-2">
                <SectionTitle icon="filter" title="مسیریابی" sub="چه لایحه‌هایی وارد این خط شوند" />
                <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}>
                  <Field label="سال‌های مالی" hint="مثلاً ۱۴۰۵، ۱۴۰۶ — خالی = هر سال">
                    <Input value={draft.years} placeholder="همهٔ سال‌ها" onChange={(e) => patch((d) => { d.years = e.target.value; })} />
                  </Field>
                  <Field label="کمینهٔ جمع مصارف" hint="میلیون ریال">
                    <Input ltr type="number" min={0} value={draft.minAmount} placeholder="بدون محدودیت"
                      onChange={(e) => patch((d) => { d.minAmount = e.target.value === '' ? '' : Math.max(0, +e.target.value); })} />
                  </Field>
                  <Field label="بیشینهٔ جمع مصارف" hint="میلیون ریال">
                    <Input ltr type="number" min={0} value={draft.maxAmount} placeholder="بدون محدودیت"
                      onChange={(e) => patch((d) => { d.maxAmount = e.target.value === '' ? '' : Math.max(0, +e.target.value); })} />
                  </Field>
                </div>
                {users.length > 0 && (
                  <Field label="فقط لایحه‌های این افراد" hint="خالی = از هر کسی">
                    <div className="flex gap-1 flex-wrap">
                      {users.map((u) => {
                        const on = draft.creatorUserIds.includes(u.id);
                        return (
                          <button key={u.id} type="button" className={`badge ${on ? 'badge-accent' : ''}`} aria-pressed={on}
                            onClick={() => patch((d) => { d.creatorUserIds = on ? d.creatorUserIds.filter((x) => x !== u.id) : [...d.creatorUserIds, u.id]; })}>
                            {u.full_name}
                          </button>
                        );
                      })}
                    </div>
                  </Field>
                )}
              </div>
            )}

            <div className="mt-2">
              <SectionTitle icon="workflow" title={`مراحل بررسی (${toFaDigits(draft.stages.length)})`}
                action={<Button size="sm" variant="soft" icon="plus" disabled={draft.stages.length >= 12}
                  onClick={() => patch((d) => { d.stages.push(newStage(d.stages.length + 1)); })}><T>افزودن مرحله</T></Button>} />
            </div>
            <div className="grid gap-2">
              {draft.stages.map((st, i) => (
                <div key={st.id} className="glass-sm p-3 grid gap-2" data-stage={i}>
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <div className="flex items-center gap-2 min-w-0" style={{ flex: 1 }}>
                      <span className="badge num">{toFaDigits(i + 1)}</span>
                      <Input value={st.name} placeholder="نام مرحله" aria-label={t(`نام مرحله ${i + 1}`)}
                        onChange={(e) => patchStage(i, (s) => { s.name = e.target.value; })} />
                    </div>
                    <div className="flex gap-1">
                      <Button size="sm" variant="ghost" icon="arrowUp" aria-label="بالا" title={t('بالا')} disabled={i === 0} onClick={() => move(i, -1)} />
                      <Button size="sm" variant="ghost" icon="arrowDown" aria-label="پایین" title={t('پایین')} disabled={i === draft.stages.length - 1} onClick={() => move(i, 1)} />
                      <Button size="sm" variant="danger" icon="trash" aria-label="حذف مرحله" title={t('حذف مرحله')} onClick={() => patch((d) => { d.stages.splice(i, 1); })} />
                    </div>
                  </div>
                  <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
                    <Field label="چه کسی تصمیم می‌گیرد">
                      <Select value={st.by} onChange={(e) => patchStage(i, (s) => { s.by = e.target.value as StageDraft['by']; })}>
                        <option value="role">{t('هر عضو با یک نقش بودجه‌ای')}</option>
                        <option value="users">{t('بازبین‌های مشخص')}</option>
                      </Select>
                    </Field>
                    {st.by === 'role' ? (
                      <Field label="نقش بودجه‌ای">
                        <Select value={st.role ?? 'council_member'} onChange={(e) => patchStage(i, (s) => { s.role = e.target.value as StageRole; })}>
                          {STAGE_ROLES.map((r) => <option key={r} value={r}>{t(ROLE_LABEL[r])}</option>)}
                        </Select>
                      </Field>
                    ) : (
                      <Field label="حالت تأیید" hint={MODES[st.mode].hint}>
                        <Select value={st.mode} onChange={(e) => patchStage(i, (s) => { s.mode = e.target.value as StageDraft['mode']; })}>
                          {Object.entries(MODES).map(([k, v]) => <option key={k} value={k}>{t(v.label)}</option>)}
                        </Select>
                      </Field>
                    )}
                    <Field label="مهلت (روز)" hint="خالی = بدون مهلت">
                      <Input ltr type="number" min={0} value={st.slaDays}
                        onChange={(e) => patchStage(i, (s) => { s.slaDays = e.target.value === '' ? '' : Math.max(0, +e.target.value); })} />
                    </Field>
                  </div>
                  {st.by === 'users' && (
                    <Field label="بازبین‌های این مرحله" error={st.reviewerUserIds.length ? undefined : 'حداقل یک بازبین انتخاب کنید'}>
                      <div className="flex gap-1 flex-wrap">
                        {reviewers.map((m) => {
                          const on = st.reviewerUserIds.includes(m.user_id);
                          return (
                            <button key={m.user_id} type="button" className={`badge ${on ? 'badge-accent' : ''}`} aria-pressed={on}
                              onClick={() => patchStage(i, (s) => { s.reviewerUserIds = on ? s.reviewerUserIds.filter((x) => x !== m.user_id) : [...s.reviewerUserIds, m.user_id]; })}>
                              {m.display_name || nameOf(m.user_id)}
                              <span className="text-faint" style={{ marginInlineStart: 4 }}>{t(ROLE_LABEL[m.role])}</span>
                            </button>
                          );
                        })}
                        {!reviewers.length && <span className="text-xs text-muted"><T>عضو بودجه‌ای نیست</T></span>}
                      </div>
                    </Field>
                  )}
                  <Field label="بازبین این مرحله علاوه بر «تأیید» چه کاری می‌تواند بکند">
                    <div className="flex gap-1 flex-wrap">
                      {PERMS.map(([k, label]) => (
                        <button key={k} type="button" className={`badge ${st[k] ? 'badge-accent' : ''}`} aria-pressed={st[k]}
                          onClick={() => patchStage(i, (s) => { s[k] = !s[k]; })}>{t(label)}</button>
                      ))}
                    </div>
                  </Field>
                </div>
              ))}
            </div>
            {err && (
              <p role="alert" className="text-sm flex items-center gap-1" style={{ color: 'rgb(var(--danger))' }}>
                <Icon name="alert" size={15} />{err}
              </p>
            )}
            {me && !canManage && <Note tone="warning"><T>ذخیره با مدیر مالی است؛ سرور درخواست شما را رد می‌کند.</T></Note>}
          </div>
        )}
      </Modal>
    </div>
  );
}
