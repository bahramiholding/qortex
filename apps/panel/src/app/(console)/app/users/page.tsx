'use client';
/* کاربران و دسترسی‌ها.

   ══ بند ۱۶٫۲ — چه چیزی اضافه شد ══

   ستون «دپارتمان» و ویرایشش، و تعیین «چه کسی تیکت پاسخ دهد» از همین
   صفحه. تا امروز هر دو جای دیگری بودند: دپارتمان فقط در «دپارتمان و
   دعوت» ساخته می‌شد بدون اینکه بشود عضوی را در آن گذاشت، و نقش پاسخگو
   فقط در `/app/tickets/settings`. مدیر سازمان برای یک کار ساده باید سه
   صفحه را می‌گشت.

   ⚠️ نقش سازمانیِ تیکت (`org_admin`/`staff`/`member`) با نقش کنسول
   (`ROLE_LABEL`) یکی نیست و عمداً جدا مانده: اولی می‌گوید چه کسی تیکت
   سازمان را جواب می‌دهد، دومی می‌گوید در پنل چه می‌بیند. یکی‌کردنشان
   یعنی هر پاسخگوی تیکت، مدیر سازمان هم بشود. */
import { T } from '@/components/ui/T';
import { useCallback, useEffect, useState } from 'react';
import { Avatar, Badge, Button, Card, Empty, Field, Icon, Modal, Note, SectionTitle, Select, Switch, Table } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { OrgSecuritySettings } from '@/components/account/OrgSecuritySettings';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { grantableFor } from '@/lib/rbac';
import { ORG_ROLES, ROLE_LABEL, type Role } from '@/lib/generated/features';
import { toFaDigits } from '@/lib/format';
import { userMgmtApi } from '@/lib/api/endpoints';
import {
  listDepartments, setUserDepartment, teamIsLive, type Department,
} from '@/lib/api/team-service';
import {
  FEATURES, listMembers, myOrganizations, setMemberRole, ticketError,
  type Membership, type OrgRole,
} from '@/lib/api/ticket-service';
import {
  accessReview, confirmAccessReview, privacyError, privacyIsLive,
  type AccessReviewReport,
} from '@/lib/api/privacy-service';

/** نقش سازمانی در ماژول تیکت — «چه کسی پاسخ می‌دهد». */
const TICKET_ROLE_FA: Record<OrgRole, string> = {
  org_admin: 'مدیر سازمان',
  staff: 'پاسخگوی تیکت',
  member: 'عضو عادی',
};

