'use client';
import { useT } from '@/lib/i18n';
import { useEffect, useState } from 'react';
import { Badge, Card, Empty, Field, Input, Select, Table } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore } from '@/lib/store/app-store';
import { securityError, securityIsLive, serverAuditLogs, type AuditRow } from '@/lib/api/security-service';

const SEV: Record<string, any> = { CRITICAL: 'danger', HIGH: 'danger', MEDIUM: 'warning', LOW: 'default' };

export default function AuditPage() {
  const t = useT();
  const db = useAppStore((s) => s.db);
  const [q, setQ] = useState('');
  const [sev, setSev] = useState('همه');
  /* v1.5.2 (بند ۸ و ۹) — در حالت API این صفحه هنوز دادهٔ نمونهٔ db.auditLogs را نشان می‌داد؛ مدیر پلتفرم
     هیچ رویداد واقعی (ورود ناموفق، تغییر نقش، فعالیت‌های ثبت‌شده) را نمی‌دید. حالا از /admin/audit-logs می‌خواند. */
  const [server, setServer] = useState<AuditRow[]>([]);
  const [loadErr, setLoadErr] = useState('');
  useEffect(() => {
    if (!securityIsLive) return;
    let live = true;
    serverAuditLogs(sev === 'همه' ? '' : sev.toLowerCase(), 1, 100)
      .then((r) => { if (live) { setServer(r.items); setLoadErr(''); } })
      .catch((e) => { if (live) setLoadErr(securityError(e, 'بارگذاری لاگ حسابرسی ناموفق بود')); });
    return () => { live = false; };
  }, [sev]);
  const source: any[] = securityIsLive
    ? server.map((l) => ({
      id: l.id,
      time: l.createdAtISO ? new Date(l.createdAtISO).toLocaleString('fa-IR') : '—',
      actor: l.userEmail ?? (l.userId ? l.userId.slice(0, 8) : '—'),
      org: l.orgId ? l.orgId.slice(0, 8) : null,
      action: l.action,
      detail: l.errorMessage ?? ([l.resourceType, l.resourceId].filter(Boolean).join(' · ') || '—'),
      severity: l.severity.toUpperCase(),
    }))
    : (db.auditLogs ?? []);
  const logs = source.filter((l: any) =>
    (!q.trim() || `${l.actor} ${l.action} ${l.detail} ${l.org}`.includes(q)) && (sev === 'همه' || l.severity === sev));

  return (
    <div className="grid gap-3">
      <PageHeader icon="shield" title="لاگ حسابرسی" sub="رویدادهای حساس سراسر پلتفرم" />
      <Card>
        <div className="grid gap-2 mb-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}>
          <Field label="جست‌وجو"><Input value={q} onChange={(e) => setQ(e.target.value)} /></Field>
          <Field label="شدت"><Select value={sev} onChange={(e) => setSev(e.target.value)}><option value="همه">{t('همه')}</option><option value="HIGH">{t('زیاد')}</option><option value="MEDIUM">{t('متوسط')}</option><option value="LOW">{t('کم')}</option>{securityIsLive && <option value="CRITICAL">{t('بحرانی')}</option>}</Select></Field>
        </div>
        {loadErr && <p className="text-sm text-danger mb-2" role="alert">{t(loadErr)}</p>}
        <Table nowrapHead head={['زمان', 'کاربر', 'سازمان', 'اقدام', 'جزئیات', 'شدت']} empty={<Empty icon="shield" title="رویدادی ثبت نشده" />}>
          {logs.map((l: any) => (
            <tr key={l.id}>
              <td className="num text-muted">{l.time}</td>
              <td className="font-semibold">{l.actor}</td>
              <td className="text-sm">{l.org ?? '—'}</td>
              <td><Badge tone="accent">{l.action}</Badge></td>
              <td className="text-sm">{l.detail}</td>
              <td><Badge tone={SEV[l.severity] ?? 'default'} dot>{l.severity}</Badge></td>
            </tr>
          ))}
        </Table>
      </Card>
    </div>
  );
}
