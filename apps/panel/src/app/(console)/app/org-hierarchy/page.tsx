'use client';
/* ارتباط سازمانی — پورت کامل از دمو (`pageOrgHierarchy`).

   ══ سه اشکال ══

   ۱) **راهی برای ساختن درخواست نبود.** صفحه فقط رابطه‌های موجود را
      نشان می‌داد. دمو دکمهٔ «درخواست ارتباط جدید» داشت با انتخاب
      سازمان مقابل و جهت رابطه.

   ۲) **وضعیت با نام غلط خوانده می‌شد.** داده `status: 'accepted'`
      دارد ولی صفحه `'active'` می‌خواند، پس رابطهٔ تأییدشده «در انتظار
      تأیید» نشان داده می‌شد و دکمهٔ فسخ هرگز ظاهر نمی‌شد. (سومین بار
      در این پروژه که نام غلط بی‌صدا اشتباه نشان می‌دهد.)

   ۳) **تأیید به دستِ نادرست بود.** شرط `l.parentOrgId === scope.orgId`
      بود، یعنی همیشه والد تأیید می‌کرد. ولی اگر خودِ والد درخواست را
      فرستاده باشد، او باید منتظر بماند و *زیرمجموعه* تأیید کند. قاعدهٔ
      درست همان دمو است: هرکس درخواست را نفرستاده، تأیید می‌کند —
      `requestedByOrgId !== myOrgId`. با شرط قبلی، درخواستِ ارسالی
      توسط والد هرگز قابل‌تأیید نبود و برای همیشه معلق می‌ماند. */
import { T } from '@/components/ui/T';
import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Badge, Button, Card, Empty, Field, Modal, Note, SectionTitle, Select, StatCard, Table,
} from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { fmt, toFaDigits, toJalali } from '@/lib/format';
import { DATA_MODE, api } from '@/lib/api/client';
import { Input } from '@/components/ui';

/* v1.5 — حالت سرور: /org-hierarchy/{org}/links، /request، /links/{id}/respond، DELETE /links/{id} و درخت
   زیرمجموعه‌ها (/descendants). سازمان مقابل با «شناسهٔ سازمان» مشخص می‌شود (مدیر سازمان فهرست همهٔ
   سازمان‌ها را نمی‌بیند)؛ شناسهٔ سازمان خودتان برای ارسال به طرف مقابل همین‌جا نمایش داده می‌شود. */
const LIVE = DATA_MODE === 'api';
const toLink = (l: any): Link => ({ id: String(l.id), parentOrgId: String(l.parent_org_id), childOrgId: String(l.child_org_id),
  parentOrgName: l.parent_org_name ?? undefined, childOrgName: l.child_org_name ?? undefined, status: l.status,
  requestedByOrgId: l.requested_by_org_id ? String(l.requested_by_org_id) : undefined, createdAtISO: l.created_at });

interface Link {
  id: string; parentOrgId: string; childOrgId: string;
  parentOrgName?: string; childOrgName?: string;
  status?: string; requestedByOrgId?: string; createdAtISO?: string;
}

/** وضعیت‌های تأییدشده — هر دو نگارش، چون دادهٔ قدیمی `active` دارد و
    دادهٔ دمو `accepted`. */
const isAccepted = (l: Link) => ['accepted', 'active'].includes(l.status ?? '');
const isPending = (l: Link) => (l.status ?? 'pending') === 'pending';

