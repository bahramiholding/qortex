'use client';
/* تنظیمات تیکت — اینجا «نقش پاسخگوی تیکت» تعریف می‌شود.

   سه لایه، دقیقاً همان ترتیبی که در CLAUDE.md آمده:
     پلتفرم → سوپرادمین تعیین می‌کند چه کسانی «پشتیبانی فنی سامانه»اند
     نقش    → مدیر سازمان به هر عضو یکی از سه نقش سازمانی را می‌دهد
     اعطا   → همان مدیر، دسترسی تیکت‌زنیِ هر عضو را جدا روشن/خاموش می‌کند

   نکتهٔ امنیتی: پنهان‌کردن این صفحه از منو امنیت نیست — مسیر قابل تایپ
   است. هر عملیات روی سرور هم دوباره بررسی می‌شود؛ اینجا فقط کاربر را
   جلوی کاری که قطعاً رد می‌شود نمی‌گذاریم. برای همین اگر کاربر مدیر
   هیچ سازمانی نباشد، به‌جای فرمِ بی‌اثر، پیام صریح می‌بیند. */
import { useCallback, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { T } from '@/components/ui/T';
import {
  Badge, Button, Card, Empty, Field, Note, SectionTitle, Select, Skeleton, Switch, Table,
} from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { LocalTicketSettings } from '@/components/tickets/LocalTicketSettings';
import { AbuseReportsCard } from '@/components/tickets/AbuseReportsCard';
import { useAppStore } from '@/lib/store/app-store';
import { useT } from '@/lib/i18n';
import {
  FEATURES, ticketMode, getOrgSettings, listMembers, listSupportAgents, myOrganizations,
  removeSupportAgent, saveOrgSettings, setMemberRole, ticketError,
  type Membership, type OrgRole, type OrgTicketSettings, type SupportAgent,
} from '@/lib/api/ticket-service';

const ORG_ROLE_FA: Record<OrgRole, string> = {
  org_admin: 'مدیر سازمان',
  staff: 'پاسخگوی تیکت',
  member: 'عضو عادی',
};
const ORG_ROLE_HINT: Record<OrgRole, string> = {
  org_admin: 'همهٔ تیکت‌های سازمان را می‌بیند و تنظیمات را عوض می‌کند.',
  staff: 'تیکت‌های ارجاع‌شده به سازمان را می‌بیند و پاسخ می‌دهد.',
  member: 'فقط تیکت‌های خودش را می‌بیند.',
};

export default function TicketSettingsPage() {
  const t = useT();
  const session = useAppStore((s) => s.session)!;
  const toast = useAppStore((s) => s.toast);

  const [orgs, setOrgs] = useState<Membership[]>([]);
  const [orgId, setOrgId] = useState('');
  const [members, setMembers] = useState<Membership[]>([]);
  const [settings, setSettings] = useState<OrgTicketSettings | null>(null);
  const [agents, setAgents] = useState<SupportAgent[]>([]);
  const [loading, setLoading] = useState(FEATURES.responders);
  const [error, setError] = useState('');
  const [busyUser, setBusyUser] = useState('');

  const isSuper = session.role === 'super_admin';

  /* ── سازمان‌های تحت مدیریت ───────────────────────── */
  useEffect(() => {
    if (!FEATURES.responders) { setLoading(false); return; }
    let alive = true;
    void (async () => {
      try {
        const mine = await myOrganizations();
        if (!alive) return;
        const managed = mine.filter((m) => m.orgRole === 'org_admin');
        setOrgs(managed);
        setOrgId((prev) => prev || managed[0]?.orgId || '');
      } catch (e) {
        if (alive) setError(ticketError(e, 'سازمان‌های شما خوانده نشد.'));
      } finally {
        if (alive) setLoading(false);
      }
    })();
    return () => { alive = false; };
  }, []);

  /* ── اعضا و تنظیمات سازمان انتخاب‌شده ────────────── */
  const loadOrg = useCallback(async (target: string) => {
    if (!target) { setMembers([]); setSettings(null); return; }
    setError('');
    try {
      const [ms, st] = await Promise.all([listMembers(target), getOrgSettings(target)]);
      setMembers(ms);
      setSettings(st);
    } catch (e) {
      setError(ticketError(e, 'اطلاعات سازمان خوانده نشد.'));
    }
  }, []);

  useEffect(() => { void loadOrg(orgId); }, [orgId, loadOrg]);

  /* ── پشتیبانی فنی سامانه — فقط سوپرادمین ─────────── */
  useEffect(() => {
    if (!FEATURES.responders || !isSuper) return;
    void listSupportAgents().then(setAgents).catch(() => setAgents([]));
  }, [isSuper]);

  const responderCount = useMemo(
    () => members.filter((m) => m.orgRole === 'org_admin' || m.orgRole === 'staff').length,
    [members],
  );

  /* ── کنش‌ها ──────────────────────────────────────── */
  const changeRole = async (m: Membership, orgRole: OrgRole) => {
    setBusyUser(m.userId);
    try {
      await setMemberRole(m.orgId, m.userId, { orgRole });
      await loadOrg(m.orgId);
      toast(`نقش «${m.fullName}» به «${ORG_ROLE_FA[orgRole]}» تغییر کرد.`, 'success');
    } catch (e) {
      toast(ticketError(e, 'تغییر نقش انجام نشد.'), 'error');
    } finally {
      setBusyUser('');
    }
  };

  const toggleGrant = async (
    m: Membership, patch: { canTicketOrg?: boolean; canTicketPeers?: boolean },
  ) => {
    setBusyUser(m.userId);
    try {
      await setMemberRole(m.orgId, m.userId, patch);
      await loadOrg(m.orgId);
    } catch (e) {
      toast(ticketError(e, 'تغییر دسترسی انجام نشد.'), 'error');
    } finally {
      setBusyUser('');
    }
  };

  const saveSetting = async (patch: Partial<Omit<OrgTicketSettings, 'orgId'>>) => {
    if (!orgId) return;
    try {
      setSettings(await saveOrgSettings(orgId, patch));
      toast('تنظیمات ذخیره شد.', 'success');
    } catch (e) {
      toast(ticketError(e, 'ذخیرهٔ تنظیمات انجام نشد.'), 'error');
    }
  };

  const untagAgent = async (userId: string) => {
    setBusyUser(userId);
    try {
      await removeSupportAgent(userId);
      setAgents(await listSupportAgents());
      toast('از فهرست پشتیبانی فنی حذف شد.', 'success');
    } catch (e) {
      toast(ticketError(e, 'حذف انجام نشد.'), 'error');
    } finally {
      setBusyUser('');
    }
  };

  /* ── رندر ────────────────────────────────────────── */
  const header = (
    <PageHeader icon="settings" title="تنظیمات تیکت"
      sub="نقش پاسخگو، دسترسی تیکت‌زنی اعضا، و قواعد سازمان"
      action={<Link href="/app/tickets">
        <Button variant="ghost" icon="chevronRight"><T>بازگشت به تیکت‌ها</T></Button>
      </Link>} />
  );

  if (!FEATURES.responders) {
    return (
      <div className="grid gap-3">
        {header}
        <LocalTicketSettings />
      </div>
    );
  }

  if (loading) {
    return (
      <div className="grid gap-3">
        {header}
        <Card><div className="grid gap-2">{[0, 1, 2].map((i) => <Skeleton key={i} h={40} />)}</div></Card>
      </div>
    );
  }

  return (
    <div className="grid gap-3">
      {header}
      {error && <Note tone="danger">{error}</Note>}

      {orgs.length === 0 ? (
        <Card>
          <Empty icon="alert" title="سازمانی برای مدیریت ندارید"
            hint="تعریف نقش پاسخگو فقط از عهدهٔ مدیر همان سازمان برمی‌آید." />
        </Card>
      ) : (
        <>
          {orgs.length > 1 && (
            <Card>
              <Field label="سازمان">
                <Select value={orgId} onChange={(e) => setOrgId(e.target.value)}>
                  {orgs.map((o) => <option key={o.orgId} value={o.orgId}>{o.orgName}</option>)}
                </Select>
              </Field>
            </Card>
          )}

          {/* ── نقش پاسخگو ── */}
          <Card>
            <SectionTitle icon="users" title="نقش پاسخگوی تیکت"
              sub={`${responderCount ? '' : t('هیچ پاسخگویی تعریف نشده — ')}${t('پاسخگو کسی است که تیکت‌های ارجاع‌شده به سازمان را می‌بیند و جواب می‌دهد.')}`} />

            {responderCount === 0 && (
              <Note tone="warning">
                <T>تا وقتی کسی «پاسخگوی تیکت» یا «مدیر سازمان» نباشد، تیکت‌های سازمان بی‌جواب می‌مانند.</T>
              </Note>
            )}

            <Table nowrapHead head={['کاربر', 'ایمیل', 'نقش سازمانی', 'تیکت به سازمان', 'تیکت به همکار']}
              empty={<Empty icon="users" title="عضوی ثبت نشده است" />}>
              {members.map((m) => (
                <tr key={m.userId}>
                  <td className="font-semibold">
                    {m.fullName}
                    {m.userId === session.userId && (
                      <span style={{ marginInlineStart: 6 }}><Badge><T>شما</T></Badge></span>
                    )}
                  </td>
                  <td className="text-muted en text-sm">{m.email}</td>
                  <td>
                    <Select value={m.orgRole} disabled={busyUser === m.userId}
                      onChange={(e) => void changeRole(m, e.target.value as OrgRole)}
                      title={t(ORG_ROLE_HINT[m.orgRole])}>
                      {(Object.keys(ORG_ROLE_FA) as OrgRole[]).map((r) => (
                        <option key={r} value={r}>{t(ORG_ROLE_FA[r])}</option>
                      ))}
                    </Select>
                  </td>
                  <td>
                    <Switch checked={m.canTicketOrg} id={`org-${m.userId}`}
                      onChange={(v) => void toggleGrant(m, { canTicketOrg: v })} />
                  </td>
                  <td>
                    <Switch checked={m.canTicketPeers} id={`peer-${m.userId}`}
                      onChange={(v) => void toggleGrant(m, { canTicketPeers: v })} />
                  </td>
                </tr>
              ))}
            </Table>
          </Card>

          {/* ── قواعد سازمان ── */}
          {settings && (
            <Card>
              <SectionTitle icon="shield" title="قواعد تیکت این سازمان" />
              <div className="grid gap-2">
                <Switch checked={settings.requireCategory} id="require-category"
                  label={t('انتخاب موضوع هنگام ثبت تیکت الزامی باشد')}
                  onChange={(v) => void saveSetting({ requireCategory: v })} />
                <Switch checked={settings.allowMemberToMember} id="member-to-member"
                  label={t('اعضا بتوانند مستقیم به یکدیگر تیکت بزنند')}
                  onChange={(v) => void saveSetting({ allowMemberToMember: v })} />
                <Switch checked={settings.autoAssignToOrgAdmin} id="auto-assign"
                  label={t('تیکت تازه خودکار به مدیر سازمان سپرده شود')}
                  onChange={(v) => void saveSetting({ autoAssignToOrgAdmin: v })} />
              </div>
            </Card>
          )}
        </>
      )}

      {/* ── پشتیبانی فنی سامانه — سراسری ── */}
      {isSuper && (
        <Card>
          <SectionTitle icon="shield" title="پشتیبانی فنی سامانه"
            sub="این افراد صف تیکت‌های ارسال‌شده به پشتیبانی Qortex را می‌بینند." />
          <Table nowrapHead head={['کاربر', 'ایمیل', 'یادداشت', '']}
            empty={<Empty icon="shield" title="پشتیبان فنی تعریف نشده است"
              hint="بدون پشتیبان فنی، تیکت‌های ارسالی به پشتیبانی سامانه بی‌جواب می‌مانند." />}>
            {agents.map((a) => (
              <tr key={a.userId}>
                <td className="font-semibold">{a.fullName}</td>
                <td className="text-muted en text-sm">{a.email}</td>
                <td className="text-sm text-muted">{a.note ?? '—'}</td>
                <td>
                  <Button size="sm" variant="ghost" icon="trash" disabled={busyUser === a.userId}
                    onClick={() => void untagAgent(a.userId)}>
                    <T>حذف</T>
                  </Button>
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}
      {/* گزارش‌های تخلف (v1.5) — فقط حالت سرور */}
      {ticketMode === 'api' && (session?.role === 'super_admin' || orgId) && <AbuseReportsCard orgId={session?.role === 'super_admin' ? null : orgId} />}
    </div>
  );
}
