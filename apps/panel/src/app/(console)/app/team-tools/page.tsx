'use client';
/* دپارتمان، لینک دعوت و کلید API.

   ══ بند ۱۶٫۲ — چه چیزی عوض شد ══

   لینک دعوت و دپارتمان تا امروز دو کار جدا بودند: مدیر اول لینک
   می‌ساخت، بعد دستی دپارتمان عضو تازه را ست می‌کرد. حالا دپارتمان
   *مقصد* و نقشِ اعطایی هنگام ساخت لینک انتخاب می‌شوند و سرور همان‌ها
   را روی عضویتِ تازه می‌نشاند (`redeem_referral_link`).

   دپارتمان و لینک در حالت `api` از سرور می‌آیند و در `mock` روی دادهٔ
   محلی می‌مانند — همان الگوی `ticket-service`. کلیدهای API در
   components/team/OrgApiKeysCard (v1.5: به سرور و حق اتصال وصل). */
import { inviteBlock, useEntitlement } from '@/lib/api/use-entitlement';
import { T } from '@/components/ui/T';
import { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Card, Empty, Field, Icon, Input, Modal, Note, SectionTitle, Select, Table } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { toFaDigits, toJalali } from '@/lib/format';
import type { OrgRole } from '@/lib/api/ticket-service';
import {
  createDepartment, createReferralLink, deleteDepartment, deleteReferralLink,
  inviteUrl, listDepartments, listReferralLinks, setReferralLinkActive, teamIsLive,
  type Department, type ReferralLink,
} from '@/lib/api/team-service';
import { myOrganizations } from '@/lib/api/ticket-service';
import { OrgApiKeysCard } from '@/components/team/OrgApiKeysCard';

/** نقشی که لینک دعوت اعطا می‌کند، نقشِ *عضویت سازمانی* است
    (`apps/api/app/models/ticket.py › ORG_ROLES`) نه نقش کنسول.

    ⚠️ این دو واژگان جدا هستند و اشتباه‌گرفتنشان ۴۲۲ می‌دهد: سرور فقط
    `org_admin` / `staff` / `member` را می‌پذیرد و «analyst» را رد
    می‌کند. نقش کنسولِ کاربر تازه با لینک تعیین نمی‌شود؛ مدیر سازمان
    بعداً از «کاربران و دسترسی‌ها» تعیینش می‌کند.

    «مدیر سازمان» عمداً در فهرست نیست: با یک لینک عمومی، مدیر سازمان
    ساخته نمی‌شود. */
const INVITE_ROLE_LABEL: Record<string, string> = {
  staff: 'پاسخگوی تیکت',
  member: 'عضو عادی',
};
const INVITE_ROLES: OrgRole[] = ['member', 'staff'];

