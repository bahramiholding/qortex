'use client';
import { T } from '@/components/ui/T';
import { Badge, Button, Card, Empty, Table } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { ROLE_LABEL, type Role } from '@/lib/generated/features';
import { toJalali } from '@/lib/format';

export default function MyOrgsPage() {
  const db = useAppStore((s) => s.db);
  const session = useAppStore((s) => s.session)!;
  const scope = useLocalScope();   // شناسهٔ محلی، نه شناسهٔ سرور — app-store.ts › useLocalScope
  const setSession = useAppStore((s) => s.setSession);
  const toast = useAppStore((s) => s.toast);
  const mine = (db.memberships ?? []).filter((m: any) => m.userId === scope.userId);

  return (
    <div className="grid gap-3">
      <PageHeader icon="building2" title="سازمان‌های من" sub="نقش شما در هر سازمان می‌تواند متفاوت باشد" />
      <Card>
        <Table nowrapHead head={['سازمان', 'نقش من', 'وضعیت', 'عضویت از', '']} empty={<Empty icon="building" title="عضو سازمانی نیستید" />}>
          {mine.map((m: any) => {
            const o = (db.orgs ?? []).find((x: any) => x.id === m.orgId);
            const current = m.orgId === scope.orgId;
            return (
              <tr key={m.id}>
                <td className="font-semibold">{o?.name ?? m.orgId} {current && <Badge tone="accent"><T>جاری</T></Badge>}</td>
                <td>{ROLE_LABEL[m.orgRole as Role]}</td>
                <td><Badge tone={m.status === 'active' ? 'success' : 'warning'} dot>{m.status === 'active' ? 'فعال' : 'در انتظار'}</Badge></td>
                <td className="num text-muted">{m.joinedAtISO ? toJalali(m.joinedAtISO) : '—'}</td>
                <td>
                  {!current && m.status === 'active' && (
                    <Button size="sm" variant="soft" icon="refresh" onClick={() => {
                      setSession({ ...session, orgId: m.orgId, role: m.orgRole });
                      toast(`به «${o?.name}» سوییچ کردید — نقش شما اکنون ${ROLE_LABEL[m.orgRole as Role]} است.`, 'success');
                    }}><T>سوییچ</T></Button>
                  )}
                </td>
              </tr>
            );
          })}
        </Table>
      </Card>
    </div>
  );
}
