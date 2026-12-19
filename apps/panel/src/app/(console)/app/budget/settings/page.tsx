'use client';
/* تنظیمات بودجه — پروفایل، تقویم، قواعد، اعضا، کدینگ، فعالیت‌ها (بخش ۱۳: app/budget/settings).
   مهلت‌ها و آستانه‌ها «پیش‌فرض قابل‌ویرایش»اند، نه حکم کد. تغییر قاعده در سابقهٔ حسابرسی ثبت می‌شود. */
import { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Card, Empty, Field, Input, Note, SectionTitle, Select, Table, Tabs } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { T } from '@/components/ui/T';
import { Opt } from '@/components/ui/T';
import { useI18n } from '@/lib/i18n';
import { budgetApi } from '@/lib/budget/service';
import { CAP_LABEL, JALALI_MONTHS, PROFILE_LABEL, ROLE_LABEL, faNum } from '@/lib/budget/meta';
import type { Activity, BudgetProfile, BudgetRole, ChartNode, Member, RuleDef } from '@/lib/budget/types';
import { useBudgetMe, useToast } from '@/components/budget/shared';

export default function BudgetSettings() {
  const { can } = useBudgetMe();
  const [tab, setTab] = useState('profile');
  const [profile, setProfile] = useState<BudgetProfile | null>(null);
  const notify = useToast();
  const load = useCallback(() => { budgetApi.profile().then(setProfile).catch(notify); }, [notify]);
  useEffect(load, [load]);
  if (!can('budget.manage')) return <Note tone="warning">تنظیمات بودجه با مدیر مالی یا مدیر سازمان است.</Note>;
  if (!profile) return <Note tone="info">ابتدا از صفحهٔ «بودجهٔ سالانه» پروفایل را بسازید.</Note>;
  return (
    <div className="grid gap-4 min-w-0">
      <PageHeader icon="settings" title="تنظیمات بودجه" sub={PROFILE_LABEL[profile.kind]} />
      <Tabs active={tab} onChange={setTab} tabs={[
        { key: 'profile', label: 'پروفایل و تقویم', icon: 'calendar' }, { key: 'rules', label: 'قواعد کنترلی', icon: 'shield' },
        { key: 'members', label: 'اعضا و نقش‌ها', icon: 'users' }, { key: 'chart', label: 'کدینگ', icon: 'layers' },
        { key: 'activities', label: 'فعالیت‌ها', icon: 'target' },
      ]} />
      {tab === 'profile' && <ProfileTab profile={profile} onSaved={setProfile} />}
      {tab === 'rules' && <RulesTab profile={profile} onSaved={setProfile} />}
      {tab === 'members' && <MembersTab />}
      {tab === 'chart' && <ChartTab />}
      {tab === 'activities' && <ActivitiesTab />}
    </div>
  );
}

