'use client';
/* استقرار و دامنه — پورت کامل از دمو (`pageTenancy`).

   ══ چه چیزی کم بود ══

   صفحه فقط جدولی خواندنی از مستأجرها بود. نسبت به دمو این‌ها نبودند:
   ساخت و ویرایش مستأجر، اعتبارسنجی نام یکتا (نام‌های رزرو، تکراری،
   شکل غلط)، پیش‌نمایش زندهٔ نشانی، تعلیق و رفع تعلیق، صدور کلید
   لایسنس برای نسخهٔ روی سرور مشتری، تنظیم دامنهٔ پلتفرم، کارت‌های
   آماری، و راهنمای زیرساخت (DNS، SSL، تشخیص مستأجر، کلید آفلاین).

   منطقش در `lib/tenancy.ts` است نه اینجا — تا بدون مرورگر آزمون شود. */
import { T } from '@/components/ui/T';
import { useEffect, useMemo, useState } from 'react';
import {
  Badge, Button, Card, Empty, Field, Input, Modal, Note, SectionTitle,
  Select, StatCard, Table,
} from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore } from '@/lib/store/app-store';
import { directoryIsLive, listOrgs } from '@/lib/api/directory-service';
import { orgIdCandidates } from '@/lib/selectors';
import { TENANT_MODES, DEPLOY_MODES } from '@/lib/generated/constants';
import { fmt, toFaDigits, toJalali } from '@/lib/format';
import {
  licenseForTenant, slugIssues, tenantForOrg, tenantHealth, tenantUrl,
  type DeployMode, type Tenant, type TenantMode,
} from '@/lib/tenancy';

const MODES = TENANT_MODES as Record<string, { label: string; hint?: string }>;
const DEPLOYS = DEPLOY_MODES as Record<string, { label: string; hint?: string }>;

const emptyTenant = (orgId: string): Tenant => ({
  id: '', orgId, slug: '', mode: 'subdomain', customDomain: '',
  deployment: 'saas', dataResidency: 'shared', status: 'active',
});

