'use client';
/* تنظیمات تیکت در حالت دادهٔ محلی (پیش‌نمایش/آفلاین) — همان رفتار دمو (`ticketSettingsPanel`).

   پیش‌تر این صفحه در حالت محلی فقط «این بخش به بک‌اند نیاز دارد» نشان می‌داد و مالک گزارش داد
   «تیکت ناقص شده». دمو مرجع رفتاری است (CLAUDE.md ۳): دسته‌بندی‌ها، نقش‌های پاسخگو و دسترسی
   تیکت هر عضو (فعال، نقش، دسته‌ها) روی دادهٔ محلی قابل مدیریت است. در حالت سرور همان صفحهٔ
   عضویت سازمانیِ سرور استفاده می‌شود. */
import { useMemo, useState } from 'react';
import { Badge, Button, Card, Empty, Field, Input, Note, SectionTitle, Switch, Table } from '@/components/ui';
import { T } from '@/components/ui/T';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { useT } from '@/lib/i18n';
import { toFaDigits } from '@/lib/format';

type Cat = { id: string; name: string; orgId: string | null; colorHex?: string; isActive?: boolean };
type Role = { id: string; name: string; orgId: string | null; perms?: Record<string, boolean> };
type TicketAccess = { enabled: boolean; roleId: string | null; categoryIds: string[] };

const PERM_FA: Record<string, string> = {
  viewAll: 'دیدن همه', reply: 'پاسخ', close: 'بستن', assign: 'ارجاع', manageCategories: 'مدیریت دسته‌ها',
};

