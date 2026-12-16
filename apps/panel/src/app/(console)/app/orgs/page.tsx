'use client';
/* سازمان‌های پلتفرم.

   مثل «مدیریت کاربران»، این صفحه هم از `db.orgs` محلی می‌خواند و پنج
   سازمانی که `apps/api/app/tools/seed_load.py` ساخته بود را نمی‌دید.
   حالا در حالت `api` از `GET /admin/orgs` می‌آید.

   ⚠️ «قفل بحرانی» فعلاً فقط در حالت محلی کار می‌کند — اندپوینتش
   (`POST /admin/crisis/lockdown-org/{id}`) هست ولی وضعیتِ قفل در
   پاسخِ فهرست برنمی‌گردد، پس دکمه‌ای که نتیجه‌اش دیده نمی‌شود نمایش
   نمی‌دهیم. مخفی‌کردن دکمهٔ بی‌اثر صادقانه‌تر از نشان‌دادنش است — همان
   قاعدهٔ `FEATURES` در ticket-service. */
import { T } from '@/components/ui/T';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Badge, Button, Card, Empty, Field, Input, Modal, Note, Pagination, Skeleton, Table, Textarea, rowNumber } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useSession } from '@/lib/store/app-store';
import { fmt, toFaDigits, toJalali } from '@/lib/format';
import {
  directoryIsLive, listOrgs, listProposals, listUsers,
  type DirectoryOrg,
} from '@/lib/api/directory-service';

/** نوع لایسنسِ سرور به فارسی — همان واژه‌هایی که در بقیهٔ رابط هست */
const LICENSE_LABEL: Record<string, string> = {
  trial: 'آزمایشی', basic: 'پایه', standard: 'استاندارد',
  professional: 'حرفه‌ای', enterprise: 'سازمانی',
};

const PAGE_SIZE = 20;