export default function TenancyPage() {
  const db = useAppStore((s) => s.db);
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);

  /* ⚠️ فهرست سازمان‌ها از **سرور** می‌آید، نه از دادهٔ محلی.

     گزارش مالک: «کلید هم فقط برای یکی از کاربران هست». علتش این بود
     که این صفحه `db.orgs` را می‌خواند — یعنی ۴ سازمانِ دادهٔ اولیه —
     در حالی که روی سرور ۶ سازمان واقعی هست. سازمان‌هایی که در
     `seed_load.py` ساخته شده بودند اصلاً در جدول نمی‌آمدند، پس نه
     مجوز می‌گرفتند نه دکمهٔ لغو داشتند. */
  const [liveOrgs, setLiveOrgs] = useState<{ id: string; name: string }[] | null>(null);
  useEffect(() => {
    if (!directoryIsLive) return;
    let alive = true;
    void listOrgs()
      .then((r) => { if (alive) setLiveOrgs(r.items.map((o) => ({ id: o.id, name: o.name }))); })
      .catch(() => { /* سرور نبود — به فهرست محلی برمی‌گردیم */ });
    return () => { alive = false; };
  }, []);

  const orgs = liveOrgs ?? db.orgs ?? [];
  const tenants: Tenant[] = db.tenants ?? [];
  const licenses = db.deploymentLicenses ?? [];
  const domain: string = db.platformDomain ?? 'qortex.ir';

  const [edit, setEdit] = useState<Tenant | null>(null);
  const [domainEdit, setDomainEdit] = useState<string | null>(null);
  const [keyFor, setKeyFor] = useState<Tenant | null>(null);

  /* مستأجرهای موجود با شناسهٔ محلی ثبت شده‌اند — پل هویت در
     `lib/selectors.ts`. بدون آن، هر سازمان «بدون آدرس» شمرده می‌شد
     حتی وقتی مستأجر داشت. */
  const tenantOf = (orgId: string) => {
    const ids = orgIdCandidates(orgId, orgs, db.orgs ?? []);
    return tenants.find((t) => ids.includes(t.orgId ?? '')) ?? null;
  };
  const orgName = (id?: string) => {
    const direct = orgs.find((o: any) => o.id === id)?.name;
    return direct ?? (db.orgs ?? []).find((o: any) => o.id === id)?.name ?? '—';
  };
  const orgsWithout = orgs.filter((o: any) => !tenantOf(o.id));

  const stats = useMemo(() => ({
    total: tenants.length,
    selfHosted: tenants.filter((t) => t.deployment === 'self_hosted').length,
    danger: tenants.filter((t) => tenantHealth(t, licenses).tone === 'danger').length,
    without: orgsWithout.length,
  }), [tenants, licenses, orgsWithout.length]);

  const save = (t: Tenant) => {
    const slug = String(t.slug ?? '').trim().toLowerCase();
    const issues = slugIssues(slug, tenants, t.id || undefined);
    if (issues.length) { toast(issues[0], 'error'); return; }
    if (t.mode === 'custom_domain' && !String(t.customDomain ?? '').trim()) {
      toast('برای دامنهٔ اختصاصی، نشانی دامنه را وارد کنید.', 'error'); return;
    }
    commit((d: any) => {
      const rec = { ...t, slug, customDomain: String(t.customDomain ?? '').trim() || null };
      d.tenants = t.id
        ? (d.tenants ?? []).map((x: Tenant) => (x.id === t.id ? rec : x))
        : [...(d.tenants ?? []), { ...rec, id: `tn${Date.now()}`, createdAtISO: new Date().toISOString().slice(0, 10) }];
    });
    setEdit(null);
    toast(t.id ? 'مستأجر به‌روز شد.' : `مستأجر «${slug}» ساخته شد.`, 'success');
  };

  return (
    <div className="grid gap-3">
      <PageHeader icon="building2" title="استقرار و دامنه"
        sub={`دامنهٔ پلتفرم: ${domain}`}
        action={
          <div className="flex gap-1 flex-wrap">
            <Button variant="soft" icon="settings" onClick={() => setDomainEdit(domain)}>
              <T>دامنهٔ پلتفرم</T></Button>
            <Button variant="primary" icon="plus" disabled={orgsWithout.length === 0}
              title={orgsWithout.length ? undefined : 'همهٔ سازمان‌ها آدرس دارند'}
              onClick={() => setEdit(emptyTenant(orgsWithout[0]?.id ?? ''))}>
              <T>ساخت مستأجر</T></Button>
          </div>
        } />

      <Note tone="info">
        <T>هر سازمانِ دارای لایسنس می‌تواند آدرس اختصاصی داشته باشد. ساب‌دامنه پیشنهاد پیش‌فرض است چون کوکی و نشست هر مشتری در مرز مرورگر ایزوله می‌شود؛ مسیر (path) ساده‌تر است ولی این ایزولاسیون را ندارد.</T>
      </Note>

      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
        <StatCard icon="building2" label="مستأجر فعال" value={toFaDigits(fmt(stats.total))} />
        <StatCard icon="cpu" label="روی سرور مشتری" value={toFaDigits(fmt(stats.selfHosted))} />
        <StatCard icon="alert" label="نیازمند رسیدگی" value={toFaDigits(fmt(stats.danger))}
          tone={stats.danger ? 'danger' : 'success'} />
        <StatCard icon="plus" label="سازمان بدون آدرس" value={toFaDigits(fmt(stats.without))} />
      </div>

      <Card>
        <SectionTitle icon="globe" title="مستأجرها" sub="هر ردیف یک سازمان با نشانی و نوع استقرار خودش" />
        <Table nowrapHead
          head={['سازمان', 'نشانی', 'حالت آدرس', 'نوع استقرار', 'تفکیک داده', 'وضعیت', 'ساخت', 'عملیات']}
          empty={<Empty icon="globe" title="هنوز مستأجری ساخته نشده"
            hint="با دکمهٔ «ساخت مستأجر» اولین آدرس اختصاصی را بسازید" />}>
          {tenants.map((t) => {
            const h = tenantHealth(t, licenses);
            const lic = licenseForTenant(licenses, t.id ?? '');
            return (
              <tr key={t.id}>
                <td className="font-semibold">{orgName(t.orgId)}</td>
                <td className="en text-xs" style={{ direction: 'ltr', maxWidth: 240, wordBreak: 'break-all' }}>
                  {tenantUrl(t, domain)}
                </td>
                <td className="text-sm">{MODES[t.mode ?? '']?.label ?? t.mode}</td>
                <td className="text-sm">
                  {DEPLOYS[t.deployment ?? '']?.label ?? t.deployment}
                  {t.deployment === 'self_hosted' && t.version && <Badge>{`v${t.version}`}</Badge>}
                </td>
                <td className="text-sm">{t.dataResidency === 'isolated' ? 'دیتابیس جدا' : 'مشترک با org_id'}</td>
                <td><Badge tone={h.tone} dot>{h.label}</Badge></td>
                <td className="num text-muted">{t.createdAtISO ? toJalali(t.createdAtISO) : '—'}</td>
                <td>
                  <div className="flex gap-1">
                    <Button size="sm" variant="soft" icon="edit" aria-label="ویرایش مستأجر"
                      onClick={() => setEdit({ ...t })} />
                    {t.deployment === 'self_hosted' && (
                      <Button size="sm" variant="soft" icon="key" onClick={() => setKeyFor(t)}>
                        {lic ? 'کلید' : 'صدور کلید'}
                      </Button>
                    )}
                    <Button size="sm" variant={t.status === 'suspended' ? 'soft' : 'danger'}
                      icon={t.status === 'suspended' ? 'check' : 'lock'}
                      aria-label={t.status === 'suspended' ? 'رفع تعلیق' : 'تعلیق مستأجر'}
                      onClick={() => {
                        const next = t.status === 'suspended' ? 'active' : 'suspended';
                        commit((d: any) => {
                          d.tenants = (d.tenants ?? []).map((x: Tenant) => (x.id === t.id ? { ...x, status: next } : x));
                        });
                        toast(next === 'suspended' ? 'مستأجر تعلیق شد.' : 'تعلیق برداشته شد.', 'info');
                      }} />
                  </div>
                </td>
              </tr>
            );
          })}
        </Table>
      </Card>

      {/* راهنمای زیرساخت — همان چهار بند دمو، با دامنهٔ واقعی */}
      <Card>
        <SectionTitle icon="cpu" title="راهنمای زیرساخت" sub="چه چیزی باید بیرون از برنامه تنظیم شود" />
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(280px, 100%), 1fr))' }}>
          <InfraCard n="۱" title="DNS">
            <T>رکورد</T> <span className="en">A</span> <T>برای</T> <span className="en">{`app.${domain}`}</span> <T>به IP سرور</T><br />
            <T>رکورد وایلدکارد</T> <span className="en">{`*.${domain}`}</span> <T>به همان IP — همین یک رکورد همهٔ ساب‌دامنه‌های مشتریان را پوشش می‌دهد</T><br />
            <T>برای دامنهٔ اختصاصی: مشتری</T> <span className="en">CNAME</span> <T>بزند به</T> <span className="en">{`app.${domain}`}</span>
          </InfraCard>
          <InfraCard n="۲" title="گواهی SSL">
            <T>یک گواهی wildcard برای</T> <span className="en">{`*.${domain}`}</span> <T>با اعتبارسنجی DNS-01</T><br />
            <T>برای دامنهٔ اختصاصی هر مشتری، صدور خودکار با ACME پس از تأیید CNAME</T>
          </InfraCard>
          <InfraCard n="۳" title="تشخیص مستأجر در بک‌اند">
            <T>یک middleware که به‌ترتیب بررسی می‌کند: دامنهٔ اختصاصی در هدر</T> <span className="en">Host</span>{' '}
            <T>سپس ساب‌دامنه، سپس اولین بخش مسیر</T> <span className="en">/t/{'{slug}'}</span><br />
            <T>نتیجه در</T> <span className="en">request.state.tenant</span>{' '}
            <T>می‌نشیند و همهٔ کوئری‌ها با</T> <span className="en">org_id</span> <T>فیلتر می‌شوند</T>
          </InfraCard>
          <InfraCard n="۴" title="نسخهٔ روی سرور مشتری">
            <T>کلید لایسنس امضاشده شامل سقف کاربر و طرح، تاریخ انقضا و اثرانگشت سرور</T><br />
            <T>heartbeat روزانه؛ در صورت قطع ارتباط، مهلت ارفاقی و سپس قفل نرم (فقط خواندنی)</T>
          </InfraCard>
        </div>
      </Card>

      <Note tone="warning">
        <T>پیش از تکیه بر ساب‌دامنه، بررسی کنید ثبت‌کنندهٔ دامنه برای DNS-01 چالش API دارد یا نه — گواهی wildcard فقط با DNS-01 صادر می‌شود و تغییر معماری بعداً گران است.</T>
      </Note>

      <TenantModal tenant={edit} orgs={orgs} tenants={tenants} domain={domain}
        onClose={() => setEdit(null)} onSave={save} />

      <Modal open={domainEdit !== null} onClose={() => setDomainEdit(null)} title="دامنهٔ پلتفرم"
        footer={<>
          <Button variant="primary" icon="check" disabled={!domainEdit?.trim()} onClick={() => {
            commit((d: any) => { d.platformDomain = (domainEdit ?? '').trim().toLowerCase(); });
            setDomainEdit(null); toast('دامنهٔ پلتفرم به‌روزرسانی شد.', 'success');
          }}><T>ذخیره</T></Button>
          <Button variant="soft" onClick={() => setDomainEdit(null)}><T>انصراف</T></Button>
        </>}>
        <Field label="دامنهٔ اصلی" hint="نشانی همهٔ مستأجرها از روی همین ساخته می‌شود">
          <Input ltr value={domainEdit ?? ''} onChange={(e) => setDomainEdit(e.target.value)} placeholder="qortex.ir" />
        </Field>
      </Modal>

      <Modal open={!!keyFor} onClose={() => setKeyFor(null)} title="کلید لایسنس نسخهٔ روی سرور مشتری"
        footer={<>
          <Button variant="primary" icon="key" onClick={() => {
            const raw = `qx-${Math.random().toString(36).slice(2, 10)}-${Math.random().toString(36).slice(2, 10)}`;
            const exp = new Date(); exp.setFullYear(exp.getFullYear() + 1);
            commit((d: any) => {
              const rest = (d.deploymentLicenses ?? []).filter((l: any) => l.tenantId !== keyFor?.id);
              d.deploymentLicenses = [...rest, {
                tenantId: keyFor?.id, keyPreview: `${raw.slice(0, 10)}••••`,
                expiresAtISO: exp.toISOString().slice(0, 10), revoked: false,
                issuedAtISO: new Date().toISOString().slice(0, 10),
              }];
            });
            setKeyFor(null); toast('کلید لایسنس صادر شد — اعتبار یک سال.', 'success');
          }}><T>صدور کلید تازه</T></Button>
          <Button variant="soft" onClick={() => setKeyFor(null)}><T>بستن</T></Button>
        </>}>
        {keyFor && (() => {
          const lic = licenseForTenant(licenses, keyFor.id ?? '');
          return (
            <div className="grid gap-2">
              <Note tone="info">
                <T>کلید امضاشده سقف کاربر و طرح، تاریخ انقضا و اثرانگشت سرور را در خود دارد. صدور کلید تازه، کلید قبلی را جایگزین می‌کند.</T>
              </Note>
              {lic ? (
                <div className="glass-sm p-2 grid gap-1 text-sm">
                  <div><b><T>کلید فعلی:</T></b> <span className="en num">{lic.keyPreview}</span></div>
                  <div><b><T>انقضا:</T></b> <span className="num">{lic.expiresAtISO ? toJalali(lic.expiresAtISO) : '—'}</span></div>
                  <div><b><T>وضعیت:</T></b> {lic.revoked ? 'باطل‌شده' : 'معتبر'}</div>
                </div>
              ) : <Note tone="warning"><T>برای این مستأجر هنوز کلیدی صادر نشده — تا صدور کلید، نسخهٔ روی سرور مشتری کار نمی‌کند.</T></Note>}
            </div>
          );
        })()}
      </Modal>
    </div>
  );
}


