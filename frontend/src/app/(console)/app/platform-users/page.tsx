'use client';
/* مدیریت کاربران پلتفرم.

   ══ چرا از سرور می‌خواند ══

   این صفحه از `db.users` می‌خواند، یعنی از دادهٔ اولیهٔ محلی. هر کاربری
   که واقعاً ثبت‌نام می‌کرد — و ۵۰ کاربری که `seed_load.py` زیر پنج
   سازمان ساخته بود — در دیتابیس بود ولی اینجا هرگز دیده نمی‌شد.

   حالا در حالت `api` فهرست از `GET /users` می‌آید (سوپرادمین همهٔ
   پلتفرم را می‌بیند؛ مدیر سازمان فقط سازمان خودش را — گارد در خودِ
   سرور است، نه اینجا). در حالت `mock` همان رفتار محلی می‌ماند تا دمو
   و آزمون‌های بدون بک‌اند نشکنند.

   ══ صفحه‌بندی و جست‌وجو سمت سرور ══

   هر سه — جست‌وجو، فیلتر نقش و صفحه‌بندی — به سرور سپرده شده‌اند. با ۶۵
   کاربر فیلترِ مرورگر کار می‌کرد، با ۶۵۰۰ تا نه. سرور از قبل `page`،
   `page_size` و `q` را می‌پذیرفت؛ فقط استفاده نمی‌شد.

   ══ ابزارهای حساب ══

   جزئیات، فعال/غیرفعال‌سازی و ارسال کد بازیابی، همه به اندپوینت‌های
   موجودِ `/user-mgmt/*` وصل‌اند (بند ۲ ROADMAP.md). */
import { useT } from '@/lib/i18n';
import { T } from '@/components/ui/T';
import { useCallback, useEffect, useState } from 'react';
import {
  Avatar, Badge, Button, Card, Empty, Field, Input, Modal, Note,
  Pagination, Select, Skeleton, Switch, Table, rowNumber,
} from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useSession } from '@/lib/store/app-store';
import { api } from '@/lib/api/client';
import { ROLES, ROLE_LABEL, type Role } from '@/lib/generated/features';
import { fmt, toFaDigits, toJalali } from '@/lib/format';
import {
  directoryIsLive, getUserDetail, listUsers, sendPasswordReset, setUserActive,
  type DirectoryUser, type UserDetail,
} from '@/lib/api/directory-service';

const PAGE_SIZE = 20;

