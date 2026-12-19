'use client';
/* کلیدهای API سازمان (مدیر سازمان) — CORE-API-01.
   بدون «حق اتصال API» مؤثر (اعطای سوپرادمین) کلید ساخته نمی‌شود؛ وضعیت حق اتصال، سقف کلید و سقف نرخ همین‌جا
   دیده می‌شود. کلید کامل فقط یک بار نمایش داده می‌شود؛ دامنه «فقط خواندن» یا «خواندن و نوشتن». */
import { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Card, Empty, Field, Input, Modal, Note, SectionTitle, Switch, Table } from '@/components/ui';
import { T } from '@/components/ui/T';
import { DatePicker } from '@/components/ui/DatePicker';
import { useAppStore } from '@/lib/store/app-store';
import { daysUntil, fmt, toFaDigits, toJalali } from '@/lib/format';
import { apiKeysAreLive, createKey, listKeys, myGrant, revokeKey, type ApiKey, type Grant } from '@/lib/api/apikey-service';

/** حق اتصال محلی (حالت نمایشی) — همان قاعدهٔ grantActive صفحهٔ سوپرادمین */
function localGrant(db: any, orgId: string | null): Grant | null {
  const g = (db.apiAccessGrants ?? []).find((x: any) => x.orgId === orgId);
  if (!g) return null;
  const enabled = (g.enabled ?? g.isActive ?? true) !== false;
  const effective = enabled && !(g.expiresAtISO && daysUntil(g.expiresAtISO) < 0);
  const active = (db.apiKeys ?? []).filter((k: any) => k.orgId === orgId && k.isActive !== false && k.scope !== 'platform').length;
  return { orgId: g.orgId, enabled, billing: g.billing ?? 'paid', monthlyFeeRial: g.monthlyFeeRial ?? 0, maxKeys: g.maxKeys ?? 2,
    activeKeys: active, rateLimitPerMin: g.rateLimitPerMin ?? 60, expiresAtISO: g.expiresAtISO ?? null, note: g.note ?? '', effective };
}