export default function OrgHierarchyPage() {
  const db = useAppStore((s) => s.db);
  const scope = useLocalScope();   // شناسهٔ محلی، نه شناسهٔ سرور
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);

  const session = useAppStore((s) => s.session);
  const myOrgId = (LIVE ? session?.orgId : scope.orgId) ?? '';
  const orgs = db.orgs ?? [];
  const [srvLinks, setSrvLinks] = useState<Link[]>([]);
  const [tree, setTree] = useState<{ id: string; name: string | null }[]>([]);
  const reload = useCallback(async () => {
    if (!LIVE || !myOrgId) return;
    try {
      const g = await api.get<any>(`/org-hierarchy/${myOrgId}/links`);
      setSrvLinks([...g.pending_incoming, ...g.pending_outgoing, ...g.accepted_as_parent, ...g.accepted_as_child].map(toLink));
      const d = await api.get<any>(`/org-hierarchy/${myOrgId}/descendants`);
      setTree((d.organizations ?? []).map((o: any) => ({ id: String(o.id), name: o.name })));
    } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
  }, [myOrgId, toast]);
  useEffect(() => { void reload(); }, [reload]);
  const all: Link[] = LIVE ? srvLinks : (db.orgHierarchyLinks ?? []);
  const nameOf = (id: string) => {
    const l = all.find((x) => x.parentOrgId === id || x.childOrgId === id);
    return orgs.find((o: any) => o.id === id)?.name ?? (l ? (l.parentOrgId === id ? l.parentOrgName : l.childOrgName) : undefined)
      ?? (id === myOrgId ? orgs.find((o: any) => o.id === scope.orgId)?.name : undefined) ?? id;
  };
  const myOrgName = nameOf(myOrgId);

  const [ask, setAsk] = useState<{ targetOrgId: string; direction: 'i_am_child' | 'i_am_parent' } | null>(null);
  const [dissolve, setDissolve] = useState<Link | null>(null);

  const links = useMemo(
    () => all.filter((l) => l.parentOrgId === myOrgId || l.childOrgId === myOrgId),
    [all, myOrgId],
  );

  /* درخواست را کسی تأیید می‌کند که *نفرستاده*. اگر فرستنده ثبت نشده
     باشد (دادهٔ قدیمی)، به قاعدهٔ قدیمیِ «والد تأیید می‌کند» برمی‌گردیم
     تا رابطه‌های موجود بی‌صاحب نمانند. */
  const isMine = (l: Link) => (l.requestedByOrgId ? l.requestedByOrgId === myOrgId : l.childOrgId === myOrgId);
  const incoming = links.filter((l) => isPending(l) && !isMine(l));
  const outgoing = links.filter((l) => isPending(l) && isMine(l));
  const accepted = links.filter(isAccepted);

  const setStatus = async (l: Link, status: string, msg: string) => {
    if (LIVE) {
      try {
        if (status === 'accepted' || status === 'rejected') await api.post(`/org-hierarchy/links/${l.id}/respond`, { accept: status === 'accepted' }, { query: { org_id: myOrgId } });
        else await api.del(`/org-hierarchy/links/${l.id}`, { query: { org_id: myOrgId } });
        await reload(); toast(msg, status === 'rejected' || status === 'terminated' ? 'info' : 'success');
      } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
      return;
    }
    commit((d: any) => {
      d.orgHierarchyLinks = (d.orgHierarchyLinks ?? []).map((x: Link) => (x.id === l.id ? { ...x, status } : x));
    });
    toast(msg, status === 'rejected' || status === 'terminated' ? 'info' : 'success');
  };

  const submitRequest = async () => {
    if (!ask?.targetOrgId) { toast('سازمان مقابل را انتخاب کنید.', 'error'); return; }
    if (LIVE) {
      const target = ask.targetOrgId.trim();
      if (!/^[0-9a-f-]{36}$/i.test(target)) { toast('شناسهٔ سازمان مقابل معتبر نیست.', 'error'); return; }
      try {
        await api.post(`/org-hierarchy/${myOrgId}/request`, { target_org_id: target, direction: ask.direction });
        setAsk(null); await reload(); toast('درخواست ارسال شد — تا تأیید طرف مقابل اثری ندارد.', 'success');
      } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
      return;
    }
    const parentOrgId = ask.direction === 'i_am_child' ? ask.targetOrgId : myOrgId;
    const childOrgId = ask.direction === 'i_am_child' ? myOrgId : ask.targetOrgId;

    /* رابطهٔ تکراری یا حلقه نباید ساخته شود. بدون این بررسی، دو سازمان
       می‌توانستند والدِ هم شوند و درخت بی‌معنا می‌شد. */
    if (parentOrgId === childOrgId) { toast('سازمان نمی‌تواند با خودش رابطه بسازد.', 'error'); return; }
    const dup = all.find((l) => !['rejected', 'terminated'].includes(l.status ?? '')
      && ((l.parentOrgId === parentOrgId && l.childOrgId === childOrgId)
        || (l.parentOrgId === childOrgId && l.childOrgId === parentOrgId)));
    if (dup) { toast('بین این دو سازمان از قبل رابطه‌ای هست.', 'error'); return; }

    commit((d: any) => {
      d.orgHierarchyLinks = [...(d.orgHierarchyLinks ?? []), {
        id: `h${Date.now()}`, parentOrgId, childOrgId,
        parentOrgName: nameOf(parentOrgId), childOrgName: nameOf(childOrgId),
        status: 'pending', requestedByOrgId: myOrgId,
        createdAtISO: new Date().toISOString().slice(0, 10),
      }];
    });
    setAsk(null);
    toast('درخواست ارسال شد — تا تأیید طرف مقابل اثری ندارد.', 'success');
  };

  return (
    <div className="grid gap-3">
      <PageHeader icon="building" title="ارتباط سازمانی"
        sub={`سازمان جاری: ${myOrgName}`}
        action={<Button variant="primary" icon="plus"
          onClick={() => setAsk({ targetOrgId: LIVE ? '' : (orgs.find((o: any) => o.id !== myOrgId)?.id ?? ''), direction: 'i_am_child' })}>
          <T>درخواست ارتباط جدید</T></Button>} />

      <Note tone="info">
        <T>یک شرکت می‌تواند هم‌زمان زیر چند صندوق یا سازمان بالادستی باشد. رابطه تا وقتی طرف مقابل تأیید نکند هیچ اثری ندارد.</T>
        {LIVE && myOrgId && <div className="mt-1 text-sm"><T>شناسهٔ سازمان شما (برای ارسال به طرف مقابل):</T>{' '}
          <code className="en num" data-i18n-skip>{myOrgId}</code>{' '}
          <button type="button" className="text-accent" onClick={() => { navigator.clipboard?.writeText(myOrgId); toast('کپی شد.', 'success'); }}><T>کپی</T></button></div>}
      </Note>

      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
        <StatCard icon="check" label="رابطهٔ تأییدشده" value={toFaDigits(fmt(accepted.length))} tone="success" />
        <StatCard icon="clock" label="در انتظار تأیید شما" value={toFaDigits(fmt(incoming.length))}
          tone={incoming.length ? 'warning' : 'accent'} />
        <StatCard icon="send" label="ارسالی — منتظر پاسخ" value={toFaDigits(fmt(outgoing.length))} />
      </div>

      {/* ورودی‌ها اول می‌آیند چون تنها بخشی‌اند که *از کاربر کار می‌خواهند* */}
      {incoming.length > 0 && (
        <Card>
          <SectionTitle icon="alert" title="درخواست‌های ورودی — نیاز به تأیید شما"
            sub="تا وقتی پاسخ ندهید، رابطه برقرار نمی‌شود" />
          <div className="grid gap-2">
            {incoming.map((l) => (
              <div key={l.id} className="glass-sm p-3 flex items-center justify-between flex-wrap gap-2">
                <div className="text-sm">
                  {l.parentOrgId === myOrgId
                    ? <><b>«{nameOf(l.childOrgId)}»</b> <T>می‌خواهد زیرمجموعهٔ شما شود</T></>
                    : <><b>«{nameOf(l.parentOrgId)}»</b> <T>می‌خواهد شما را زیرمجموعهٔ خودش کند</T></>}
                  <div className="text-xs text-muted mt-1 num">
                    {l.createdAtISO ? toJalali(l.createdAtISO) : ''}
                  </div>
                </div>
                <div className="flex gap-2">
                  <Button size="sm" variant="primary" icon="check"
                    onClick={() => setStatus(l, 'accepted', 'رابطه تأیید شد.')}><T>تأیید</T></Button>
                  <Button size="sm" variant="danger" icon="x"
                    onClick={() => setStatus(l, 'rejected', 'درخواست رد شد.')}><T>رد</T></Button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {outgoing.length > 0 && (
        <Card>
          <SectionTitle icon="clock" title="درخواست‌های ارسالی" sub="در انتظار پاسخ طرف مقابل" />
          <Table nowrapHead head={['طرف مقابل', 'نقش ما', 'تاریخ درخواست', 'عملیات']}>
            {outgoing.map((l) => (
              <tr key={l.id}>
                <td className="font-semibold">{nameOf(l.parentOrgId === myOrgId ? l.childOrgId : l.parentOrgId)}</td>
                <td>{l.parentOrgId === myOrgId ? 'بالادستی' : 'زیرمجموعه'}</td>
                <td className="num text-muted">{l.createdAtISO ? toJalali(l.createdAtISO) : '—'}</td>
                <td>
                  <Button size="sm" variant="ghost" icon="x"
                    onClick={() => setStatus(l, 'terminated', 'درخواست پس گرفته شد.')}><T>پس‌گرفتن</T></Button>
                </td>
              </tr>
            ))}
          </Table>
        </Card>
      )}

      <Card>
        <SectionTitle icon="building" title="رابطه‌های تأییدشده" />
        <Table nowrapHead head={['سازمان', 'نسبت', 'وضعیت', 'از تاریخ', 'عملیات']}
          empty={<Empty icon="building" title="هنوز رابطهٔ تأییدشده‌ای نیست"
            hint="با «درخواست ارتباط جدید» شروع کنید" />}>
          {accepted.map((l) => (
            <tr key={l.id}>
              <td className="font-semibold">{nameOf(l.parentOrgId === myOrgId ? l.childOrgId : l.parentOrgId)}</td>
              <td>
                <Badge tone="accent">
                  {l.parentOrgId === myOrgId ? 'زیرمجموعهٔ ما' : 'بالادستی ما'}
                </Badge>
              </td>
              <td><Badge tone="success" dot><T>تأییدشده</T></Badge></td>
              <td className="num text-muted">{l.createdAtISO ? toJalali(l.createdAtISO) : '—'}</td>
              <td>
                <Button size="sm" variant="danger" icon="trash" onClick={() => setDissolve(l)}><T>فسخ رابطه</T></Button>
              </td>
            </tr>
          ))}
        </Table>
      </Card>

      {LIVE && (
        <Card>
          <SectionTitle icon="layers" title="زیرمجموعه‌های سازمان (همهٔ سطح‌ها)" sub="سازمان‌هایی که مستقیم یا غیرمستقیم زیرمجموعهٔ شما هستند" />
          {tree.length === 0 ? <Empty icon="building" title="زیرمجموعه‌ای ندارید" />
            : <div className="flex gap-1 flex-wrap">{tree.map((o) => <Badge key={o.id}>{o.name ?? o.id}</Badge>)}</div>}
        </Card>
      )}

      <Modal open={!!ask} onClose={() => setAsk(null)} title="درخواست ارتباط سازمانی"
        footer={<>
          <Button variant="primary" icon="send" onClick={submitRequest}><T>ارسال درخواست</T></Button>
          <Button variant="soft" onClick={() => setAsk(null)}><T>انصراف</T></Button>
        </>}>
        {ask && (
          <div className="grid gap-2">
            {LIVE ? (
              <Field label="شناسهٔ سازمان مقابل" hint="مدیر سازمان مقابل شناسهٔ سازمانش را از همین صفحه برای شما می‌فرستد">
                <Input ltr value={ask.targetOrgId} onChange={(e) => setAsk({ ...ask, targetOrgId: e.target.value })} placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx" />
              </Field>
            ) : (
              <Field label="سازمان مقابل">
                <Select value={ask.targetOrgId} onChange={(e) => setAsk({ ...ask, targetOrgId: e.target.value })}>
                  {orgs.filter((o: any) => o.id !== myOrgId).map((o: any) => (
                    <option key={o.id} value={o.id}>{o.name}</option>
                  ))}
                </Select>
              </Field>
            )}
            <Field label="نقش ما در این رابطه">
              <Select value={ask.direction}
                onChange={(e) => setAsk({ ...ask, direction: e.target.value as 'i_am_child' | 'i_am_parent' })}>
                <option value="i_am_child">ما زیرمجموعهٔ آن سازمان می‌شویم — مثلاً او صندوق است</option>
                <option value="i_am_parent">آن سازمان زیرمجموعهٔ ما می‌شود</option>
              </Select>
            </Field>
            <Note tone="info">
              <T>درخواست برای طرف مقابل فرستاده می‌شود و تا تأیید او هیچ دسترسی یا گزارشی جابه‌جا نمی‌شود.</T>
            </Note>
          </div>
        )}
      </Modal>

      <Modal open={!!dissolve} onClose={() => setDissolve(null)} title="فسخ رابطهٔ سازمانی"
        footer={<>
          <Button variant="danger" icon="trash" onClick={() => {
            setStatus(dissolve as Link, 'terminated', 'رابطه فسخ شد.');
            setDissolve(null);
          }}><T>فسخ رابطه</T></Button>
          <Button variant="soft" onClick={() => setDissolve(null)}><T>انصراف</T></Button>
        </>}>
        {dissolve && (
          <div className="text-sm">
            <T>رابطه با</T> «{nameOf(dissolve.parentOrgId === myOrgId ? dissolve.childOrgId : dissolve.parentOrgId)}»{' '}
            <T>فسخ شود؟ گزارش‌ها و دسترسی‌هایی که از این رابطه می‌آمدند قطع می‌شوند.</T>
          </div>
        )}
      </Modal>
    </div>
  );
}
