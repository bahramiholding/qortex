'use client';
/* خطوط نظارت و تأیید — هم‌تراز با دمو (`demo/src/app.js` › pagePipelines).

   صفحهٔ قبلی سه چیز کم داشت که با هم یعنی «کار نمی‌کند»:

   ۱. ویرایش نداشت. یک خط نظارت را فقط می‌شد ساخت یا حذف کرد؛ اصلاح
      یک مرحله یعنی ساختن دوبارهٔ کل خط.
   ۲. مرحله را با شکل غلط ذخیره می‌کرد — `{role, reviewers}` به‌جای
      `{reviewerUserIds, …}` که دمو و دادهٔ seed دارند. یعنی خطی که
      می‌ساختی با خطوط موجود هم‌شکل نبود.
   ۳. فهرست بازبین‌ها همیشه خالی بود، چون `session.orgId` در حالت api
      خالی می‌آمد. بدون بازبین، خط نظارت چیزی را نگه نمی‌دارد. ریشه‌اش
      در `lib/auth.ts` › localTwin وصله شد.

   فهرست هم به سازمانِ کاربر محدود شد؛ قبلاً خطوط همهٔ سازمان‌ها را
   نشان می‌داد. */
import { useT } from '@/lib/i18n';
import { T } from '@/components/ui/T';
import { useMemo, useState } from 'react';
import { Badge, Button, Card, Empty, Field, Icon, Input, Modal, Note, SectionTitle, Select, StatCard, Switch, Table } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { ROLE_LABEL, type Role } from '@/lib/generated/features';
import { PROJECT_TYPES } from '@/lib/generated/wizard-schema';
import { pipelineFilterSummary, stageReviewerIds } from '@/lib/selectors';
import { toFaDigits } from '@/lib/format';

/* شکل قانونی مرحله — همانی که در seed و دمو هست. هر انحرافی از این،
   خطِ ساخته‌شده را با خطوط موجود ناهم‌شکل می‌کند. */
interface Stage {
  id: string;
  name: string;
  reviewerUserIds: string[];
  mode: 'any' | 'all';
  canApprove: boolean;
  canReject: boolean;
  canRequestRevision: boolean;
  slaDays: number | '';
}
interface PipelineFilter { projectTypes: string[]; creatorUserIds: string[]; minInvest: number | ''; maxInvest: number | '' }
interface Pipeline {
  id: string; orgId: string | null; name: string;
  isActive: boolean; isDefault: boolean; priority: number;
  filter: PipelineFilter; stages: Stage[];
}

const STAGE_MODES: Record<Stage['mode'], { label: string; hint: string }> = {
  any: { label: 'هر یک نفر کافی است', hint: 'اولین بازبینی که تصمیم بگیرد، مرحله را می‌بندد' },
  all: { label: 'همه باید تأیید کنند', hint: 'مرحله تا امضای همهٔ بازبین‌ها باز می‌ماند' },
};
const STAGE_PERMS = [
  ['canApprove', 'تأیید'],
  ['canReject', 'رد'],
  ['canRequestRevision', 'درخواست اصلاح'],
] as const;

const EMPTY_FILTER = (): PipelineFilter => ({ projectTypes: [], creatorUserIds: [], minInvest: '', maxInvest: '' });
const newStage = (n: number): Stage => ({
  id: `st${Date.now()}${Math.floor(Math.random() * 100)}`,
  name: `مرحلهٔ ${toFaDigits(n)}`,
  reviewerUserIds: [], mode: 'any',
  canApprove: true, canReject: true, canRequestRevision: true, slaDays: 3,
});

/** رکورد ذخیره‌شده ممکن است از نگارش قدیمی باشد؛ اینجا یکدست می‌شود. */
function toDraft(p: any, orgId: string | null): Pipeline {
  return {
    id: p?.id ?? `wp${Date.now()}`,
    orgId: p?.orgId ?? orgId,
    name: p?.name ?? '',
    isActive: p?.isActive ?? true,
    isDefault: p?.isDefault ?? false,
    priority: Number(p?.priority) || 100,
    filter: { ...EMPTY_FILTER(), ...(p?.filter ?? {}) },
    stages: (p?.stages ?? []).map((s: any, i: number): Stage => ({
      id: s.id ?? `st${i}`,
      name: s.name ?? '',
      reviewerUserIds: stageReviewerIds(s),
      mode: s.mode === 'all' ? 'all' : 'any',
      canApprove: s.canApprove ?? true,
      canReject: s.canReject ?? true,
      canRequestRevision: s.canRequestRevision ?? true,
      slaDays: s.slaDays ?? '',
    })),
  };
}