function InfraCard({ n, title, children }: { n: string; title: string; children: React.ReactNode }) {
  return (
    <div className="glass-sm p-3">
      <div className="font-semibold text-sm mb-2">{n}. <T>{title}</T></div>
      <div className="text-sm text-muted" style={{ lineHeight: 2 }}>{children}</div>
    </div>
  );
}


function TenantModal({ tenant, orgs, tenants, domain, onClose, onSave }: {
  tenant: Tenant | null; orgs: any[]; tenants: Tenant[]; domain: string;
  onClose: () => void; onSave: (t: Tenant) => void;
}) {
  const [draft, setDraft] = useState<Tenant | null>(null);
  const key = tenant?.id ?? tenant?.orgId ?? '';
  const cur = draft && (draft.id ?? draft.orgId ?? '') === key ? draft : tenant;
  const set = (p: Partial<Tenant>) => setDraft({ ...(cur as Tenant), ...p });
  const close = () => { setDraft(null); onClose(); };

  const isEdit = !!tenant?.id;
  /* در ویرایش، مستأجرِ قدیمی ممکن است با شناسهٔ محلی ثبت شده باشد و
     با هیچ سازمانِ سروری برابر نشود. آن‌وقت انتخابگر خالی می‌شد و
     نام سازمان ناپدید. اگر تطبیق نشد، همهٔ سازمان‌ها را نشان بده. */
  const exact = orgs.filter((o: any) => o.id === tenant?.orgId);
  const pickable = isEdit
    ? (exact.length ? exact : orgs)
    : orgs.filter((o: any) => !tenantForOrg(tenants, o.id));

  /* ایرادها زنده نشان داده می‌شوند — نه بعد از زدن «ذخیره». کاربر
     نباید برای فهمیدن اینکه «api» رزرو است، فرم را بفرستد. */
  const issues = cur ? slugIssues(cur.slug ?? '', tenants, cur.id || undefined) : [];

  return (
    <Modal open={!!tenant} onClose={close} title={isEdit ? 'ویرایش مستأجر' : 'ساخت مستأجر جدید'}
      footer={<>
        <Button variant="primary" icon="check" disabled={issues.length > 0}
          onClick={() => { onSave(cur as Tenant); setDraft(null); }}><T>ذخیره</T></Button>
        <Button variant="soft" onClick={close}><T>انصراف</T></Button>
      </>}>
      {cur && (
        <div className="grid gap-2">
          <Field label="سازمان">
            <Select value={cur.orgId ?? ''} disabled={isEdit}
              onChange={(e) => set({ orgId: e.target.value })}>
              {pickable.map((o: any) => <option key={o.id} value={o.id}>{o.name}</option>)}
            </Select>
          </Field>

          <Field label="نام یکتا (slug)" error={cur.slug ? issues[0] : undefined}
            hint={cur.slug ? undefined : 'فقط حروف انگلیسی کوچک، عدد و خط تیره'}>
            <Input ltr value={cur.slug ?? ''} placeholder="ermis"
              onChange={(e) => set({ slug: e.target.value.toLowerCase() })} />
          </Field>

          <Field label="حالت آدرس">
            <Select value={cur.mode ?? 'subdomain'} onChange={(e) => set({ mode: e.target.value as TenantMode })}>
              {Object.entries(MODES).map(([k, v]) => (
                <option key={k} value={k}>{v.label}{v.hint ? ` — ${v.hint}` : ''}</option>
              ))}
            </Select>
          </Field>

          {cur.mode === 'custom_domain' && (
            <Field label="دامنهٔ اختصاصی مشتری" hint="مشتری باید CNAME بزند به دامنهٔ پلتفرم">
              <Input ltr value={cur.customDomain ?? ''} placeholder="tarh.example.ir"
                onChange={(e) => set({ customDomain: e.target.value })} />
            </Field>
          )}

          {/* پیش‌نمایش زنده — کاربر پیش از ذخیره می‌بیند نشانی چه می‌شود */}
          <div className="glass-sm p-2">
            <div className="text-faint text-xs"><T>آدرس نهایی</T></div>
            <div className="en font-semibold" style={{ direction: 'ltr', wordBreak: 'break-all' }}>
              {tenantUrl(cur, domain)}
            </div>
          </div>

          <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
            <Field label="نوع استقرار">
              <Select value={cur.deployment ?? 'saas'} onChange={(e) => set({ deployment: e.target.value as DeployMode })}>
                {Object.entries(DEPLOYS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
              </Select>
            </Field>
            <Field label="تفکیک داده">
              <Select value={cur.dataResidency ?? 'shared'}
                onChange={(e) => set({ dataResidency: e.target.value as 'shared' | 'isolated' })}>
                <option value="shared">مشترک — فیلتر با org_id</option>
                <option value="isolated">ایزوله — دیتابیس یا اسکیمای جدا</option>
              </Select>
            </Field>
          </div>

          {issues.length > 0 && cur.slug && (
            <Note tone="danger">
              <ul style={{ margin: 0, paddingInlineStart: 18 }}>
                {issues.map((x) => <li key={x} className="text-sm">{x}</li>)}
              </ul>
            </Note>
          )}
        </div>
      )}
    </Modal>
  );
}