function ProfileTab({ profile, onSaved }: { profile: BudgetProfile; onSaved: (p: BudgetProfile) => void }) {
  const notify = useToast();
  const [p, setP] = useState(profile);
  const [busy, setBusy] = useState(false);
  useEffect(() => setP(profile), [profile]);
  const save = async () => {
    setBusy(true);
    try { onSaved(await budgetApi.saveProfile({ name: p.name, approval_body: p.approval_body, fiscal_year_start: p.fiscal_year_start, calendar: p.calendar })); notify(null, 'ذخیره شد'); }
    catch (e) { notify(e); } finally { setBusy(false); }
  };
  return (
    <Card>
      <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
        <Field label="نام"><Input value={p.name} onChange={(e) => setP({ ...p, name: e.target.value })} /></Field>
        <Field label="مرجع تصویب"><Input value={p.approval_body} onChange={(e) => setP({ ...p, approval_body: e.target.value })} /></Field>
        <Field label="ماه شروع سال مالی">
          <Select value={p.fiscal_year_start} onChange={(e) => setP({ ...p, fiscal_year_start: Number(e.target.value) })}>
            {JALALI_MONTHS.map((m, i) => <Opt key={m} value={i + 1}>{m}</Opt>)}
          </Select>
        </Field>
      </div>
      <SectionTitle icon="calendar" title="تقویم بودجه" sub="سامانه ۳۰ روز پیش از هر مهلت هشدار M05 می‌دهد" />
      {Object.keys(p.calendar).length === 0 ? <Empty icon="calendar" title="مهلتی تعریف نشده" hint="برای این پروفایل مرجع و مهلت را خودتان وارد کنید." /> : (
        <div className="grid gap-2">
          {Object.entries(p.calendar).map(([k, c]) => (
            /* موبایل: عنوان یک ردیف کامل و سه ورودی زیرش؛ از md به بعد همه در یک ردیف */
            <div key={k} className="glass-sm p-2 grid gap-2 items-end grid-cols-2 md:grid-cols-[minmax(0,2fr)_130px_90px_130px] [&>*:nth-child(2)]:col-span-2 md:[&>*:nth-child(2)]:col-span-1">
              <div className="min-w-0 col-span-2 md:col-span-1"><div className="font-semibold text-sm"><T>{c.label}</T></div><div className="text-xs text-muted"><T>{c.legal_ref}</T></div></div>
              {c.days_after_approval !== undefined ? (
                <Field label="روز پس از تصویب"><Input ltr value={c.days_after_approval} onChange={(e) => setP({ ...p, calendar: { ...p.calendar, [k]: { ...c, days_after_approval: Number(e.target.value) || 0 } } })} /></Field>
              ) : (
                <>
                  <Field label="ماه"><Select value={c.month ?? ''} onChange={(e) => setP({ ...p, calendar: { ...p.calendar, [k]: { ...c, month: Number(e.target.value) || null } } })}>
                    <Opt value="">—</Opt>{JALALI_MONTHS.map((m, i) => <Opt key={m} value={i + 1}>{m}</Opt>)}</Select></Field>
                  <Field label="روز"><Input ltr value={c.day ?? ''} onChange={(e) => setP({ ...p, calendar: { ...p.calendar, [k]: { ...c, day: Number(e.target.value) || null } } })} /></Field>
                  <Field label="سال"><Select value={c.year_offset ?? 0} onChange={(e) => setP({ ...p, calendar: { ...p.calendar, [k]: { ...c, year_offset: Number(e.target.value) } } })}>
                    <Opt value={-1}>سال قبل</Opt><Opt value={0}>همان سال</Opt><Opt value={1}>سال بعد</Opt></Select></Field>
                </>
              )}
            </div>
          ))}
        </div>
      )}
      <Note tone="warning">مهلت‌ها پیش‌فرض‌اند و پیش از عرضه باید با مشاور حقوقی تأیید شوند (مثلاً مهلت تفریغ شهرداری: قانون شهرداری «آخر اردیبهشت» یا قانون درآمد پایدار «پایان شهریور»).</Note>
      <div className="flex justify-end mt-3"><Button variant="primary" icon="save" loading={busy} onClick={save}>ذخیره</Button></div>
    </Card>
  );
}

function RulesTab({ profile, onSaved }: { profile: BudgetProfile; onSaved: (p: BudgetProfile) => void }) {
  const notify = useToast();
  const [rules, setRules] = useState<RuleDef[]>(profile.rules);
  const [busy, setBusy] = useState(false);
  useEffect(() => setRules(profile.rules), [profile]);
  const set = (code: string, patch: Partial<RuleDef>) => setRules(rules.map((r) => (r.code === code ? { ...r, ...patch } : r)));
  const save = async () => {
    setBusy(true);
    try {
      const changed = rules.filter((r) => JSON.stringify(r) !== JSON.stringify(profile.rules.find((x) => x.code === r.code)))
        .map((r) => ({ code: r.code, severity: r.severity, ...(r.scope === 'budget' && !r.expr.startsWith('builtin:') ? { expr: r.expr } : {}), threshold: r.threshold }));
      onSaved(await budgetApi.saveProfile({ rules: changed }));
      notify(null, 'قواعد ذخیره و در سابقهٔ حسابرسی ثبت شد');
    } catch (e) { notify(e); } finally { setBusy(false); }
  };
  return (
    <Card pad={false}>
      <div className="p-3"><Note tone="info"><T>قاعدهٔ «خطا» ارسال برای تصویب را می‌بندد؛ «هشدار» فقط در لایحه چاپ می‌شود. عبارت‌ها زبان امن قاعده‌اند — مثل</T>{' '}<span className="num" dir="ltr">sum(class=capex) / sum(kind=use) &gt;= 0.40</span></Note></div>
      <Table head={['کد', 'قاعده', 'عبارت', 'شدت']}>
        {rules.map((r) => (
          <tr key={r.code}>
            <td><Badge tone={r.severity === 'error' ? 'danger' : r.severity === 'warning' ? 'warning' : 'default'}>{r.code}</Badge></td>
            <td className="min-w-[160px]"><T>{r.title}</T>{r.legal_ref && <div className="text-xs text-muted"><T>{r.legal_ref}</T></div>}</td>
            <td className="min-w-[280px]">
              {r.scope === 'budget' && !r.expr.startsWith('builtin:')
                ? <Input ltr value={r.expr} onChange={(e) => set(r.code, { expr: e.target.value })} className="text-xs" />
                : <span className="text-xs text-muted num" dir="ltr">{r.expr}</span>}
            </td>
            <td className="w-[120px]">
              <Select value={r.severity} onChange={(e) => set(r.code, { severity: e.target.value as RuleDef['severity'] })}>
                <Opt value="error">خطا</Opt><Opt value="warning">هشدار</Opt><Opt value="off">خاموش</Opt>
              </Select>
            </td>
          </tr>
        ))}
      </Table>
      <div className="p-3 flex justify-end"><Button variant="primary" icon="save" loading={busy} onClick={save}>ذخیرهٔ قواعد</Button></div>
    </Card>
  );
}

