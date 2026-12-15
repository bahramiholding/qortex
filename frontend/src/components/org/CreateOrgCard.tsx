'use client';
/* ساخت سازمان برای کاربرِ تازه‌ثبت‌نام‌شده (حالت api).

   پیش از این در حالت api هیچ صفحه‌ای سازمان نمی‌ساخت: کاربر پس از ثبت‌نام با نقش «ناظر» و بی‌سازمان
   می‌ماند و درخواست خرید لایسنس (که مدیر سازمان می‌خواهد) ۴۰۳ می‌گرفت — یعنی مسیر «سایت ← ثبت‌نام
   ← خرید اشتراک» بسته بود. سرور: POST /organizations (سازمان + عضویت مدیر + لاگ ممیزی). */
import { useState } from 'react';
import { Button, Card, Field, Input, Note } from '@/components/ui';
import { T } from '@/components/ui/T';
import { api, ApiError } from '@/lib/api/client';
import { authMode, refreshCurrentUser } from '@/lib/api/auth-service';
import { buildSession } from '@/lib/auth';
import { useAppStore } from '@/lib/store/app-store';

const slugify = (s: string) => s.trim().toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 60);

export function CreateOrgCard() {
  const setSession = useAppStore((s) => s.setSession);
  const toast = useAppStore((s) => s.toast);
  const commit = useAppStore((s) => s.commit);
  const session = useAppStore((s) => s.session);
  const [name, setName] = useState('');
  const [slug, setSlug] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setError('');
    const s = slug || slugify(name);
    if (name.trim().length < 2) return setError('نام سازمان را کامل بنویسید.');
    if (!/^[a-z0-9-]{2,100}$/.test(s)) return setError('شناسهٔ لاتین فقط حروف کوچک انگلیسی، رقم و خط تیره است (مثلاً sabz-co).');
    setBusy(true);
    try {
      if (authMode === 'mock') {
        /* حالت نمایشی: همان کاری که POST /organizations می‌کند — سازمان + عضویت مدیر + ارتقای نقش حساب */
        const st = useAppStore.getState();
        if ((st.db.orgs ?? []).some((o: any) => o.slug === s)) { setError('این شناسهٔ لاتین قبلاً گرفته شده است.'); return; }
        const me = (st.db.users ?? []).find((u: any) => u.id === (session?.localUserId ?? session?.userId));
        if (!me) { setError('نشست معتبر نیست؛ دوباره وارد شوید.'); return; }
        const orgId = `o${Date.now()}`;
        commit((d) => {
          d.orgs = [...(d.orgs ?? []), { id: orgId, name: name.trim(), slug: s, type: 'org', parent: null, plan: 'پایه', usersCount: 1 }];
          d.memberships = [...(d.memberships ?? []), {
            id: `mb${Date.now()}`, userId: me.id, orgId, orgRole: 'org_admin', status: 'active', joinedAtISO: new Date().toISOString().slice(0, 10),
          }];
          d.users = (d.users ?? []).map((u: any) => (u.id === me.id ? { ...u, orgId, role: 'org_admin' } : u));
        });
        const db2 = useAppStore.getState().db;
        const user = (db2.users ?? []).find((u: any) => u.id === me.id);
        setSession(buildSession(user, db2.memberships ?? [], db2.sessionMinutes ?? 60, Date.now(), db2.users ?? []));
        toast('سازمان ساخته شد — حالا می‌توانید لایسنس بخرید و اعضا را دعوت کنید.', 'success');
        return;
      }
      await api.post('/organizations', { name: name.trim(), slug: s });
      const me = await refreshCurrentUser();
      if (me) setSession(buildSession(me, [], 60, Date.now(), []));
      toast('سازمان ساخته شد — حالا می‌توانید لایسنس بخرید و اعضا را دعوت کنید.', 'success');
    } catch (err) {
      setError((err as ApiError).message);
    } finally { setBusy(false); }
  };

  return (
    <Card className="animate-in">
      <h2 className="text-lg font-extrabold mb-1"><T>ساخت سازمان</T></h2>
      <p className="text-sm text-muted mb-3">
        <T>برای ثبت طرح، خرید لایسنس و دعوت همکاران ابتدا سازمان خود را بسازید. اگر لینک دعوت دارید، آن را در کارت «پیوستن به سازمان با لینک دعوت» بچسبانید.</T>
      </p>
      {error && <div className="mb-2"><Note tone="danger">{error}</Note></div>}
      <form onSubmit={submit} className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
        <Field label="نام سازمان"><Input value={name} onChange={(e) => { setName(e.target.value); if (!slug) setError(''); }} required maxLength={200} /></Field>
        <Field label="شناسهٔ لاتین" hint="حروف کوچک انگلیسی، رقم و خط تیره">
          <Input value={slug} placeholder={slugify(name) || 'my-company'} onChange={(e) => setSlug(e.target.value.toLowerCase())} ltr maxLength={100} />
        </Field>
        <div className="flex items-end"><Button type="submit" variant="primary" icon="building" loading={busy} className="w-full"><T>ساخت سازمان</T></Button></div>
      </form>
    </Card>
  );
}