export default function OrgsPage() {
  const router = useRouter();
  const db = useAppStore((s) => s.db);
  const session = useSession();
  /* `GET /admin/orgs` فقط سوپرادمین را می‌پذیرد — بقیه ۴۰۳ می‌گیرند.
     درخواستی که می‌دانیم رد می‌شود را نمی‌فرستیم. */
  const canQuery = directoryIsLive && session?.role === 'super_admin';
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);
  const [lock, setLock] = useState<any>(null);
  const [reason, setReason] = useState('');

  const [orgs, setOrgs] = useState<DirectoryOrg[]>([]);
  const [userCount, setUserCount] = useState<Record<string, number>>({});
  const [propCount, setPropCount] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [q, setQ] = useState('');
  const [page, setPage] = useState(1);

  useEffect(() => {
    if (!canQuery) return;
    let alive = true;
    setLoading(true);
    /* شمارشِ کاربر و طرحِ هر سازمان از خودِ فهرست‌ها درمی‌آید، نه از
       یک اندپوینت آماری — چون چنین اندپوینتی هنوز نیست و صفر نشان‌دادن
       بدتر از یک شمارشِ درست روی صفحهٔ اول است. */
    Promise.all([listOrgs(), listUsers({ pageSize: 100 }), listProposals({ pageSize: 100 })])
      .then(([o, u, p]) => {
        if (!alive) return;
        setOrgs(o.items);
        const uc: Record<string, number> = {};
        for (const x of u.items) if (x.orgId) uc[x.orgId] = (uc[x.orgId] ?? 0) + 1;
        const pc: Record<string, number> = {};
        for (const x of p.items) if (x.orgId) pc[x.orgId] = (pc[x.orgId] ?? 0) + 1;
        setUserCount(uc); setPropCount(pc); setError('');
      })
      .catch((e) => { if (alive) setError(e?.message || 'فهرست سازمان‌ها از سرور نیامد.'); })
      .finally(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
  }, [canQuery]);

  const localOrgs = db.orgs ?? [];
  const matched = orgs.filter((o) =>
    !q.trim() || o.name.includes(q.trim()) || (o.slug ?? '').includes(q.trim()));
  const shown = matched.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  const count = canQuery ? orgs.length : localOrgs.length;

  return (
    <div className="grid gap-3">
      <PageHeader icon="building" title="سازمان‌ها" sub={`${toFaDigits(fmt(count))} سازمان روی پلتفرم`} />

      {error && <Note tone="danger">{error}</Note>}

      <Card>
        {loading ? (
          <div className="grid gap-2">{Array.from({ length: 5 }, (_, i) => <Skeleton key={i} h={38} />)}</div>
        ) : canQuery ? (
          <>
          <div className="grid gap-2 mb-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
            <Field label="جست‌وجو" hint="نام یا شناسهٔ کوتاه">
              <Input value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} placeholder="نام سازمان…" />
            </Field>
          </div>
          <Table nowrapHead head={['#', 'نام', 'شناسهٔ کوتاه', 'پلن', 'کاربران', 'طرح‌ها', 'انقضای لایسنس', 'وضعیت', 'عملیات']}
            empty={<Empty icon="building" title="سازمانی نیست" />}>
            {shown.map((o, i) => (
              /* کلیک روی ردیف به صفحهٔ جزئیات می‌رود — خواستهٔ صریح
                 مالک. دکمهٔ «جزئیات» هم هست چون ردیفِ کلیک‌شدنی برای
                 صفحه‌خوان و کیبورد کافی نیست. */
              <tr key={o.id} style={{ cursor: 'pointer' }} title="نمایش جزئیات سازمان"
                onClick={() => router.push(`/app/orgs/${o.id}`)}>
                <td className="num text-muted">{toFaDigits(rowNumber(page, PAGE_SIZE, i))}</td>
                <td className="font-semibold">{o.name}</td>
                <td className="en text-xs text-muted">{o.slug ?? '—'}</td>
                <td><Badge tone="accent">{LICENSE_LABEL[o.licenseType ?? ''] ?? o.licenseType ?? '—'}</Badge></td>
                <td className="num">{toFaDigits(fmt(userCount[o.id] ?? 0))}</td>
                <td className="num">{toFaDigits(fmt(propCount[o.id] ?? 0))}</td>
                <td className="num">{o.licenseExpiresISO ? toJalali(o.licenseExpiresISO) : '—'}</td>
                <td><Badge tone={o.isActive ? 'success' : 'danger'} dot>{o.isActive ? 'فعال' : 'غیرفعال'}</Badge></td>
                <td onClick={(e) => e.stopPropagation()}>
                  <Button size="sm" variant="soft" icon="eye"
                    onClick={() => router.push(`/app/orgs/${o.id}`)}><T>جزئیات</T></Button>
                </td>
              </tr>
            ))}
          </Table>
          <Pagination page={page} pageSize={PAGE_SIZE} total={matched.length} onPage={setPage} />
          </>
        ) : (
          <Table nowrapHead head={['نام', 'پلن', 'کاربران', 'طرح‌ها', 'وضعیت', '']} empty={<Empty icon="building" title="سازمانی نیست" />}>
            {localOrgs.map((o: any) => {
              const proposals = (db.proposals ?? []).filter((p: any) => p.orgId === o.id).length;
              const users = (db.users ?? []).filter((u: any) => u.orgId === o.id).length;
              return (
                <tr key={o.id}>
                  <td className="font-semibold">{o.name}</td>
                  <td><Badge tone="accent">{o.plan}</Badge></td>
                  <td className="num">{toFaDigits(fmt(users))}</td>
                  <td className="num">{toFaDigits(fmt(proposals))}</td>
                  <td><Badge tone={o.locked ? 'danger' : 'success'} dot>{o.locked ? 'قفل بحرانی' : 'فعال'}</Badge></td>
                  <td>
                    <Button size="sm" variant={o.locked ? 'soft' : 'danger'} icon="lock" onClick={() => { setLock(o); setReason(''); }}>
                      {o.locked ? 'رفع قفل' : 'قفل بحرانی'}
                    </Button>
                  </td>
                </tr>
              );
            })}
          </Table>
        )}
      </Card>

      <Modal open={!!lock} onClose={() => setLock(null)} title={lock?.locked ? 'رفع قفل سازمان' : 'قفل بحرانی سازمان'}
        footer={<>
          <Button variant="danger" icon="lock" disabled={!reason.trim()} onClick={() => {
            commit((d: any) => { d.orgs = (d.orgs ?? []).map((x: any) => (x.id === lock.id ? { ...x, locked: !lock.locked, lockReason: reason } : x)); });
            setLock(null); toast(lock.locked ? 'قفل برداشته شد.' : 'سازمان قفل شد.', 'info');
          }}><T>تأیید</T></Button>
          <Button variant="ghost" onClick={() => setLock(null)}><T>انصراف</T></Button>
        </>}>
        <Field label="دلیل (الزامی)" hint="در لاگ حسابرسی ثبت می‌شود">
          <Textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={3} autoFocus />
        </Field>
      </Modal>
    </div>
  );
}