export default function TeamToolsPage() {
  const db = useAppStore((s) => s.db);
  const scope = useLocalScope();   // شناسهٔ محلی، نه شناسهٔ سرور — app-store.ts › useLocalScope
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);
  const [dept, setDept] = useState('');
  const [error, setError] = useState('');

  /* شناسهٔ سازمان *روی سرور* — برای فراخوانی‌های زنده لازم است و با
     شناسهٔ محلیِ `useLocalScope` یکی نیست (تلهٔ ۲۶). از همان جایی
     خوانده می‌شود که صفحهٔ تنظیمات تیکت می‌خواند تا دو مسیرِ متفاوت
     برای «سازمان من» نداشته باشیم. */
  const [serverOrgId, setServerOrgId] = useState('');
  useEffect(() => {
    if (!teamIsLive) return;
    let alive = true;
    void myOrganizations()
      .then((mine) => {
        if (!alive) return;
        /* فقط سازمانی که کاربر در آن مدیر سازمان است — وگرنه
           `listReferralLinks` با ۴۰۳ رد می‌شود و فقط کنسول مرورگر را
           شلوغ می‌کند. */
        setServerOrgId(mine.find((m) => m.orgRole === 'org_admin')?.orgId ?? '');
      })
      .catch(() => undefined);
    return () => { alive = false; };
  }, []);

  const [srvDepts, setSrvDepts] = useState<Department[]>([]);
  const [srvLinks, setSrvLinks] = useState<ReferralLink[]>([]);

  /* فرم لینک دعوت — نقش، دپارتمان مقصد و سقف استفاده */
  const [inviteOpen, setInviteOpen] = useState(false);
  /* دعوت فقط با لایسنس فعال و ظرفیت کاربرِ باقی‌مانده (سرور هم همین را می‌سنجد) */
  const { ent } = useEntitlement();
  const inviteBlocked = inviteBlock(ent);
  const [inviteRole, setInviteRole] = useState<string>('member');
  const [inviteDept, setInviteDept] = useState('');
  const [inviteLabel, setInviteLabel] = useState('');
  const [inviteMax, setInviteMax] = useState('10');

  const localDepts = (db.orgDepartments ?? []).filter((d: any) => !d.orgId || d.orgId === scope.orgId);
  const localLinks = db.referralLinks ?? [];

  /* یک شکل برای هر دو حالت، تا جدول دو نسخه نشود. */
  const depts: { id: string; name: string }[] = teamIsLive
    ? srvDepts.map((d) => ({ id: d.id, name: d.name }))
    : localDepts.map((d: any) => ({ id: d.id, name: d.name }));

  const reload = useCallback(() => {
    if (!teamIsLive || !serverOrgId) return;
    void listDepartments(serverOrgId).then(setSrvDepts).catch(() => setSrvDepts([]));
    void listReferralLinks(serverOrgId).then(setSrvLinks).catch(() => setSrvLinks([]));
  }, [serverOrgId]);
  useEffect(() => { reload(); }, [reload]);

  const deptName = (id: string | null) => depts.find((d) => d.id === id)?.name ?? null;

  const addDept = async () => {
    const name = dept.trim();
    if (!name) return;
    setError('');
    if (teamIsLive && serverOrgId) {
      try { await createDepartment(serverOrgId, name); reload(); }
      catch (e) { return setError(e instanceof Error ? e.message : 'ساخت دپارتمان انجام نشد.'); }
    } else {
      commit((d) => { d.orgDepartments = [...(d.orgDepartments ?? []), { id: `d${Date.now()}`, name, orgId: scope.orgId }]; });
    }
    setDept('');
    toast('دپارتمان ساخته شد.', 'success');
  };

  const removeDept = async (id: string) => {
    setError('');
    if (teamIsLive && serverOrgId) {
      try { await deleteDepartment(serverOrgId, id); reload(); }
      catch (e) { return setError(e instanceof Error ? e.message : 'حذف دپارتمان انجام نشد.'); }
    } else {
      commit((s) => { s.orgDepartments = (s.orgDepartments ?? []).filter((x: any) => x.id !== id); });
    }
  };

  const makeLink = async () => {
    setError('');
    const max = Number(inviteMax) > 0 ? Number(inviteMax) : null;
    if (teamIsLive && serverOrgId) {
      try {
        await createReferralLink({
          orgId: serverOrgId, label: inviteLabel, defaultOrgRole: inviteRole,
          defaultDepartmentId: inviteDept || null, maxUses: max,
        });
        reload();
      } catch (e) {
        return setError(e instanceof Error ? e.message : 'ساخت لینک دعوت انجام نشد.');
      }
    } else {
      const token = Math.random().toString(36).slice(2, 10);
      commit((d) => {
        d.referralLinks = [...(d.referralLinks ?? []), {
          id: `rl${Date.now()}`, token, code: token, orgId: scope.orgId, uses: 0,
          defaultOrgRole: inviteRole, defaultDepartmentId: inviteDept || null,
          label: inviteLabel.trim() || null, maxUses: max,
          createdAtISO: new Date().toISOString(),
        }];
      });
    }
    setInviteOpen(false);
    setInviteLabel('');
    toast('لینک دعوت ساخته شد.', 'success');
  };

  const copy = (code: string) => {
    navigator.clipboard?.writeText(inviteUrl(code));
    toast('لینک کپی شد.', 'success');
  };

  return (
    <div className="grid gap-3">
      <PageHeader icon="cpu" title="دپارتمان، دعوت و API" />
      {error && <Note tone="danger">{error}</Note>}

      <Card>
        <SectionTitle icon="building" title="دپارتمان‌ها"
          sub="عضو تازه‌ای که با لینک دعوت می‌آید، مستقیم در همین دپارتمان می‌نشیند" />
        <div className="flex gap-2 items-end flex-wrap mb-2">
          <Field label="نام دپارتمان جدید">
            <Input value={dept} onChange={(e) => setDept(e.target.value)} placeholder="مثلاً واحد مالی" />
          </Field>
          <Button variant="soft" icon="plus" disabled={!dept.trim()} onClick={() => void addDept()}>
            <T>افزودن</T>
          </Button>
        </div>
        <div className="flex gap-1 flex-wrap">
          {depts.length ? depts.map((d) => (
            <span key={d.id} className="badge badge-accent">
              {d.name}
              <button onClick={() => void removeDept(d.id)} aria-label="حذف"><Icon name="x" size={11} /></button>
            </span>
          )) : <span className="text-sm text-muted"><T>دپارتمانی تعریف نشده</T></span>}
        </div>
      </Card>

      <Card>
        <SectionTitle icon="link" title="لینک دعوت"
          sub="عضو جدید با این لینک مستقیم به سازمان، نقش و دپارتمانِ انتخاب‌شده اضافه می‌شود"
          action={<Button size="sm" variant="soft" icon="plus" disabled={!!inviteBlocked}
            title={inviteBlocked ?? undefined} onClick={() => setInviteOpen(true)}>
            <T>لینک جدید</T>
          </Button>} />
        {inviteBlocked && <Note tone="warning"><T>{inviteBlocked}</T></Note>}

        {teamIsLive ? (
          <Table nowrapHead head={['لینک', 'نقش', 'دپارتمان مقصد', 'استفاده', 'وضعیت', 'ساخته‌شده', '']}
            empty={<Empty icon="link" title="لینکی نساخته‌اید"
              hint="با «لینک جدید» یک لینک بسازید و نقش و دپارتمان مقصدش را انتخاب کنید." />}>
            {srvLinks.map((l) => (
              <tr key={l.id}>
                <td className="en text-xs">{l.label ? `${l.label} · ` : ''}{l.code}</td>
                <td><Badge tone="accent">{INVITE_ROLE_LABEL[l.defaultOrgRole] ?? l.defaultOrgRole}</Badge></td>
                <td>{deptName(l.defaultDepartmentId)
                  ? <Badge>{deptName(l.defaultDepartmentId)}</Badge>
                  : <span className="text-xs text-muted">—</span>}</td>
                <td className="num">{toFaDigits(l.usedCount)}{l.maxUses ? ` / ${toFaDigits(l.maxUses)}` : ''}</td>
                <td><Badge tone={l.isActive ? 'success' : 'default'} dot>{l.isActive ? 'فعال' : 'غیرفعال'}</Badge></td>
                <td className="num text-muted">{l.createdAtISO ? toJalali(l.createdAtISO) : '—'}</td>
                <td>
                  <div className="flex gap-1">
                    <Button size="sm" variant="ghost" icon="copy" onClick={() => copy(l.code)}><T>کپی</T></Button>
                    <Button size="sm" variant="ghost" icon={l.isActive ? 'x' : 'check'}
                      onClick={() => void setReferralLinkActive(l.id, !l.isActive).then(reload).catch((e) => toast(e instanceof Error ? e.message : 'انجام نشد.', 'error'))}>
                      {l.isActive ? 'غیرفعال' : 'فعال'}
                    </Button>
                    <Button size="sm" variant="ghost" icon="trash" aria-label="حذف"
                      onClick={() => void deleteReferralLink(l.id).then(reload).catch((e) => toast(e instanceof Error ? e.message : 'حذف انجام نشد.', 'error'))} />
                  </div>
                </td>
              </tr>
            ))}
          </Table>
        ) : (
          <Table nowrapHead head={['لینک', 'نقش', 'دپارتمان مقصد', 'استفاده', 'ساخته‌شده', '']}
            empty={<Empty icon="link" title="لینکی نساخته‌اید" />}>
            {localLinks.map((l: any) => (
              <tr key={l.id}>
                <td className="en text-xs">/register?ref={l.code ?? l.token}</td>
                <td><Badge tone="accent">{INVITE_ROLE_LABEL[l.defaultOrgRole] ?? '—'}</Badge></td>
                <td>{deptName(l.defaultDepartmentId ?? null)
                  ? <Badge>{deptName(l.defaultDepartmentId)}</Badge>
                  : <span className="text-xs text-muted">—</span>}</td>
                <td className="num">{toFaDigits(l.uses ?? 0)}</td>
                <td className="num text-muted">{l.createdAtISO ? toJalali(l.createdAtISO) : '—'}</td>
                <td>
                  <Button size="sm" variant="ghost" icon="copy" onClick={() => copy(l.code ?? l.token)}>
                    <T>کپی</T>
                  </Button>
                </td>
              </tr>
            ))}
          </Table>
        )}
      </Card>

      <OrgApiKeysCard orgId={teamIsLive ? (serverOrgId || null) : (scope.orgId ?? null)} />

      {/* ── فرم لینک دعوت ── */}
      <Modal open={inviteOpen} onClose={() => setInviteOpen(false)} title="لینک دعوت جدید"
        footer={<>
          <Button variant="ghost" onClick={() => setInviteOpen(false)}><T>انصراف</T></Button>
          <Button variant="primary" icon="link" onClick={() => void makeLink()}><T>ساخت لینک</T></Button>
        </>}>
        <div className="grid gap-2">
          <Field label="برچسب (اختیاری)" hint="برای اینکه بعداً بدانید این لینک برای چه کسی بوده">
            <Input value={inviteLabel} onChange={(e) => setInviteLabel(e.target.value)} placeholder="مثلاً کارشناسان تیم مالی" />
          </Field>
          <Field label="نقش سازمانی عضو جدید"
            hint="«پاسخگوی تیکت» تیکت‌های ارجاع‌شده به سازمان را می‌بیند. نقش کنسول جداست و از «کاربران و دسترسی‌ها» تعیین می‌شود.">
            <Select value={inviteRole} onChange={(e) => setInviteRole(e.target.value)}>
              {INVITE_ROLES.map((r) => <option key={r} value={r}>{INVITE_ROLE_LABEL[r]}</option>)}
            </Select>
          </Field>
          <Field label="دپارتمان مقصد"
            hint={depts.length ? 'عضو تازه مستقیم در همین دپارتمان می‌نشیند' : 'اول یک دپارتمان بسازید'}>
            <Select value={inviteDept} onChange={(e) => setInviteDept(e.target.value)}>
              <option value=""><T>بدون دپارتمان</T></option>
              {depts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </Select>
          </Field>
          <Field label="حداکثر تعداد استفاده" hint="خالی یا صفر یعنی بی‌نهایت">
            <Input value={inviteMax} onChange={(e) => setInviteMax(e.target.value)} inputMode="numeric" ltr />
          </Field>
        </div>
      </Modal>

    </div>
  );
}