function MembersTab() {
  const notify = useToast();
  const [members, setMembers] = useState<Member[]>([]);
  const [dir, setDir] = useState<{ users: { id: string; full_name: string; email: string }[]; departments: { id: string; name: string }[] }>({ users: [], departments: [] });
  const [f, setF] = useState<{ user_id: string; role: BudgetRole; unit_id: string }>({ user_id: '', role: 'budget_expert', unit_id: '' });
  /* اگر مدیر به خودش نقش بدهد (یا بگیرد)، مجوزهای خودِ او هم عوض می‌شود — زمینهٔ /me باید تازه شود
     وگرنه «ساخت بودجه» تا بارگذاری دوبارهٔ صفحه بسته می‌ماند. */
  const { reload: reloadMe } = useBudgetMe();
  const load = useCallback(() => { budgetApi.members().then(setMembers).catch(notify); budgetApi.directory().then(setDir).catch(notify); }, [notify]);
  useEffect(load, [load]);
  const grant = async () => {
    try { await budgetApi.setMember({ user_id: f.user_id, role: f.role, unit_id: f.role === 'unit_owner' ? f.unit_id : null }); notify(null, 'نقش داده شد'); load(); reloadMe(); }
    catch (e) { notify(e); }
  };
  return (
    <Card>
      <SectionTitle icon="users" title="نقش بودجه‌ای" sub="اعطا به کاربر مشخص، نه به نقش — جدول مجوزهای بخش ۹ سند" />
      <div className="grid gap-2 items-end" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}>
        <Field label="کاربر"><Select value={f.user_id} onChange={(e) => setF({ ...f, user_id: e.target.value })}>
          <Opt value="">—</Opt>{dir.users.map((u) => <Opt key={u.id} value={u.id}>{u.full_name}</Opt>)}</Select></Field>
        <Field label="نقش"><Select value={f.role} onChange={(e) => setF({ ...f, role: e.target.value as BudgetRole })}>
          {Object.entries(ROLE_LABEL).map(([k, v]) => <Opt key={k} value={k}>{v}</Opt>)}</Select></Field>
        {f.role === 'unit_owner' && (
          <Field label="واحد (دپارتمان)"><Select value={f.unit_id} onChange={(e) => setF({ ...f, unit_id: e.target.value })}>
            <Opt value="">—</Opt>{dir.departments.map((d) => <Opt key={d.id} value={d.id}>{d.name}</Opt>)}</Select></Field>
        )}
        <Button variant="primary" icon="plus" disabled={!f.user_id || (f.role === 'unit_owner' && !f.unit_id)} onClick={grant}>اعطا</Button>
      </div>
      <div className="mt-3">
        <Table head={['کاربر', 'نقش', 'واحد', 'قابلیت‌ها', '']}>
          {members.map((m) => (
            <tr key={m.user_id}>
              <td>{m.display_name}</td>
              <td><Badge tone="accent">{ROLE_LABEL[m.role]}</Badge></td>
              <td className="text-xs">{dir.departments.find((d) => d.id === m.unit_id)?.name ?? '—'}</td>
              <td className="text-xs text-muted">{m.capabilities.map((c) => CAP_LABEL[c]).join('، ')}</td>
              <td><Button size="sm" variant="ghost" icon="trash" aria-label="لغو نقش" onClick={async () => {
                try { await budgetApi.removeMember(m.user_id); load(); reloadMe(); } catch (e) { notify(e); }
              }} /></td>
            </tr>
          ))}
        </Table>
      </div>
    </Card>
  );
}