export function LocalTicketSettings() {
  const t = useT();
  const db = useAppStore((s) => s.db);
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);
  const session = useAppStore((s) => s.session)!;
  const scope = useLocalScope();
  const isSuper = session.role === 'super_admin';
  const canManage = isSuper || session.role === 'org_admin';

  const cats: Cat[] = useMemo(() => ((db.ticketCategories ?? []) as Cat[])
    .filter((c) => c.orgId === null || c.orgId === scope.orgId), [db.ticketCategories, scope.orgId]);
  const roles: Role[] = useMemo(() => ((db.ticketRoles ?? []) as Role[])
    .filter((r) => r.orgId === null || r.orgId === scope.orgId), [db.ticketRoles, scope.orgId]);
  const members = useMemo(() => {
    const ids = new Set(((db.memberships ?? []) as any[])
      .filter((m) => m.orgId === scope.orgId && m.status === 'active').map((m) => m.userId));
    return ((db.users ?? []) as any[]).filter((u) => ids.has(u.id));
  }, [db.memberships, db.users, scope.orgId]);

  const [name, setName] = useState('');
  const [color, setColor] = useState('#3498db');

  const addCat = () => {
    const n = name.trim();
    if (n.length < 2) return;
    if (cats.some((c) => c.name === n)) { toast('دسته‌ای با این نام هست.', 'error'); return; }
    commit((d) => {
      d.ticketCategories = [...(d.ticketCategories ?? []), { id: `tc${Date.now()}`, name: n, orgId: isSuper ? null : scope.orgId, colorHex: color, isActive: true }];
    });
    setName('');
    toast('دسته افزوده شد.', 'success');
  };
  const toggleCat = (id: string) => commit((d) => {
    const c = (d.ticketCategories ?? []).find((x: Cat) => x.id === id);
    if (c) c.isActive = c.isActive === false;
  });
  const setAccess = (userId: string, patch: Partial<TicketAccess>) => commit((d) => {
    const u = (d.users ?? []).find((x: any) => x.id === userId);
    if (!u) return;
    u.ticket = { enabled: false, roleId: null, categoryIds: [], ...(u.ticket ?? {}), ...patch };
  });

  return (
    <div className="grid gap-3">
      <Note tone="info">
        <T>نسخهٔ محلی: تنظیمات روی همین دستگاه ذخیره می‌شود. با اتصال به سرور، نقش‌ها از عضویت سازمانی سرور خوانده می‌شوند.</T>
      </Note>

      <Card>
        <SectionTitle icon="layers" title="دسته‌بندی‌های تیکت" sub="سراسری (پلتفرم) و سازمانی" />
        {canManage && (
          <div className="flex gap-2 items-end flex-wrap mb-2">
            <Field label="نام دستهٔ تازه"><Input value={name} onChange={(e: any) => setName(e.target.value)} maxLength={60} placeholder={t('مثلاً درخواست خرید')} /></Field>
            <Field label="رنگ"><input type="color" value={color} onChange={(e) => setColor(e.target.value)} aria-label={t('رنگ')} style={{ width: 44, height: 38, border: 'none', background: 'none' }} /></Field>
            <Button icon="plus" variant="primary" disabled={name.trim().length < 2} onClick={addCat}><T>افزودن</T></Button>
          </div>
        )}
        <Table head={['نام', 'دامنه', 'تیکت‌ها', 'فعال']} empty={<Empty icon="layers" title="دسته‌ای نیست" />}>
          {cats.map((c) => (
            <tr key={c.id}>
              <td><span className="inline-flex items-center gap-2"><span style={{ width: 10, height: 10, borderRadius: 99, background: c.colorHex ?? '#64748b' }} />{c.name}</span></td>
              <td><Badge tone={c.orgId ? 'accent' : 'default'}>{c.orgId ? t('سازمانی') : t('سراسری')}</Badge></td>
              <td className="num">{toFaDigits(((db.tickets ?? []) as any[]).filter((x) => x.categoryId === c.id).length)}</td>
              <td><Switch checked={c.isActive !== false} onChange={() => { if (canManage && (isSuper || c.orgId)) toggleCat(c.id); }} ariaLabel={c.name} /></td>
            </tr>
          ))}
        </Table>
      </Card>

      <Card>
        <SectionTitle icon="shield" title="نقش‌های پاسخگو" sub="هر نقش چه کاری با تیکت می‌تواند بکند" />
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(240px, 100%), 1fr))' }}>
          {roles.map((r) => (
            <div key={r.id} className="glass-sm p-3 grid gap-1">
              <div className="font-semibold">{r.name}</div>
              <div className="flex gap-1 flex-wrap">
                {Object.entries(r.perms ?? {}).filter(([, v]) => v).map(([k]) => <Badge key={k} tone="success">{t(PERM_FA[k] ?? k)}</Badge>)}
              </div>
            </div>
          ))}
        </div>
      </Card>

      <Card>
        <SectionTitle icon="users" title="دسترسی تیکت اعضا" sub="فعال‌بودن، نقش پاسخگو و دسته‌های قابل رسیدگی" />
        {members.length === 0 ? <Empty icon="users" title="عضوی نیست" /> : (
          <div className="grid gap-2">
            {members.map((u) => {
              const a: TicketAccess = { enabled: false, roleId: null, categoryIds: [], ...(u.ticket ?? {}) };
              return (
                <div key={u.id} className="glass-sm p-3 grid gap-2">
                  <div className="flex items-center justify-between gap-2 flex-wrap">
                    <span className="font-semibold">{u.name ?? u.fullName ?? u.email}</span>
                    <Switch checked={a.enabled} onChange={(v: boolean) => { if (canManage) setAccess(u.id, { enabled: v }); }} label={t('تیکت فعال')} />
                  </div>
                  {a.enabled && (
                    <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(220px, 100%), 1fr))' }}>
                      <Field label="نقش پاسخگو">
                        <select className="select" value={a.roleId ?? ''} disabled={!canManage}
                          onChange={(e) => setAccess(u.id, { roleId: e.target.value || null })}>
                          <option value="">{t('فقط ثبت تیکت (بدون نقش)')}</option>
                          {roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
                        </select>
                      </Field>
                      <Field label="دسته‌های قابل رسیدگی">
                        <div className="flex gap-1 flex-wrap">
                          {cats.map((c) => {
                            const on = a.categoryIds.includes(c.id);
                            return (
                              <button key={c.id} type="button" disabled={!canManage} aria-pressed={on}
                                className={`btn btn-sm ${on ? 'btn-primary' : 'btn-ghost'}`}
                                onClick={() => setAccess(u.id, { categoryIds: on ? a.categoryIds.filter((x) => x !== c.id) : [...a.categoryIds, c.id] })}>
                                {c.name}
                              </button>
                            );
                          })}
                        </div>
                      </Field>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </Card>
    </div>
  );
}