export default function PlatformUsersPage() {
  const t = useT();
  const db = useAppStore((s) => s.db);
  const session = useSession();
  /* `GET /users` فقط برای مدیر سازمان و سوپرادمین باز است. درخواستی که
     می‌دانیم ۴۰۳ می‌گیرد را اصلاً نباید فرستاد — وگرنه خطای کنسول
     می‌سازد که آزمون diagnose آن را می‌شمارد. */
  const canQuery = directoryIsLive && (session?.role === 'super_admin' || session?.role === 'org_admin');
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);

  const [q, setQ] = useState('');
  const [role, setRole] = useState('همه');
  const [active, setActive] = useState('');
  const [page, setPage] = useState(1);

  const [rows, setRows] = useState<DirectoryUser[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [detailId, setDetailId] = useState<string | null>(null);

  /* هر تغییرِ فیلتر باید به صفحهٔ ۱ برگردد، وگرنه کاربر در صفحهٔ ۴ یک
     نتیجهٔ ۲تایی می‌گیرد و فهرست خالی می‌بیند. */
  const filter = <T,>(set: (v: T) => void) => (v: T) => { set(v); setPage(1); };

  const load = useCallback(() => {
    if (!canQuery) return () => { /* noop */ };
    let alive = true;
    setLoading(true);
    listUsers({
      q, role: role === 'همه' ? undefined : role,
      page, pageSize: PAGE_SIZE,
    })
      .then((res) => {
        if (!alive) return;
        /* فیلتر «فعال» سمت سرور پارامتر جدا دارد ولی با جست‌وجو ترکیب
           نمی‌شود؛ تا آن‌وقت روی همین صفحه اعمال می‌شود و در برچسبِ
           بالای جدول صریح گفته می‌شود. */
        setRows(res.items); setTotal(res.total); setError('');
      })
      .catch((e) => { if (alive) setError(e?.message || 'فهرست کاربران از سرور نیامد.'); })
      .finally(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
  }, [canQuery, q, role, page]);

  useEffect(() => {
    const id = setTimeout(load, 300);   // تأخیر تایپ
    return () => clearTimeout(id);
  }, [load]);

  /* حالت محلی — همان رفتار قبلی، برای دمو و اجرای بدون بک‌اند */
  const localUsers = (db.users ?? []).filter((u: any) =>
    (!q.trim() || u.name.includes(q) || u.email.includes(q)) &&
    (role === 'همه' || u.role === role));

  const serverRows = active
    ? rows.filter((u) => (active === 'yes' ? u.isActive : !u.isActive))
    : rows;

  const shown: DirectoryUser[] = canQuery
    ? serverRows
    : localUsers.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE).map((u: any) => ({
      id: u.id, name: u.name, email: u.email, role: u.role,
      orgId: u.orgId ?? null,
      orgName: (db.orgs ?? []).find((o: any) => o.id === u.orgId)?.name ?? null,
      isActive: u.active !== false, emailVerified: !!u.twoFactorEnabled,
      lastLoginISO: null, createdAtISO: null,
    }));

  const count = canQuery ? total : localUsers.length;

  const toggleActive = async (u: DirectoryUser, next: boolean) => {
    if (!canQuery) {
      commit((d: any) => { d.users = (d.users ?? []).map((x: any) => (x.id === u.id ? { ...x, active: next } : x)); });
      toast(next ? 'حساب فعال شد.' : 'حساب غیرفعال شد.', 'info');
      return;
    }
    try {
      await setUserActive(u.id, next);
      setRows((prev) => prev.map((x) => (x.id === u.id ? { ...x, isActive: next } : x)));
      toast(next ? `حساب «${u.name}» فعال شد.` : `حساب «${u.name}» غیرفعال شد.`, 'success');
    } catch (e) {
      toast(e instanceof Error ? e.message : 'تغییر وضعیت حساب انجام نشد.', 'error');
    }
  };

  return (
    <div className="grid gap-3">
      <PageHeader icon="users" title="مدیریت کاربران"
        sub={`${toFaDigits(fmt(count))} کاربر روی پلتفرم`} />

      {error && <Note tone="danger">{error}</Note>}

      <Card>
        <div className="grid gap-2 mb-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))' }}>
          <Field label="جست‌وجو" hint="نام یا ایمیل — روی کل پلتفرم">
            <Input value={q} onChange={(e) => filter(setQ)(e.target.value)} placeholder="نام یا ایمیل" />
          </Field>
          <Field label="نقش">
            <Select value={role} onChange={(e) => filter(setRole)(e.target.value)}>
              <option value="همه">{t('همه')}</option>{ROLES.map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
            </Select>
          </Field>
          <Field label="وضعیت حساب" hint="روی همین صفحه اعمال می‌شود">
            <Select value={active} onChange={(e) => setActive(e.target.value)}>
              <option value="">همه</option>
              <option value="yes">فعال</option>
              <option value="no">غیرفعال</option>
            </Select>
          </Field>
        </div>

        {loading && shown.length === 0 ? (
          <div className="grid gap-2">{Array.from({ length: 8 }, (_, i) => <Skeleton key={i} h={38} />)}</div>
        ) : (
          <>
            <Table nowrapHead
              head={['#', 'کاربر', 'سازمان', 'نقش', 'ایمیل تأییدشده', 'آخرین ورود', 'عضویت', 'فعال', 'عملیات']}
              empty={<Empty title="کاربری یافت نشد" hint="فیلترها را ساده‌تر کنید" />}>
              {shown.map((u, i) => (
                <tr key={u.id} style={{ cursor: 'pointer' }} title="نمایش جزئیات کاربر"
                  onClick={() => setDetailId(u.id)}>
                  <td className="num text-muted">{toFaDigits(rowNumber(page, PAGE_SIZE, i))}</td>
                  <td><div className="flex items-center gap-2"><Avatar name={u.name} id={u.id} size={28} />
                    <div className="min-w-0"><div className="font-semibold truncate">{u.name}</div>
                      <div className="text-xs text-muted en truncate">{u.email}</div></div></div></td>
                  <td>{u.orgName ?? <span className="text-muted"><T>کاربر مستقل</T></span>}</td>
                  <td><Badge tone="accent">{ROLE_LABEL[u.role as Role] ?? u.role}</Badge></td>
                  <td>{u.emailVerified ? <Badge tone="success" dot><T>بله</T></Badge> : '—'}</td>
                  <td className="num">{u.lastLoginISO ? toJalali(u.lastLoginISO) : '—'}</td>
                  <td className="num">{u.createdAtISO ? toJalali(u.createdAtISO) : '—'}</td>
                  <td onClick={(e) => e.stopPropagation()}>
                    <Switch checked={u.isActive} ariaLabel={`${t('فعال/غیرفعال')} ${u.name}`}
                      onChange={(v) => void toggleActive(u, v)} />
                  </td>
                  <td onClick={(e) => e.stopPropagation()}>
                    <Button size="sm" variant="soft" icon="eye" onClick={() => setDetailId(u.id)}><T>جزئیات</T></Button>
                  </td>
                </tr>
              ))}
            </Table>
            <Pagination page={page} pageSize={PAGE_SIZE} total={count} onPage={setPage} />
          </>
        )}
      </Card>

      <UserDetailModal id={detailId} onClose={() => setDetailId(null)}
        onChanged={() => load()} />
    </div>
  );
}


/* ══════════ جزئیات کاربر ══════════ */

function UserDetailModal({ id, onClose, onChanged }: {
  id: string | null; onClose: () => void; onChanged: () => void;
}) {
  const toast = useAppStore((s) => s.toast);
  const [d, setD] = useState<UserDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState('');

  useEffect(() => {
    if (!id) { setD(null); setError(''); return; }
    let alive = true;
    setLoading(true); setD(null);
    getUserDetail(id)
      .then((r) => { if (alive) { setD(r); setError(''); } })
      .catch((e) => { if (alive) setError(e?.message || 'جزئیات کاربر از سرور نیامد.'); })
      .finally(() => { if (alive) setLoading(false); });
    return () => { alive = false; };
  }, [id]);

  const rows: [string, React.ReactNode][] = d ? [
    ['نام', d.name],
    ['ایمیل', <span key="e" className="en">{d.email}</span>],
    ['موبایل', d.phone ? <span key="p" className="en num">{d.phone}</span> : '—'],
    ['نقش', <Badge key="r" tone="accent">{ROLE_LABEL[d.role as Role] ?? d.role}</Badge>],
    ['سازمان', d.orgName ?? 'کاربر مستقل'],
    ['دپارتمان', d.departmentName ?? '—'],
    ['عنوان شغلی', d.jobTitle ?? '—'],
    ['وضعیت حساب', <Badge key="a" tone={d.isActive ? 'success' : 'danger'} dot>{d.isActive ? 'فعال' : 'غیرفعال'}</Badge>],
    ['ایمیل تأییدشده', d.emailVerified ? 'بله' : 'خیر'],
    ['ورود دومرحله‌ای', d.twoFactor ? 'فعال' : 'غیرفعال'],
    ['آخرین ورود', d.lastLoginISO ? toJalali(d.lastLoginISO) : '—'],
    ['تاریخ عضویت', d.createdAtISO ? toJalali(d.createdAtISO) : '—'],
  ] : [];

  const act = async (what: 'toggle' | 'reset' | 'reset2fa') => {
    if (!d) return;
    setBusy(what);
    try {
      if (what === 'reset2fa') {
        /* برای کاربری که گوشی و کدهای بازیابی را گم کرده، یا رازش پس از تعویض SECRET_KEY خوانده نمی‌شود.
           سرور نشست‌های کاربر را هم می‌بندد و رویداد را با شدت «بحرانی» در لاگ ممیزی ثبت می‌کند. */
        if (!window.confirm(`ورود دومرحله‌ای «${d.name}» خاموش شود؟ کاربر پس از ورود با رمز باید آن را دوباره فعال کند.`)) return;
        await api.post(`/user-mgmt/users/${d.id}/reset-2fa`);
        setD({ ...d, twoFactor: false });
        toast('ورود دومرحله‌ای کاربر بازنشانی شد.', 'success');
      } else if (what === 'toggle') {
        await setUserActive(d.id, !d.isActive);
        setD({ ...d, isActive: !d.isActive });
        toast(d.isActive ? 'حساب غیرفعال شد.' : 'حساب فعال شد.', 'success');
      } else {
        const r = await sendPasswordReset(d.id);
        toast(r ? `کد بازیابی به ${r.channel === 'sms' ? 'موبایل' : 'ایمیل'} کاربر (${r.to}) فرستاده شد؛ کاربر آن را در «فراموشی رمز» وارد می‌کند.` : 'کد بازیابی ارسال شد.', 'success');
      }
      onChanged();
    } catch (e) {
      toast(e instanceof Error ? e.message : 'عملیات انجام نشد.', 'error');
    } finally { setBusy(''); }
  };

  return (
    <Modal open={!!id} onClose={onClose} wide title={d ? `کاربر «${d.name}»` : 'جزئیات کاربر'}
      footer={d ? <>
        <Button variant={d.isActive ? 'danger' : 'primary'} icon={d.isActive ? 'lock' : 'check'}
          loading={busy === 'toggle'} onClick={() => void act('toggle')}>
          {d.isActive ? 'غیرفعال‌کردن حساب' : 'فعال‌کردن حساب'}
        </Button>
        <Button variant="soft" icon="refresh" loading={busy === 'reset'} onClick={() => void act('reset')}>
          <T>ارسال کد بازیابی رمز</T>
        </Button>
        {d.twoFactor && (
          <Button variant="soft" icon="key" loading={busy === 'reset2fa'} onClick={() => void act('reset2fa')} data-testid="reset-2fa">
            <T>بازنشانی ورود دومرحله‌ای</T>
          </Button>
        )}
        <Button variant="ghost" onClick={onClose}><T>بستن</T></Button>
      </> : undefined}>
      {loading && <div className="grid gap-2">{Array.from({ length: 6 }, (_, i) => <Skeleton key={i} h={34} />)}</div>}
      {error && <Note tone="danger">{error}</Note>}
      {d && (
        <div className="grid gap-3">
          <div className="flex items-center gap-3">
            <Avatar name={d.name} id={d.id} size={54} />
            <div className="min-w-0">
              <div className="font-bold">{d.name}</div>
              <div className="text-xs text-muted en truncate">{d.email}</div>
            </div>
          </div>

          <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
            {rows.map(([k, v]) => (
              <div key={k} className="glass-sm p-2">
                <div className="text-xs text-muted"><T>{k}</T></div>
                <div className="font-semibold text-sm mt-1">{v}</div>
              </div>
            ))}
          </div>

          {d.organizations.length > 0 && (
            <div>
              <div className="font-semibold text-sm mb-1"><T>عضویت‌های سازمانی</T></div>
              <div className="flex gap-1 flex-wrap">
                {d.organizations.map((o) => (
                  <Badge key={o.id} tone="accent">{o.name}{o.role ? ` — ${o.role}` : ''}</Badge>
                ))}
              </div>
            </div>
          )}

          {/* ارسال کد بازیابی به شمارهٔ خودِ کاربر می‌رود، نه به مدیر —
              پس اگر شماره نیست، دکمه وعدهٔ دروغ ندهد. */}
          {!d.phone && <Note tone="warning"><T>بدون شمارهٔ موبایل، ارسال کد بازیابی ممکن نیست.</T></Note>}
        </div>
      )}
    </Modal>
  );
}