function ChartTab() {
  const notify = useToast();
  const { lang } = useI18n();
  const [items, setItems] = useState<ChartNode[]>([]);
  const [f, setF] = useState({ code: '', title: '' });
  const load = useCallback(() => { budgetApi.chart().then(setItems).catch(notify); }, [notify]);
  useEffect(load, [load]);
  return (
    <Card>
      <SectionTitle icon="layers" title="کدینگ اقتصادی" sub="بخش.فصل.گروه.ردیف… — هر سطح دو رقم؛ سطح ۱ و ۲ قفل است" />
      <div className="grid gap-2 items-end grid-cols-[120px_minmax(0,1fr)] sm:grid-cols-[150px_minmax(0,1fr)_auto]">
        <Field label="کد"><Input ltr value={f.code} onChange={(e) => setF({ ...f, code: e.target.value })} placeholder="4.01.03" /></Field>
        <Field label="عنوان"><Input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
        <Button variant="primary" icon="plus" disabled={!f.code || !f.title} onClick={async () => {
          try { await budgetApi.addChart(f); setF({ code: '', title: '' }); load(); notify(null, 'کد اضافه شد'); } catch (e) { notify(e); }
        }}>افزودن</Button>
      </div>
      <ul className="chart-tree mt-3">
        {items.map((c) => (
          <li key={c.id} style={{ paddingInlineStart: (c.level - 1) * 18 }}>
            <span className="num text-xs text-muted">{faNum(c.code, lang)}</span>
            <span className={c.level === 1 ? 'font-bold' : ''}><T>{c.title}</T></span>
            {c.is_locked && <Badge>قفل</Badge>}
            {c.is_sustainable && <Badge tone="success">پایدار</Badge>}
            {!c.is_cash && <Badge tone="warning">غیرنقدی</Badge>}
          </li>
        ))}
      </ul>
    </Card>
  );
}

function ActivitiesTab() {
  const notify = useToast();
  const [items, setItems] = useState<Activity[]>([]);
  const [deps, setDeps] = useState<{ id: string; name: string }[]>([]);
  const [f, setF] = useState({ program: '', title: '', owner_unit_id: '', kpi_name: '' });
  const load = useCallback(() => { budgetApi.activities().then(setItems).catch(notify); budgetApi.directory().then((d) => setDeps(d.departments)).catch(() => {}); }, [notify]);
  useEffect(load, [load]);
  return (
    <Card>
      <SectionTitle icon="target" title="درخت عملکردی" sub="برنامه ← فعالیت؛ هر فعالیت می‌تواند واحد مسئول و شاخص عملکرد داشته باشد" />
      <div className="grid gap-2 items-end" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))' }}>
        <Field label="برنامه"><Input value={f.program} onChange={(e) => setF({ ...f, program: e.target.value })} placeholder="خدمات شهری" /></Field>
        <Field label="فعالیت"><Input value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} placeholder="رفت‌وروب" /></Field>
        <Field label="واحد مسئول"><Select value={f.owner_unit_id} onChange={(e) => setF({ ...f, owner_unit_id: e.target.value })}>
          <Opt value="">—</Opt>{deps.map((d) => <Opt key={d.id} value={d.id}>{d.name}</Opt>)}</Select></Field>
        <Field label="شاخص عملکرد"><Input value={f.kpi_name} onChange={(e) => setF({ ...f, kpi_name: e.target.value })} /></Field>
        <Button variant="primary" icon="plus" disabled={!f.program || !f.title} onClick={async () => {
          try { await budgetApi.addActivity({ ...f, owner_unit_id: f.owner_unit_id || null }); setF({ program: '', title: '', owner_unit_id: '', kpi_name: '' }); load(); }
          catch (e) { notify(e); }
        }}>افزودن</Button>
      </div>
      <div className="mt-3">
        <Table head={['برنامه', 'فعالیت', 'واحد مسئول', 'شاخص']}>
          {items.map((a) => (
            <tr key={a.id}><td>{a.program}</td><td>{a.title}</td><td className="text-xs">{deps.find((d) => d.id === a.owner_unit_id)?.name ?? '—'}</td><td className="text-xs">{a.kpi_name ?? '—'}</td></tr>
          ))}
        </Table>
      </div>
    </Card>
  );
}