export default function UsersPage() {
  const db = useAppStore((s) => s.db);
  const scope = useLocalScope();   // شناسهٔ محلی، نه شناسهٔ سرور — app-store.ts › useLocalScope
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);
  const isSuperAdmin = useAppStore((s) => s.session?.role) === 'super_admin';
  const sessionOrgId = useAppStore((s) => s.session?.orgId) ?? null;
  const [editing, setEditing] = useState<any>(null);
  const [busy, setBusy] = useState('');

  const grants = db.featureGrants ?? {};

  /* ── دادهٔ زنده: سازمان روی سرور، اعضا و دپارتمان‌ها ──
     شناسهٔ سرور با شناسهٔ محلی یکی نیست (تلهٔ ۲۶)، پس از همان جایی
     خوانده می‌شود که تنظیمات تیکت می‌خواند.

     ⚠️ فقط سازمانی که کاربر در آن **مدیر سازمان** است. اگر به
     `mine[0]` برگردیم، برای مدیر پروژه `listMembers` با ۴۰۳ رد می‌شود
     و در کنسول مرورگر خطا می‌نشیند — صفحه نمی‌شکند ولی سروصدای
     بی‌دلیلی می‌سازد که آزمون `diagnose` هم گیرش انداخت. */
  const [serverOrgId, setServerOrgId] = useState('');
  /* v8.4.2 (ممیزی B02): مدیرِ چند سازمان — پیش‌تر بی‌صدا «اولین» سازمان انتخاب می‌شد و تغییر نقش فقط در سازمان
     اصلی کار می‌کرد. حالا سازمان فعال نمایش داده و قابل انتخاب است و همراه تغییر نقش به سرور فرستاده می‌شود. */
  const [adminOrgs, setAdminOrgs] = useState<{ orgId: string; orgName: string }[]>([]);
  const [orgsLoaded, setOrgsLoaded] = useState(!FEATURES.responders);
  const [members, setMembers] = useState<Membership[]>([]);
  const [depts, setDepts] = useState<Department[]>([]);

  /* v8.3.1 — در حالت واقعی فهرست از عضویت‌های سرور ساخته می‌شود.
     پیش‌تر همیشه از دادهٔ محلی (seed) می‌آمد: مدیر سازمانِ واقعی هیچ عضوی نمی‌دید («عضوی نیست»)
     و سوپرادمین حساب نمونهٔ admin@qortex.ir را می‌دید. */
  const users: any[] = teamIsLive
    ? members.map((m) => ({
      id: m.userId, name: m.fullName, email: m.email, displayId: '—', orgId: m.orgId,
      active: m.userActive && m.status === 'active',   // حساب فعال و عضویتِ معلق‌نشده
      role: (m.userRole ?? (m.orgRole === 'org_admin' ? 'org_admin' : 'viewer')) as Role,
    }))
    : (db.users ?? []).filter((u: any) => u.orgId === scope.orgId);

  useEffect(() => {
    if (!FEATURES.responders) return;
    let alive = true;
    void myOrganizations()
      .then((mine) => {
        if (!alive) return;
        const admins = mine.filter((m) => m.orgRole === 'org_admin');
        setAdminOrgs(admins.map((m) => ({ orgId: m.orgId, orgName: m.orgName || m.orgId })));
        setServerOrgId((admins.find((m) => m.orgId === sessionOrgId) ?? admins[0])?.orgId ?? '');
      })
      .catch(() => undefined)
      .finally(() => { if (alive) setOrgsLoaded(true); });
    return () => { alive = false; };
  }, [sessionOrgId]);

  /* ── بازبینی دوره‌ای دسترسی — SECURITY.md بند ۱.۱۳ ──
     دیدنِ فهرست، بازبینی نیست. ممیز می‌پرسد «آخرین بار کِی این را
     *تأیید* کردید؟» — و تا وقتی جایی برای ثبت آن تأیید نباشد، پاسخ
     همیشه «هیچ‌وقت» است. */
  const [review, setReview] = useState<AccessReviewReport | null>(null);

  const reload = useCallback(() => {
    if (!serverOrgId) return;
    void listMembers(serverOrgId, true).then(setMembers).catch(() => setMembers([]));
    void listDepartments(serverOrgId).then(setDepts).catch(() => setDepts([]));
    if (privacyIsLive) {
      void accessReview(serverOrgId).then(setReview).catch(() => setReview(null));
    }
  }, [serverOrgId]);
  useEffect(() => { reload(); }, [reload]);

  const confirmReview = async () => {
    if (!serverOrgId) return;
    setBusy('access-review');
    try {
      const count = await confirmAccessReview(serverOrgId);
      setReview(await accessReview(serverOrgId));
      toast(`بازبینی ${toFaDigits(count)} دسترسی ثبت شد.`, 'success');
    } catch (e) {
      toast(privacyError(e, 'ثبت بازبینی انجام نشد.'), 'error');
    } finally {
      setBusy('');
    }
  };

  /* عضویتِ سرور برای یک کاربر محلی — با ایمیل جفت می‌شود، چون
     شناسه‌های دو طرف یکی نیستند. */
  const memberOf = (email: string): Membership | undefined =>
    members.find((m) => (m.email ?? '').toLowerCase() === (email ?? '').toLowerCase());

  const live = teamIsLive && !!serverOrgId;

  const toggleGrant = (userId: string, key: string, on: boolean) => {
    commit((d) => {
      const g = { ...(d.featureGrants ?? {}) };
      const cur = new Set(g[userId] ?? []);
      if (on) cur.add(key); else cur.delete(key);
      g[userId] = [...cur];
      d.featureGrants = g;
    });
  };

  const changeDepartment = async (m: Membership, departmentId: string) => {
    setBusy(m.userId);
    try {
      await setUserDepartment(m.userId, m.orgId, departmentId || null);
      reload();
      toast(departmentId
        ? `دپارتمان «${m.fullName}» تغییر کرد.`
        : `«${m.fullName}» از دپارتمان خارج شد.`, 'success');
    } catch (e) {
      toast(ticketError(e, 'تغییر دپارتمان انجام نشد.'), 'error');
    } finally {
      setBusy('');
    }
  };

  const changeTicketRole = async (m: Membership, orgRole: OrgRole) => {
    setBusy(m.userId);
    try {
      await setMemberRole(m.orgId, m.userId, { orgRole });
      reload();
      toast(`«${m.fullName}» حالا ${TICKET_ROLE_FA[orgRole]} است.`, 'success');
    } catch (e) {
      toast(ticketError(e, 'تغییر نقش پاسخگو انجام نشد.'), 'error');
    } finally {
      setBusy('');
    }
  };

  const editingMember = editing ? memberOf(editing.email) : undefined;

  return (
    <div className="grid gap-3">
      <PageHeader icon="users" title="کاربران و دسترسی‌ها" sub={`${toFaDigits(users.length)} عضو در این سازمان`} />
      <Note tone="info">دسترسی روی «کاربر» ثبت می‌شود نه «نقش» — پس می‌توانید سه مدیر پروژه با سه سطح دسترسی متفاوت داشته باشید.</Note>
      {teamIsLive && orgsLoaded && !serverOrgId && (
        <Note tone="warning"><span data-testid="users-no-org">
          {isSuperAdmin
            ? <T>این صفحه اعضای سازمانی را نشان می‌دهد که شما مدیرش هستید. همهٔ کاربران سامانه در «کاربران پلتفرم» دیده می‌شوند.</T>
            : <T>هنوز سازمانی که شما مدیرش باشید برای حساب‌تان ثبت نشده است؛ پس عضوی برای نمایش نیست.</T>}
        </span></Note>
      )}
      {teamIsLive && serverOrgId && adminOrgs.length > 0 && (
        <div className="glass-sm p-2 flex items-end gap-2 flex-wrap" data-testid="users-active-org">
          {adminOrgs.length > 1 ? (
            <Field label="سازمانِ در حال مدیریت">
              <Select value={serverOrgId} data-testid="users-org-select"
                onChange={(e) => { setEditing(null); setMembers([]); setServerOrgId(e.target.value); }}>
                {adminOrgs.map((o) => <option key={o.orgId} value={o.orgId}>{o.orgName}</option>)}
              </Select>
            </Field>
          ) : (
            <span className="text-xs text-muted"><T>سازمان فعال</T>: <b>{adminOrgs[0].orgName}</b></span>
          )}
        </div>
      )}
      {/* v8.3.10: ۲FA اجباری مدیران و هوش مصنوعی بیرونی — فقط سازمانی که کاربر مدیرش است */}
      {teamIsLive && serverOrgId && <OrgSecuritySettings orgId={serverOrgId} />}

      {/* بنر بازبینی دسترسی — فقط وقتی سرور واقعاً چیزی برای گفتن دارد */}
      {review && (
        <Note tone={review.dueMembers ? 'warning' : 'success'}>
          <div className="flex items-center gap-2 flex-wrap">
            <div className="flex-1 min-w-0">
              <b>
                {review.dueMembers
                  ? <T>بازبینی دسترسی‌ها سررسید شده است</T>
                  : <T>دسترسی‌ها بازبینی شده‌اند</T>}
              </b>
              <div className="text-sm mt-1">
                {review.dueMembers
                  ? <>
                      <span className="num">{toFaDigits(review.dueMembers)}</span>{' '}
                      <T>عضو از</T>{' '}
                      <span className="num">{toFaDigits(review.totalMembers)}</span>{' '}
                      <T>عضو بیش از</T>{' '}
                      <span className="num">{toFaDigits(review.intervalDays)}</span>{' '}
                      <T>روز است بازبینی نشده‌اند. فهرست را ببینید و اگر درست است تأیید کنید.</T>
                    </>
                  : <T>همهٔ عضویت‌ها در بازهٔ مجاز بازبینی شده‌اند.</T>}
              </div>
            </div>
            <Button size="sm" variant={review.dueMembers ? 'primary' : 'soft'} icon="check"
              disabled={busy === 'access-review'} onClick={() => void confirmReview()}>
              <T>تأیید بازبینی</T>
            </Button>
          </div>
        </Note>
      )}

      <Card>
        <Table wide nowrapHead
          head={['کاربر', 'شناسه', 'نقش', 'دپارتمان', 'پاسخگوی تیکت', 'وضعیت', 'آخرین بازبینی', 'دسترسی‌های اعطایی', '']}
          empty={<Empty title="عضوی نیست" />}>
          {users.map((u: any) => {
            const m = memberOf(u.email);
            return (
              <tr key={u.id}>
                <td>
                  <div className="flex items-center gap-2">
                    <Avatar name={u.name} id={u.id} size={30} />
                    <div className="min-w-0">
                      <div className="font-semibold truncate">{u.name}</div>
                      <div className="text-xs text-muted en truncate">{u.email}</div>
                    </div>
                  </div>
                </td>
                <td className="num text-muted">{u.displayId}</td>
                <td><Badge tone="accent">{ROLE_LABEL[u.role as Role]}</Badge></td>
                <td>
                  {m?.departmentName
                    ? <Badge>{m.departmentName}</Badge>
                    : <span className="text-xs text-muted">{live ? '—' : 'فقط مدیر سازمان'}</span>}
                </td>
                <td>
                  {m
                    ? <Badge tone={m.orgRole === 'member' ? 'default' : 'success'} dot={m.orgRole !== 'member'}>
                        {TICKET_ROLE_FA[m.orgRole]}
                      </Badge>
                    : <span className="text-xs text-muted">—</span>}
                </td>
                <td><Badge tone={u.active === false ? 'danger' : 'success'} dot>{u.active === false ? 'غیرفعال' : 'فعال'}</Badge></td>
                <td>
                  {(() => {
                    const r = review?.members.find(
                      (x) => x.email.toLowerCase() === (u.email ?? '').toLowerCase());
                    if (!r) return <span className="text-xs text-muted">—</span>;
                    if (!r.lastReviewedAtISO) return <Badge tone="warning" dot><T>هرگز</T></Badge>;
                    return (
                      <Badge tone={r.reviewDue ? 'warning' : 'success'} dot>
                        <span className="num">
                          {toFaDigits(new Date(r.lastReviewedAtISO).toLocaleDateString('fa-IR'))}
                        </span>
                      </Badge>
                    );
                  })()}
                </td>
                <td>
                  <div className="flex gap-1 flex-wrap">
                    {(grants[u.id] ?? []).length
                      ? (grants[u.id] ?? []).map((k: string) => <span key={k} className="badge">{k}</span>)
                      : <span className="text-xs text-muted">—</span>}
                  </div>
                </td>
                <td><Button size="sm" variant="soft" icon="lock" onClick={() => setEditing(u)}><T>مدیریت</T></Button></td>
              </tr>
            );
          })}
        </Table>
      </Card>

      <Modal open={!!editing} onClose={() => setEditing(null)} title={editing ? `دسترسی‌های ${editing.name}` : ''} wide>
        {editing && (
          <div className="grid gap-3">
            <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
              <Field label="نقش در سازمان">
                <Select value={editing.role} disabled={busy === editing.id} onChange={(e) => {
                  const role = e.target.value as Role;
                  if (teamIsLive) {   // نقش حساب روی سرور (users.py › change_user_role)
                    setBusy(editing.id);
                    void userMgmtApi.changeRole(editing.id, role, serverOrgId || undefined)
                      .then(() => { setEditing({ ...editing, role }); reload(); toast('نقش بروزرسانی شد.', 'success'); })
                      .catch((err) => toast(ticketError(err, 'تغییر نقش انجام نشد.'), 'error'))
                      .finally(() => setBusy(''));
                    return;
                  }
                  commit((d) => {
                    d.users = (d.users ?? []).map((x: any) => (x.id === editing.id ? { ...x, role } : x));
                    d.memberships = (d.memberships ?? []).map((m: any) => (m.userId === editing.id && m.orgId === scope.orgId ? { ...m, orgRole: role } : m));
                  });
                  setEditing({ ...editing, role });
                  toast('نقش بروزرسانی شد.', 'success');
                }}>
                  {ORG_ROLES.map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
                </Select>
              </Field>
              <Field label="وضعیت حساب">
                <div className="glass-sm p-2">
                  <Switch checked={editing.active !== false} label={editing.active !== false ? 'فعال' : 'غیرفعال'}
                    onChange={(v) => {
                      if (teamIsLive) {   // وضعیت حساب روی سرور
                        setBusy(editing.id);
                        // مدیر سازمان فقط عضویتِ همین سازمان را معلق/فعال می‌کند (سرور بی org_id رد می‌کند)
                        void (v ? userMgmtApi.activate(editing.id, serverOrgId) : userMgmtApi.deactivate(editing.id, serverOrgId))
                          .then(() => { setEditing({ ...editing, active: v }); reload(); })
                          .catch((err) => toast(ticketError(err, 'تغییر وضعیت انجام نشد.'), 'error'))
                          .finally(() => setBusy(''));
                        return;
                      }
                      commit((d) => { d.users = (d.users ?? []).map((x: any) => (x.id === editing.id ? { ...x, active: v } : x)); });
                      setEditing({ ...editing, active: v });
                    }} />
                </div>
              </Field>
            </div>

            {/* ── دپارتمان و پاسخگویی تیکت (بند ۱۶٫۲) ── */}
            <SectionTitle icon="building" title="دپارتمان و پاسخگویی تیکت"
              sub="هر دو روی عضویت سازمانیِ سرور می‌نشینند، نه روی حساب کاربری" />
            {editingMember ? (
              <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
                <Field label="دپارتمان"
                  hint={depts.length ? undefined : 'هنوز دپارتمانی نساخته‌اید — از «دپارتمان، دعوت و API»'}>
                  <Select value={editingMember.departmentId ?? ''}
                    disabled={busy === editingMember.userId || !depts.length}
                    onChange={(e) => void changeDepartment(editingMember, e.target.value)}>
                    <option value=""><T>بدون دپارتمان</T></option>
                    {depts.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                  </Select>
                </Field>
                <Field label="نقش پاسخگوی تیکت"
                  hint="«پاسخگو» تیکت‌های ارجاع‌شده به سازمان را می‌بیند و جواب می‌دهد.">
                  <Select value={editingMember.orgRole} disabled={busy === editingMember.userId}
                    onChange={(e) => void changeTicketRole(editingMember, e.target.value as OrgRole)}>
                    {(Object.keys(TICKET_ROLE_FA) as OrgRole[]).map((r) => (
                      <option key={r} value={r}>{TICKET_ROLE_FA[r]}</option>
                    ))}
                  </Select>
                </Field>
              </div>
            ) : (
              <Note tone="warning">
                {!teamIsLive
                  ? 'دپارتمان و نقش پاسخگو روی عضویت سازمانیِ سرور تعریف می‌شوند و در حالت دادهٔ محلی در دسترس نیستند.'
                  : !orgsLoaded
                    ? 'در حال خواندن عضویت‌های سازمانی…'
                    : !serverOrgId
                      ? 'تغییر دپارتمان و نقش پاسخگو فقط از عهدهٔ مدیر همان سازمان برمی‌آید.'
                      : 'برای این کاربر عضویت سازمانی روی سرور پیدا نشد؛ دپارتمان و نقش پاسخگو فقط روی عضویت واقعی معنا دارند.'}
              </Note>
            )}

            <SectionTitle icon="lock" title="قابلیت‌های قابل اعطا" sub={`بر اساس نقش ${ROLE_LABEL[editing.role as Role]}`} />
            <div className="grid gap-1">
              {grantableFor(editing.role).length ? grantableFor(editing.role).map((f) => {
                const on = (grants[editing.id] ?? []).includes(f.key);
                return (
                  <div key={f.key} className="glass-sm p-2 flex items-center gap-2">
                    <Icon name={f.icon} size={16} className="text-accent" />
                    <div className="flex-1 min-w-0">
                      <div className="font-semibold text-sm">{f.label}</div>
                      {f.note && <div className="text-xs text-muted">{f.note}</div>}
                    </div>
                    <Switch checked={on} onChange={(v) => { toggleGrant(editing.id, f.key, v); }} />
                  </div>
                );
              }) : <Note tone="info"><T>برای این نقش قابلیتِ قابل‌اعطایی تعریف نشده است.</T></Note>}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