export function OrgApiKeysCard({ orgId }: { orgId: string | null }) {
  const db = useAppStore((s) => s.db);
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);
  const [grant, setGrant] = useState<Grant | null>(null);
  const [keys, setKeys] = useState<ApiKey[]>([]);
  const [form, setForm] = useState<{ name: string; write: boolean; expires: string } | null>(null);
  const [plain, setPlain] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [loadErr, setLoadErr] = useState<string | null>(null);

  const reload = useCallback(async () => {
    if (!apiKeysAreLive) return;
    // خطای واقعی (مثلاً «تیم و دعوت» در پلن نیست — ۴۰۲) نمایش داده می‌شود؛ قبلاً همیشه «حق اتصال فعال نیست» می‌آمد
    try { setGrant(await myGrant()); setLoadErr(null); } catch (e) { setGrant(null); setLoadErr(e instanceof Error ? e.message : null); }
    if (orgId) { try { setKeys(await listKeys(orgId)); } catch { setKeys([]); } }
  }, [orgId]);
  useEffect(() => { void reload(); }, [reload]);

  const g = apiKeysAreLive ? grant : localGrant(db, orgId);
  const list: ApiKey[] = apiKeysAreLive ? keys : (db.apiKeys ?? [])
    .filter((k: any) => k.orgId === orgId && k.scope !== 'platform')
    .map((k: any) => ({ id: k.id, name: k.name ?? k.label, prefix: k.prefix ?? k.keyPreview ?? '', scopes: k.scopes ?? ['read'],
      createdAtISO: k.createdAtISO ?? null, lastUsedAtISO: k.lastUsedAtISO ?? null, expiresAtISO: k.expiresAtISO ?? null, isActive: k.isActive !== false }));
  const active = list.filter((k) => k.isActive).length;
  const canCreate = !!g?.effective && active < (g?.maxKeys ?? 0);

  const create = async () => {
    if (!form?.name.trim()) return;
    setBusy(true);
    try {
      if (apiKeysAreLive) {
        const r = await createKey({ name: form.name, orgId, write: form.write, expiresAtISO: form.expires || null });
        setPlain(r.plain); await reload();
      } else {
        const full = `qtx_${Math.random().toString(36).slice(2)}${Math.random().toString(36).slice(2)}${Math.random().toString(36).slice(2)}`;
        commit((d) => { d.apiKeys = [...(d.apiKeys ?? []), { id: `ak${Date.now()}`, name: form.name.trim(), prefix: full.slice(0, 12), orgId, scope: 'org',
          scopes: form.write ? ['read', 'write'] : ['read'], createdAtISO: new Date().toISOString(), lastUsedAtISO: null, expiresAtISO: form.expires || null, isActive: true }]; });
        setPlain(full);
      }
      setForm(null);
    } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
    finally { setBusy(false); }
  };

  const revoke = async (k: ApiKey) => {
    if (!window.confirm('این کلید باطل شود؟ سیستم‌هایی که با آن وصل‌اند قطع می‌شوند.')) return;
    try {
      if (apiKeysAreLive) { await revokeKey(k.id); await reload(); }
      else commit((d) => { d.apiKeys = (d.apiKeys ?? []).map((x: any) => (x.id === k.id ? { ...x, isActive: false } : x)); });
      toast('کلید باطل شد.', 'info');
    } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
  };

  return (
    <Card>
      <SectionTitle icon="key" title="کلیدهای API سازمان"
        sub={g?.effective ? `حق اتصال فعال — ${toFaDigits(fmt(active))} از ${toFaDigits(fmt(g.maxKeys))} کلید · سقف ${toFaDigits(fmt(g.rateLimitPerMin))} درخواست در دقیقه` : 'حق اتصال API برای این سازمان فعال نیست'}
        action={<Button size="sm" variant="soft" icon="plus" disabled={!canCreate} title={!g?.effective ? 'حق اتصال API فعال نیست' : !canCreate ? 'به سقف کلید رسیده‌اید' : undefined}
          onClick={() => setForm({ name: '', write: false, expires: '' })}><T>ساخت کلید</T></Button>} />
      {!g?.effective
        ? <Note tone="warning">{loadErr ? <span>{loadErr}</span> : <T>اتصال سیستم‌های دیگر به کورتکس با کلید API یک سرویس افزوده است و باید سوپرادمین آن را برای سازمان شما فعال کند. برای فعال‌سازی تیکت بزنید.</T>}</Note>
        : <Note tone="info"><T>کلید را در هدر X-API-Key هر درخواست بفرستید؛ نشانی پایه همان /api/v1 است. کلید کامل فقط یک بار نمایش داده می‌شود.</T>{g.expiresAtISO ? <> <T>انقضای حق اتصال:</T> {toJalali(g.expiresAtISO)}</> : null}</Note>}
      <Table nowrapHead head={['نام', 'پیشوند', 'دامنه', 'ساخت', 'آخرین استفاده', 'وضعیت', '']} empty={<Empty icon="key" title="کلیدی ندارید" />}>
        {list.map((k) => (
          <tr key={k.id}>
            <td className="font-semibold">{k.name}</td>
            <td className="en num">{k.prefix}…</td>
            <td><Badge tone={k.scopes.includes('write') ? 'warning' : 'default'}>{k.scopes.includes('write') ? 'خواندن و نوشتن' : 'فقط خواندن'}</Badge></td>
            <td className="num text-muted">{k.createdAtISO ? toJalali(k.createdAtISO) : '—'}</td>
            <td className="num text-muted">{k.lastUsedAtISO ? toJalali(k.lastUsedAtISO) : 'استفاده نشده'}</td>
            <td><Badge tone={k.isActive ? 'success' : 'default'} dot>{k.isActive ? 'فعال' : 'باطل‌شده'}</Badge></td>
            <td>{k.isActive && <Button size="sm" variant="danger" icon="trash" onClick={() => revoke(k)}><T>ابطال</T></Button>}</td>
          </tr>
        ))}
      </Table>

      <Modal open={!!form} onClose={() => setForm(null)} title="کلید API جدید"
        footer={<>
          <Button variant="primary" icon="key" loading={busy} disabled={!form?.name.trim()} onClick={create}><T>ساخت کلید</T></Button>
          <Button variant="soft" onClick={() => setForm(null)}><T>انصراف</T></Button>
        </>}>
        {form && <div className="grid gap-2">
          <Field label="نام کلید" hint="مثلاً «سامانهٔ حسابداری» — برای اینکه بدانید این کلید مالِ کدام سیستم است">
            <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} autoFocus maxLength={100} />
          </Field>
          <div className="glass-sm p-2 flex items-center justify-between gap-2">
            <span className="text-sm"><T>اجازهٔ نوشتن (ساخت و ویرایش داده)</T></span>
            <Switch checked={form.write} onChange={(v) => setForm({ ...form, write: v })} ariaLabel="اجازهٔ نوشتن" />
          </div>
          <Field label="تاریخ انقضای کلید" hint="خالی یعنی تا ابطال یا پایان حق اتصال">
            <DatePicker value={form.expires} onChange={(iso) => setForm({ ...form, expires: iso })} ariaLabel="تاریخ انقضای کلید" />
          </Field>
        </div>}
      </Modal>

      <Modal open={!!plain} onClose={() => setPlain(null)} title="کلید API شما">
        <Note tone="danger"><T>همین حالا کپی کنید — این کلید دیگر نمایش داده نمی‌شود.</T></Note>
        <div className="glass-sm p-2 mt-2 en num" style={{ wordBreak: 'break-all' }} data-i18n-skip>{plain}</div>
        <Button variant="primary" icon="copy" className="mt-2" onClick={() => { navigator.clipboard?.writeText(plain ?? ''); toast('کپی شد.', 'success'); }}><T>کپی کلید</T></Button>
      </Modal>
    </Card>
  );
}
