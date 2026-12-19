'use client';
/* نقش‌ها و مجوزها — نقش سفارشی با ماتریس مجوز.
   v1.5: در حالت سرور روی /user-mgmt/permissions و /user-mgmt/roles (نقش‌های اختصاصی سازمان + نقش‌های
   پلتفرمی؛ نقش سیستمی قابل ویرایش/حذف نیست؛ حذف نقش، انتسابش به کاربران را هم باطل می‌کند). در حالت
   نمایشی همان دادهٔ محلی. ویرایش نقش (نام ثابت، توضیح و مجوزها) هم اضافه شد. */
import { T } from '@/components/ui/T';
import { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Card, Empty, Field, Icon, Input, Modal, Table } from '@/components/ui';
import { SectionTitle } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore } from '@/lib/store/app-store';
import { toFaDigits } from '@/lib/format';
import { DATA_MODE, api } from '@/lib/api/client';

interface Perm { code: string; label: string; category?: string }
interface Role { id: string; name: string; description?: string | null; permissions: string[]; isSystem?: boolean; platform?: boolean }

const live = DATA_MODE === 'api';

export default function RolesPage() {
  const db = useAppStore((s) => s.db);
  const session = useAppStore((s) => s.session);
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);
  const [edit, setEdit] = useState<Role | null>(null);
  const [srvPerms, setSrvPerms] = useState<Perm[]>([]);
  const [srvRoles, setSrvRoles] = useState<Role[]>([]);
  const [busy, setBusy] = useState(false);
  const isSuper = session?.role === 'super_admin';
  const orgId = isSuper ? null : (session?.orgId ?? null);

  const reload = useCallback(async () => {
    if (!live) return;
    try {
      const [p, r] = await Promise.all([
        api.get<any[]>('/user-mgmt/permissions'),
        api.get<any[]>('/user-mgmt/roles', orgId ? { org_id: orgId } : undefined),
      ]);
      setSrvPerms(p.map((x) => ({ code: x.code, label: x.name_fa ?? x.code, category: x.category })));
      setSrvRoles(r.map((x) => ({ id: String(x.id), name: x.name, description: x.description, permissions: x.permission_codes ?? [],
        isSystem: !!x.is_system, platform: x.org_id == null })));
    } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
  }, [orgId, toast]);
  useEffect(() => { void reload(); }, [reload]);

  const catalog: Perm[] = live ? srvPerms : (db.permissionCatalog ?? []).map((c: any) => ({ code: c.code, label: c.label ?? c.code }));
  const roles: Role[] = live ? srvRoles : (db.customRoles ?? []).map((r: any) => ({ id: r.id, name: r.name, permissions: r.permissions ?? [] }));
  const label = (p: string) => catalog.find((c) => c.code === p)?.label ?? p;
  const editable = (r: Role) => !r.isSystem && (!r.platform || isSuper);

  const save = async () => {
    if (!edit || !edit.name.trim()) return;
    setBusy(true);
    try {
      const isNew = !edit.id;
      if (live) {
        if (isNew) await api.post('/user-mgmt/roles', { org_id: orgId, name: edit.name.trim(), description: edit.description || null, permission_codes: edit.permissions });
        else await api.patch(`/user-mgmt/roles/${edit.id}`, { description: edit.description || null, permission_codes: edit.permissions });
        await reload();
      } else {
        commit((d) => {
          const rest = (d.customRoles ?? []).filter((x: any) => x.id !== edit.id);
          d.customRoles = [...rest, { id: edit.id || `cr${Date.now()}`, name: edit.name.trim(), permissions: edit.permissions }];
        });
      }
      setEdit(null); toast(isNew ? 'نقش ساخته شد.' : 'نقش به‌روز شد.', 'success');
    } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
    finally { setBusy(false); }
  };

  const remove = async (r: Role) => {
    if (!window.confirm(`نقش «${r.name}» حذف شود؟ انتساب آن به کاربران هم باطل می‌شود.`)) return;
    try {
      if (live) { await api.del(`/user-mgmt/roles/${r.id}`); await reload(); }
      else commit((d) => { d.customRoles = (d.customRoles ?? []).filter((x: any) => x.id !== r.id); });
      toast('نقش حذف شد.', 'info');
    } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
  };

  return (
    <div className="grid gap-3">
      <PageHeader icon="lock" title="نقش‌ها و مجوزها" sub="تعریف نقش سفارشی با ماتریس مجوز"
        action={<Button variant="primary" icon="plus" onClick={() => setEdit({ id: '', name: '', description: '', permissions: [] })}><T>نقش جدید</T></Button>} />

      <Card>
        <Table nowrapHead head={['نام نقش', 'نوع', 'تعداد مجوز', 'مجوزها', '']} empty={<Empty icon="lock" title="نقش سفارشی تعریف نشده" />}>
          {roles.map((r) => (
            <tr key={r.id}>
              <td className="font-semibold">{r.name}{r.description ? <div className="text-xs text-muted">{r.description}</div> : null}</td>
              <td>{r.isSystem ? <Badge><T>سیستمی</T></Badge> : r.platform ? <Badge tone="accent"><T>پلتفرمی</T></Badge> : <Badge tone="success"><T>سازمانی</T></Badge>}</td>
              <td className="num">{toFaDigits(r.permissions.length)}</td>
              <td><div className="flex gap-1 flex-wrap">{r.permissions.slice(0, 4).map((p) => <span key={p} className="badge">{label(p)}</span>)}
                {r.permissions.length > 4 && <span className="badge">+{toFaDigits(r.permissions.length - 4)}</span>}</div></td>
              <td>
                {editable(r) && <div className="flex gap-1">
                  <Button size="sm" variant="soft" icon="edit" onClick={() => setEdit({ ...r, permissions: [...r.permissions] })}><T>ویرایش</T></Button>
                  <Button size="sm" variant="danger" icon="trash" onClick={() => remove(r)}><T>حذف</T></Button>
                </div>}
              </td>
            </tr>
          ))}
        </Table>
      </Card>

      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? 'ویرایش نقش' : 'نقش سفارشی جدید'} wide
        footer={<>
          <Button variant="primary" icon="save" loading={busy} disabled={!edit?.name.trim()} onClick={save}><T>ذخیره</T></Button>
          <Button variant="ghost" onClick={() => setEdit(null)}><T>انصراف</T></Button>
        </>}>
        {edit && <>
          <Field label="نام نقش" hint={edit.id && live ? 'نام نقشِ ساخته‌شده ثابت است' : undefined}>
            <Input value={edit.name} disabled={!!edit.id && live} onChange={(e) => setEdit({ ...edit, name: e.target.value })} placeholder="مثلاً کارشناس ارشد مالی" autoFocus />
          </Field>
          {live && <Field label="توضیح"><Input value={edit.description ?? ''} onChange={(e) => setEdit({ ...edit, description: e.target.value })} /></Field>}
          <SectionTitle icon="check" title="مجوزها" />
          <div className="grid gap-1" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(200px, 100%), 1fr))' }}>
            {/* شناسهٔ مجوز «code» است نه «key» (گزارش «نقش‌ها تکی انتخاب نمی‌شوند») */}
            {catalog.map((c) => {
              const on = edit.permissions.includes(c.code);
              return (
                <button key={c.code} type="button" aria-pressed={on}
                  className="glass-sm p-2 flex items-center gap-2 text-start"
                  style={on ? { borderColor: 'rgb(var(--accent))', borderWidth: 2 } : undefined}
                  onClick={() => setEdit({ ...edit, permissions: on ? edit.permissions.filter((x) => x !== c.code) : [...edit.permissions, c.code] })}>
                  <Icon name={on ? 'check' : 'plus'} size={15} className={on ? 'text-[rgb(var(--success))]' : 'text-muted'} />
                  <span className="text-sm">{c.label}</span>
                </button>
              );
            })}
          </div>
        </>}
      </Modal>
    </div>
  );
}