export default function PipelinesPage() {
  const t = useT();
  const db = useAppStore((s) => s.db);
  const scope = useLocalScope();   // شناسهٔ محلی، نه شناسهٔ سرور — app-store.ts › useLocalScope
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);

  const [draft, setDraft] = useState<Pipeline | null>(null);
  const [isEdit, setIsEdit] = useState(false);
  const [err, setErr] = useState('');

  const orgUsers = useMemo(
    () => (db.users ?? []).filter((u: any) => u.orgId === scope.orgId),
    [db.users, scope.orgId],
  );
  const userName = (id: string) => orgUsers.find((u: any) => u.id === id)?.name ?? id;

  /* خطِ سازمانِ خودم، به ترتیب اولویت — عدد کمتر زودتر بررسی می‌شود */
  const pipelines: Pipeline[] = useMemo(
    () => (db.reviewPipelines ?? [])
      .filter((p: any) => p.orgId === scope.orgId)
      .map((p: any) => toDraft(p, scope.orgId))
      .sort((a: Pipeline, b: Pipeline) => a.priority - b.priority),
    [db.reviewPipelines, scope.orgId],
  );

  const orphan = pipelines.filter((p) => p.stages.some((s) => !s.reviewerUserIds.length));
  const totalStages = pipelines.reduce((a, p) => a + p.stages.length, 0);

  const openNew = () => {
    setDraft({
      id: `wp${Date.now()}`, orgId: scope.orgId, name: '',
      isActive: true, isDefault: false, priority: (pipelines.length + 1) * 10,
      filter: EMPTY_FILTER(), stages: [newStage(1)],
    });
    setIsEdit(false); setErr('');
  };
  const openEdit = (p: Pipeline) => { setDraft(toDraft(p, scope.orgId)); setIsEdit(true); setErr(''); };

  const patch = (fn: (d: Pipeline) => void) => setDraft((d) => {
    if (!d) return d;
    const copy: Pipeline = { ...d, filter: { ...d.filter }, stages: d.stages.map((s) => ({ ...s, reviewerUserIds: [...s.reviewerUserIds] })) };
    fn(copy);
    return copy;
  });
  const patchStage = (i: number, fn: (s: Stage) => void) => patch((d) => { fn(d.stages[i]); });

  const moveStage = (i: number, delta: number) => patch((d) => {
    const j = i + delta;
    if (j < 0 || j >= d.stages.length) return;
    const [s] = d.stages.splice(i, 1);
    d.stages.splice(j, 0, s);
  });

  const remove = (p: Pipeline) => {
    if (!window.confirm(t(`خط نظارت «${p.name}» حذف شود؟ طرح‌هایی که هم‌اکنون در این خط هستند دست‌نخورده می‌مانند.`))) return;
    commit((d) => { d.reviewPipelines = (d.reviewPipelines ?? []).filter((x: any) => x.id !== p.id); });
    toast('خط نظارت حذف شد.', 'info');
  };

  const clone = (p: Pipeline) => {
    const now = Date.now();
    commit((d) => {
      d.reviewPipelines = [...(d.reviewPipelines ?? []), {
        ...structuredClone(p),
        id: `wp${now}`, name: `${p.name} (کپی)`, isDefault: false, priority: p.priority + 1,
        stages: p.stages.map((s, i) => ({ ...s, id: `st${now}${i}` })),
      }];
    });
    toast('خط نظارت کپی شد.', 'success');
  };

  /* اعتبارسنجی مثل دمو: خطی که ذخیره شود ولی کار نکند، از خطای صریح
     بدتر است. هر شرط دقیقاً می‌گوید کدام مرحله ایراد دارد. */
  const save = () => {
    const d = draft;
    if (!d) return;
    const name = d.name.trim();
    if (!name) return setErr('نام خط نظارت را وارد کنید');
    if (!d.stages.length) return setErr('حداقل یک مرحلهٔ بررسی اضافه کنید');
    const noName = d.stages.findIndex((s) => !s.name.trim());
    if (noName >= 0) return setErr(`نام مرحلهٔ ${toFaDigits(noName + 1)} خالی است`);
    const noRev = d.stages.findIndex((s) => !s.reviewerUserIds.length);
    if (noRev >= 0) return setErr(`مرحلهٔ «${d.stages[noRev].name}» بازبین ندارد`);
    const noPerm = d.stages.findIndex((s) => !s.canApprove && !s.canReject);
    if (noPerm >= 0) return setErr(`مرحلهٔ «${d.stages[noPerm].name}» نه اجازهٔ تأیید دارد نه رد — بازبین کاری نمی‌تواند بکند`);
    if (d.filter.minInvest !== '' && d.filter.maxInvest !== '' && +d.filter.minInvest > +d.filter.maxInvest) {
      return setErr('حداقل سرمایه از حداکثر بیشتر است');
    }

    /* خط پیش‌فرض catch-all است؛ نگه‌داشتن فیلتر روی آن باعث می‌شود
       طرحی که فیلتر ردش کرده، از مسیر fallback دوباره به همان خط
       برگردد. (همان تصمیم دمو.) */
    const rec: Pipeline = {
      ...d, name,
      stages: d.stages.map((s) => ({ ...s, name: s.name.trim() })),
      filter: d.isDefault ? EMPTY_FILTER() : d.filter,
    };

    commit((db2) => {
      let list = (db2.reviewPipelines ?? []) as any[];
      if (rec.isDefault) {
        list = list.map((p) => (p.orgId === rec.orgId && p.id !== rec.id ? { ...p, isDefault: false } : p));
      }
      const idx = list.findIndex((p) => p.id === rec.id);
      db2.reviewPipelines = idx >= 0
        ? list.map((p, i) => (i === idx ? rec : p))
        : [...list, rec];
    });
    setDraft(null);
    toast(`خط نظارت «${name}» ذخیره شد.`, 'success');
  };

  return (
    <div className="grid gap-3">
      <PageHeader icon="workflow" title="خطوط نظارت و تأیید" sub="مسیر بررسی طرح‌ها را شما تعریف می‌کنید"
        action={<Button variant="primary" icon="plus" onClick={openNew}><T>خط نظارت جدید</T></Button>} />
      <Note tone="info"><T>بازبین یک «کاربر مشخص» است نه یک نقش. حالت «همه» برای تصویب چندامضایی به‌کار می‌رود. خط با کمترین «اولویت» که فیلترش منطبق باشد اجرا می‌شود؛ اگر هیچ‌کدام منطبق نبود، خط پیش‌فرض.</T></Note>

      <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))' }}>
        <StatCard icon="workflow" value={toFaDigits(pipelines.length)} label="خط نظارت" />
        <StatCard icon="check" value={toFaDigits(totalStages)} label="مرحلهٔ بررسی" />
        <StatCard icon="users" value={toFaDigits(orgUsers.length)} label="عضو قابل انتخاب" />
        <StatCard icon="alert" value={toFaDigits(orphan.length)} label="خط با مرحلهٔ بی‌بازبین" tone={orphan.length ? 'danger' : 'success'} />
      </div>

      {!orgUsers.length && (
        <Note tone="warning"><T>هیچ عضوی در سازمان شما دیده نمی‌شود، پس بازبینی هم قابل انتخاب نیست. اول از «کاربران و دسترسی‌ها» عضو اضافه کنید.</T></Note>
      )}

      <Card>
        <Table nowrapHead head={['نام', 'اولویت', 'مراحل', 'وضعیت', 'فیلتر', '']}
          empty={<Empty icon="workflow" title="خط نظارتی تعریف نشده" hint="با دکمهٔ «خط نظارت جدید» شروع کنید." />}>
          {pipelines.map((p) => (
            <tr key={p.id}>
              <td className="font-semibold">
                {p.name}
                {p.isDefault && <span style={{ marginInlineStart: 6 }}><Badge tone="accent"><T>پیش‌فرض</T></Badge></span>}
              </td>
              <td className="num text-muted">{toFaDigits(p.priority)}</td>
              <td>
                <div className="flex gap-1 flex-wrap">
                  {p.stages.map((s, i) => (
                    <span key={s.id} className="badge" title={s.slaDays ? t(`مهلت ${s.slaDays} روز`) : STAGE_MODES[s.mode].hint}>
                      {toFaDigits(i + 1)}. {s.name}
                      <span className={`num ${s.reviewerUserIds.length ? 'text-faint' : 'text-[rgb(var(--danger))]'}`}>
                        {' '}({toFaDigits(s.reviewerUserIds.length)})
                      </span>
                    </span>
                  ))}
                  {!p.stages.length && <span className="text-xs text-muted"><T>بدون مرحله</T></span>}
                </div>
              </td>
              <td><Badge tone={p.isActive ? 'success' : 'default'} dot>{p.isActive ? t('فعال') : t('غیرفعال')}</Badge></td>
              {/* filter یک شیء است — هرگز مستقیم در JSX نگذار. */}
              <td className="text-xs text-muted">
                {p.isDefault ? t('بدون فیلتر — همهٔ طرح‌ها') : pipelineFilterSummary(p.filter, {
                  typeLabel: (k) => (PROJECT_TYPES as any)[k]?.label ?? k,
                  userName,
                })}
              </td>
              <td>
                <div className="flex gap-1">
                  <Button size="sm" variant="soft" icon="edit" onClick={() => openEdit(p)}><T>ویرایش</T></Button>
                  <Button size="sm" variant="ghost" icon="copy" aria-label="کپی" title={t('کپی')} onClick={() => clone(p)} />
                  <Button size="sm" variant="danger" icon="trash" aria-label="حذف" title={t('حذف')}
                    disabled={p.isDefault} onClick={() => remove(p)} />
                </div>
              </td>
            </tr>
          ))}
        </Table>
      </Card>

      <Modal open={!!draft} onClose={() => setDraft(null)} title={isEdit ? 'ویرایش خط نظارت' : 'خط نظارت جدید'} wide
        footer={<>
          <Button variant="primary" icon="save" onClick={save}><T>ذخیره خط نظارت</T></Button>
          <Button variant="soft" onClick={() => setDraft(null)}><T>انصراف</T></Button>
        </>}>
        {draft && (
          <div className="grid gap-3">
            <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
              <Field label="نام خط نظارت">
                <Input value={draft.name} onChange={(e) => patch((d) => { d.name = e.target.value; })}
                  placeholder="مثلاً بررسی طرح‌های بالای ۱۰ میلیارد" autoFocus />
              </Field>
              <Field label="اولویت" hint="عدد کمتر = زودتر بررسی می‌شود">
                <Input ltr type="number" min={1} value={draft.priority}
                  onChange={(e) => patch((d) => { d.priority = parseInt(e.target.value, 10) || 100; })} />
              </Field>
            </div>

            <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))' }}>
              <div className="glass-sm p-2">
                <Switch checked={draft.isActive} onChange={(v) => patch((d) => { d.isActive = v; })} label="این خط فعال باشد" />
              </div>
              <div className="glass-sm p-2">
                <Switch checked={draft.isDefault} onChange={(v) => patch((d) => { d.isDefault = v; })}
                  label="خط پیش‌فرض — همهٔ طرح‌های بی‌صاحب" />
                <p className="text-xs text-muted mt-1"><T>با فعال‌کردن این گزینه، فیلترهای زیر نادیده گرفته و پاک می‌شوند.</T></p>
              </div>
            </div>

            {!draft.isDefault && (
              <div className="glass-sm p-3 grid gap-2">
                <SectionTitle icon="filter" title="مسیریابی" sub="چه طرح‌هایی وارد این خط شوند" />
                <Field label="نوع طرح" hint="خالی = هر نوع">
                  <div className="flex gap-2 flex-wrap">
                    {Object.entries(PROJECT_TYPES as Record<string, { label: string }>).map(([k, v]) => {
                      const on = draft.filter.projectTypes.includes(k);
                      return (
                        <button key={k} type="button" className={`badge ${on ? 'badge-accent' : ''}`}
                          aria-pressed={on}
                          onClick={() => patch((d) => {
                            d.filter.projectTypes = on
                              ? d.filter.projectTypes.filter((x) => x !== k)
                              : [...d.filter.projectTypes, k];
                          })}>{v.label}</button>
                      );
                    })}
                  </div>
                </Field>
                <Field label="فقط طرح‌های این اعضا" hint="خالی = از هر کسی">
                  <div className="flex gap-2 flex-wrap">
                    {orgUsers.map((u: any) => {
                      const on = draft.filter.creatorUserIds.includes(u.id);
                      return (
                        <button key={u.id} type="button" className={`badge ${on ? 'badge-accent' : ''}`}
                          aria-pressed={on}
                          onClick={() => patch((d) => {
                            d.filter.creatorUserIds = on
                              ? d.filter.creatorUserIds.filter((x) => x !== u.id)
                              : [...d.filter.creatorUserIds, u.id];
                          })}>{u.name}</button>
                      );
                    })}
                    {!orgUsers.length && <span className="text-xs text-muted"><T>عضوی در سازمان نیست</T></span>}
                  </div>
                </Field>
                <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
                  <Field label="حداقل سرمایه‌گذاری">
                    <Input ltr type="number" value={draft.filter.minInvest} placeholder="بدون محدودیت"
                      onChange={(e) => patch((d) => { d.filter.minInvest = e.target.value === '' ? '' : +e.target.value; })} />
                  </Field>
                  <Field label="حداکثر سرمایه‌گذاری">
                    <Input ltr type="number" value={draft.filter.maxInvest} placeholder="بدون محدودیت"
                      onChange={(e) => patch((d) => { d.filter.maxInvest = e.target.value === '' ? '' : +e.target.value; })} />
                  </Field>
                </div>
              </div>
            )}

            {/* دکمهٔ «افزودن مرحله» قبلاً بی‌فاصله زیر ورودی نام
                می‌چسبید و شبیه بخشی از همان فیلد دیده می‌شد؛ mt-2
                فاصلهٔ بالا را برمی‌گرداند. */}
            <div className="mt-2">
              <SectionTitle icon="workflow" title={`مراحل بررسی (${toFaDigits(draft.stages.length)})`}
                action={<Button size="sm" variant="soft" icon="plus"
                  onClick={() => patch((d) => { d.stages.push(newStage(d.stages.length + 1)); })}><T>افزودن مرحله</T></Button>} />
            </div>

            <div className="grid gap-2">
              {draft.stages.map((st, i) => (
                <div key={st.id} className="glass-sm p-3 grid gap-2">
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <div className="flex items-center gap-2 min-w-0" style={{ flex: 1 }}>
                      <span className="badge num">{toFaDigits(i + 1)}</span>
                      <Input value={st.name} placeholder="نام مرحله" aria-label={t(`نام مرحله ${i + 1}`)}
                        onChange={(e) => patchStage(i, (s) => { s.name = e.target.value; })} />
                    </div>
                    <div className="flex gap-1">
                      <Button size="sm" variant="ghost" icon="arrowUp" aria-label="بالا" title={t('بالا')}
                        disabled={i === 0} onClick={() => moveStage(i, -1)} />
                      <Button size="sm" variant="ghost" icon="arrowDown" aria-label="پایین" title={t('پایین')}
                        disabled={i === draft.stages.length - 1} onClick={() => moveStage(i, 1)} />
                      <Button size="sm" variant="danger" icon="trash" aria-label="حذف مرحله" title={t('حذف مرحله')}
                        onClick={() => patch((d) => { d.stages.splice(i, 1); })} />
                    </div>
                  </div>

                  <Field label="بازبین‌های این مرحله"
                    error={st.reviewerUserIds.length ? undefined : 'حداقل یک بازبین انتخاب کنید'}>
                    <div className="flex gap-1 flex-wrap">
                      {orgUsers.map((u: any) => {
                        const on = st.reviewerUserIds.includes(u.id);
                        return (
                          <button key={u.id} type="button" className={`badge ${on ? 'badge-accent' : ''}`}
                            aria-pressed={on}
                            onClick={() => patchStage(i, (s) => {
                              s.reviewerUserIds = on ? s.reviewerUserIds.filter((x) => x !== u.id) : [...s.reviewerUserIds, u.id];
                            })}>
                            {u.name}
                            <span className="text-faint" style={{ marginInlineStart: 4 }}>
                              {ROLE_LABEL[u.role as Role] ?? u.role}
                            </span>
                          </button>
                        );
                      })}
                      {!orgUsers.length && <span className="text-xs text-muted"><T>عضوی در سازمان نیست</T></span>}
                    </div>
                  </Field>

                  <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
                    <Field label="حالت تأیید" hint={STAGE_MODES[st.mode].hint}>
                      <Select value={st.mode} onChange={(e) => patchStage(i, (s) => { s.mode = e.target.value as Stage['mode']; })}>
                        {Object.entries(STAGE_MODES).map(([k, v]) => <option key={k} value={k}>{t(v.label)}</option>)}
                      </Select>
                    </Field>
                    <Field label="مهلت (روز)" hint="خالی = بدون مهلت">
                      <Input ltr type="number" min={0} value={st.slaDays}
                        onChange={(e) => patchStage(i, (s) => { s.slaDays = e.target.value === '' ? '' : +e.target.value; })} />
                    </Field>
                  </div>

                  <Field label="بازبین این مرحله چه کاری می‌تواند بکند">
                    <div className="flex gap-1 flex-wrap">
                      {STAGE_PERMS.map(([k, label]) => {
                        const on = st[k];
                        return (
                          <button key={k} type="button" className={`badge ${on ? 'badge-accent' : ''}`}
                            aria-pressed={on}
                            onClick={() => patchStage(i, (s) => { s[k] = !s[k]; })}>{t(label)}</button>
                        );
                      })}
                    </div>
                  </Field>
                </div>
              ))}
              {!draft.stages.length && (
                <div className="text-sm text-muted p-2"><T>هنوز مرحله‌ای اضافه نشده — با دکمهٔ «افزودن مرحله» شروع کنید</T></div>
              )}
            </div>

            {err && (
              <p role="alert" className="text-sm flex items-center gap-1" style={{ color: 'rgb(var(--danger))' }}>
                <Icon name="alert" size={15} />{err}
              </p>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
