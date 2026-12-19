'use client';
/* حق اتصال API سازمان‌ها — پورت کامل از دمو (`pageApiAccess` در app.js).

   ══ چه چیزی غلط بود ══

   دکمهٔ «صدور مجوز» این بود:

       const org = (db.orgs ?? [])[0];

   یعنی هر بار به **اولین سازمان** مجوز می‌داد و هیچ انتخابگری نداشت.
   گزارش مالک دقیقاً همین بود: «فقط به یک سازمان پیش‌فرض مجوز می‌دهد».
   بقیهٔ صفحه هم نسبت به دمو ناقص بود: نه کارت آماری، نه نوع اشتراک
   (پولی/رایگان)، نه هزینهٔ ماهانه، نه سقف کلید، نه تاریخ انقضا، نه
   یادداشت، نه لغو دسترسی، و نه کلیدهای سطح پلتفرم.

   ══ حالا ══

   جدول **همهٔ سازمان‌ها** را نشان می‌دهد — نه فقط آن‌هایی که مجوز
   دارند — چون سؤالِ سوپرادمین «کدام سازمان مجوز دارد و کدام ندارد»
   است. برای هر سازمان یک مودال کامل، و لغو دسترسی که کلیدهای فعال
   همان سازمان را هم باطل می‌کند (وگرنه مجوز لغو می‌شود ولی کلیدها
   کار می‌کنند — همان رفتار دمو). */
import { T } from '@/components/ui/T';
import { useEffect, useMemo, useState } from 'react';
import {
  Badge, Button, Card, Empty, Field, Input, Modal, Note,
  Select, SectionTitle, StatCard, Switch, Table,
} from '@/components/ui';
import { DatePicker } from '@/components/ui/DatePicker';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore } from '@/lib/store/app-store';
import { directoryIsLive, listOrgs } from '@/lib/api/directory-service';
import { orgIdCandidates } from '@/lib/selectors';
import { fmt, toFaDigits, toJalali, daysUntil } from '@/lib/format';
import * as srv from '@/lib/api/apikey-service';

interface Grant {
  orgId: string; enabled?: boolean; isActive?: boolean;
  billing?: 'paid' | 'free'; monthlyFeeRial?: number;
  rateLimitPerMin?: number; maxKeys?: number;
  grantedAtISO?: string; expiresAtISO?: string | null; note?: string;
}

const num = (v: string | number, min = 0) => Math.max(min, Number(v) || 0);

/** مجوزِ *مؤثر* — نه فقط وجودِ رکورد. رکوردِ خاموش یا منقضی، دسترسی
    نمی‌دهد. همان `orgHasApiAccess` دمو. */
const grantActive = (g?: Grant | null): boolean => {
  if (!g) return false;
  if ((g.enabled ?? g.isActive ?? true) === false) return false;
  if (g.expiresAtISO && daysUntil(g.expiresAtISO) < 0) return false;
  return true;
};

const emptyGrant = (orgId: string): Grant => ({
  orgId, enabled: true, billing: 'paid', monthlyFeeRial: 15_000_000,
  rateLimitPerMin: 60, maxKeys: 2, expiresAtISO: '', note: '',
});

export default function ApiAccessPage() {
  const db = useAppStore((s) => s.db);
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);

  /* ⚠️ فهرست سازمان‌ها از **سرور** می‌آید، نه از دادهٔ محلی.

     گزارش مالک: «دکمهٔ ضربدر فقط برای شرکت ارمیس هست». علتش این بود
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

  /* v1.5 — حالت سرور: مجوزها، کلیدهای فعال و کلیدهای پلتفرم از /api-access و /user-mgmt/api-keys
     (CORE-API-01)؛ حالت نمایشی همان دادهٔ محلی. */
  const [srvGrants, setSrvGrants] = useState<srv.Grant[] | null>(null);
  const [srvPlatformKeys, setSrvPlatformKeys] = useState<srv.ApiKey[]>([]);
  const [plainKey, setPlainKey] = useState<string | null>(null);
  const reloadLive = async () => {
    if (!srv.apiKeysAreLive) return;
    try { setSrvGrants(await srv.listGrants()); } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
    try { setSrvPlatformKeys(await srv.listKeys(null)); } catch { setSrvPlatformKeys([]); }
  };
  useEffect(() => { void reloadLive(); }, []);   // eslint-disable-line react-hooks/exhaustive-deps

  const live = srv.apiKeysAreLive && srvGrants !== null;
  const orgs = live ? srvGrants!.map((g) => ({ id: g.orgId, name: g.orgName ?? g.orgId })) : (liveOrgs ?? db.orgs ?? []);
  const grants: Grant[] = live
    ? srvGrants!.filter((g) => g.maxKeys > 0 || g.enabled).map((g) => ({ orgId: g.orgId, enabled: g.enabled, billing: g.billing,
        monthlyFeeRial: g.monthlyFeeRial, rateLimitPerMin: g.rateLimitPerMin, maxKeys: g.maxKeys, expiresAtISO: g.expiresAtISO, note: g.note }))
    : (db.apiAccessGrants ?? []);
  const keys = live
    ? [...srvGrants!.flatMap((g) => Array.from({ length: g.activeKeys }, (_, i) => ({ id: `${g.orgId}-${i}`, scope: 'org', orgId: g.orgId, isActive: true }))),
       ...srvPlatformKeys.map((k) => ({ id: k.id, scope: 'platform', label: k.name, keyPreview: `${k.prefix}••••`, createdAtISO: k.createdAtISO, isActive: k.isActive }))]
    : (db.apiKeys ?? []);

  const [edit, setEdit] = useState<Grant | null>(null);
  const [revoke, setRevoke] = useState<any>(null);
  const [newKey, setNewKey] = useState<string | null>(null);

  /* مجوز و کلید ممکن است با شناسهٔ محلی ثبت شده باشند — پل هویت در
     `lib/selectors.ts` توضیح داده شده. */
  const idsOf = (orgId: string) => orgIdCandidates(orgId, orgs, db.orgs ?? []);
  const grantFor = (orgId: string) => {
    const ids = idsOf(orgId);
    return grants.find((g) => ids.includes(g.orgId)) ?? null;
  };
  const orgKeys = (orgId: string) => {
    const ids = idsOf(orgId);
    return keys.filter((k: any) => k.scope === 'org' && ids.includes(k.orgId) && k.isActive).length;
  };

  const stats = useMemo(() => {
    const granted = orgs.filter((o: any) => grantActive(grantFor(o.id))).length;
    const revenue = grants
      .filter((g) => grantActive(g) && g.billing === 'paid')
      .reduce((a, g) => a + (g.monthlyFeeRial ?? 0), 0);
    return { granted, without: orgs.length - granted, revenue,
      activeKeys: keys.filter((k: any) => k.isActive).length };
  }, [orgs, grants, keys]);

  const platformKeys = keys.filter((k: any) => k.scope === 'platform');

  const save = async (g: Grant) => {
    if (live) {
      try {
        await srv.saveGrant(g.orgId, { enabled: g.enabled !== false, billing: g.billing ?? 'paid', monthlyFeeRial: g.monthlyFeeRial ?? 0,
          maxKeys: g.maxKeys ?? 2, rateLimitPerMin: g.rateLimitPerMin ?? 60, expiresAtISO: g.expiresAtISO || null, note: g.note ?? '' });
        setEdit(null); await reloadLive();
        toast(`دسترسی API «${orgs.find((o: any) => o.id === g.orgId)?.name ?? ''}» ${g.enabled !== false ? 'فعال' : 'غیرفعال'} شد.`, 'success');
      } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
      return;
    }
    commit((d: any) => {
      const rest = (d.apiAccessGrants ?? []).filter((x: Grant) => x.orgId !== g.orgId);
      d.apiAccessGrants = [...rest, {
        ...g,
        monthlyFeeRial: num(g.monthlyFeeRial ?? 0),
        maxKeys: num(g.maxKeys ?? 1, 1),
        rateLimitPerMin: num(g.rateLimitPerMin ?? 60, 1),
        expiresAtISO: g.expiresAtISO || null,
        note: String(g.note ?? '').trim(),
        isActive: g.enabled,   // هر دو نگارش نوشته می‌شود
        grantedAtISO: g.grantedAtISO ?? new Date().toISOString().slice(0, 10),
      }];
    });
    const name = orgs.find((o: any) => o.id === g.orgId)?.name ?? '';
    setEdit(null);
    toast(`دسترسی API «${name}» ${g.enabled ? 'فعال' : 'غیرفعال'} شد.`, 'success');
  };

  return (
    <div className="grid gap-3">
      <PageHeader icon="cpu" title="دسترسی API سازمان‌ها"
        sub={`${toFaDigits(fmt(stats.granted))} از ${toFaDigits(fmt(orgs.length))} سازمان حق اتصال دارند`} />

      <Note tone="info">
        <T>حق اتصال API یک سرویسِ پولیِ افزوده است؛ به‌صورت پیش‌فرض هیچ سازمانی مجاز به ساخت کلید نیست. اینجا برای هر سازمان جداگانه فعال یا غیرفعال می‌شود.</T>
      </Note>

      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
        <StatCard icon="cpu" label="سازمانِ دارای حق اتصال" value={toFaDigits(fmt(stats.granted))} tone="success" />
        <StatCard icon="building" label="بدون حق اتصال" value={toFaDigits(fmt(stats.without))} />
        <StatCard icon="key" label="کلید فعال در کل سامانه" value={toFaDigits(fmt(stats.activeKeys))} />
        <StatCard icon="card" label="درآمد ماهانهٔ API (ریال)" value={toFaDigits(fmt(stats.revenue))} tone="success" />
      </div>

      <Card>
        <SectionTitle icon="building" title="وضعیت سازمان‌ها"
          sub="هر سازمان جداگانه — مجوز به‌صورت پیش‌فرض داده نمی‌شود" />
        <Table nowrapHead
          head={['سازمان', 'وضعیت', 'نوع اشتراک', 'هزینهٔ ماهانه (ریال)', 'کلید (فعال/سقف)', 'سقف نرخ', 'انقضا', 'عملیات']}
          empty={<Empty icon="building" title="سازمانی نیست" />}>
          {orgs.map((o: any) => {
            const g = grantFor(o.id);
            const on = grantActive(g);
            const expired = !!g && (g.enabled ?? true) !== false && !on;
            return (
              <tr key={o.id}>
                <td className="font-semibold">{o.name}</td>
                <td>
                  <Badge tone={on ? 'success' : expired ? 'warning' : 'default'} dot>
                    {on ? 'مجاز' : expired ? 'منقضی' : 'غیرمجاز'}
                  </Badge>
                </td>
                <td>{g
                  ? <Badge tone={g.billing === 'paid' ? 'accent' : 'success'}>
                    {g.billing === 'paid' ? 'پولی' : 'رایگان (استثنا)'}</Badge>
                  : '—'}</td>
                <td className="num">{g && g.billing === 'paid' ? toFaDigits(fmt(g.monthlyFeeRial ?? 0)) : '—'}</td>
                <td className="num">{g ? `${toFaDigits(fmt(orgKeys(o.id)))} / ${toFaDigits(fmt(g.maxKeys ?? 0))}` : '—'}</td>
                <td className="num">{g ? `${toFaDigits(fmt(g.rateLimitPerMin ?? 0))} /دقیقه` : '—'}</td>
                <td className="num">{g?.expiresAtISO ? toJalali(g.expiresAtISO) : '—'}</td>
                <td>
                  <div className="flex gap-1">
                    <Button size="sm" variant="soft" icon="edit"
                      onClick={() => setEdit(g ? { ...g } : emptyGrant(o.id))}>
                      {g ? 'ویرایش' : 'اعطا'}
                    </Button>
                    {g && (
                      <Button size="sm" variant="danger" icon="x" aria-label="لغو دسترسی"
                        onClick={() => setRevoke(o)} />
                    )}
                  </div>
                </td>
              </tr>
            );
          })}
        </Table>
      </Card>

      <Card>
        <SectionTitle icon="key" title="کلیدهای API خودِ پلتفرم"
          sub="اتصال‌های سطح سامانه — مانیتورینگ، همگام‌سازی، سرویس‌های داخلی"
          action={<Button size="sm" variant="soft" icon="plus" onClick={() => setNewKey('سرویس داخلی')}>
            <T>کلید جدید پلتفرم</T></Button>} />
        {platformKeys.length === 0
          ? <Empty icon="key" title="هنوز کلید پلتفرمی ساخته نشده" />
          : platformKeys.map((k: any) => (
            <div key={k.id} className="glass-sm p-2 flex items-center justify-between flex-wrap gap-2 mb-2">
              <div className="min-w-0">
                <div className="text-sm font-semibold">{k.label}</div>
                <div className="text-faint text-xs en num">
                  {k.keyPreview} · <T>ساخت</T> {k.createdAtISO ? toJalali(k.createdAtISO) : '—'}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Badge tone={k.isActive ? 'success' : 'default'} dot>{k.isActive ? 'فعال' : 'باطل‌شده'}</Badge>
                {k.isActive && (
                  <Button size="sm" variant="ghost" icon="x" aria-label="باطل‌کردن کلید"
                    onClick={async () => {
                      if (live) {
                        try { await srv.revokeKey(k.id); await reloadLive(); } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); return; }
                      } else {
                        commit((d: any) => {
                          d.apiKeys = (d.apiKeys ?? []).map((x: any) => (x.id === k.id ? { ...x, isActive: false } : x));
                        });
                      }
                      toast('کلید باطل شد.', 'info');
                    }} />
                )}
              </div>
            </div>
          ))}
      </Card>

      <GrantModal grant={edit} orgName={orgs.find((o: any) => o.id === edit?.orgId)?.name ?? ''}
        onClose={() => setEdit(null)} onSave={save} />

      <Modal open={!!revoke} onClose={() => setRevoke(null)} title="لغو دسترسی API"
        footer={<>
          <Button variant="danger" icon="x" onClick={async () => {
            if (live) {
              try { await srv.revokeGrant(revoke.id); await reloadLive(); toast('دسترسی API لغو شد.', 'success'); setRevoke(null); }
              catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
              return;
            }
            commit((d: any) => {
              /* کلیدهای همان سازمان هم باطل می‌شوند — وگرنه مجوز لغو
                 می‌شود ولی کلیدهای صادرشده همچنان کار می‌کنند. */
              d.apiKeys = (d.apiKeys ?? []).map((k: any) =>
                (k.scope === 'org' && k.orgId === revoke.id ? { ...k, isActive: false } : k));
              d.apiAccessGrants = (d.apiAccessGrants ?? []).filter((g: Grant) => g.orgId !== revoke.id);
            });
            toast('دسترسی API لغو شد.', 'success'); setRevoke(null);
          }}><T>لغو دسترسی</T></Button>
          <Button variant="soft" onClick={() => setRevoke(null)}><T>انصراف</T></Button>
        </>}>
        {revoke && (
          <div className="text-sm">
            <T>دسترسی API سازمان</T> «{revoke.name}» <T>لغو شود؟</T>
            {orgKeys(revoke.id) > 0 && (
              <Note tone="warning">
                <span className="num">{toFaDigits(fmt(orgKeys(revoke.id)))}</span>{' '}
                <T>کلید فعال این سازمان هم باطل می‌شود.</T>
              </Note>
            )}
          </div>
        )}
      </Modal>

      <Modal open={newKey !== null} onClose={() => setNewKey(null)} title="کلید جدید پلتفرم"
        footer={<>
          <Button variant="primary" icon="check" disabled={!newKey?.trim()} onClick={async () => {
            if (live) {
              try {
                const r = await srv.createKey({ name: (newKey ?? '').trim(), orgId: null, write: true });
                setNewKey(null); setPlainKey(r.plain); await reloadLive();
              } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
              return;
            }
            const raw = `qk_root_${Math.random().toString(36).slice(2, 18)}`;
            commit((d: any) => {
              d.apiKeys = [...(d.apiKeys ?? []), {
                id: `ak${Date.now()}`, label: (newKey ?? '').trim(), scope: 'platform', orgId: null,
                keyPreview: `${raw.slice(0, 12)}••••••••${raw.slice(-4)}`,
                createdAtISO: new Date().toISOString().slice(0, 10), lastUsedAtISO: null, isActive: true,
              }];
            });
            setNewKey(null); toast('کلید پلتفرم ساخته شد.', 'success');
          }}><T>ساخت کلید</T></Button>
          <Button variant="soft" onClick={() => setNewKey(null)}><T>انصراف</T></Button>
        </>}>
        <Field label="برچسب کلید" hint="برای اینکه بعداً بدانی این کلید مالِ کجاست">
          <Input value={newKey ?? ''} onChange={(e) => setNewKey(e.target.value)} autoFocus />
        </Field>
      </Modal>

      <Modal open={!!plainKey} onClose={() => setPlainKey(null)} title="کلید API شما">
        <Note tone="danger"><T>همین حالا کپی کنید — این کلید دیگر نمایش داده نمی‌شود.</T></Note>
        <div className="glass-sm p-2 mt-2 en num" style={{ wordBreak: 'break-all' }} data-i18n-skip>{plainKey}</div>
        <Button variant="primary" icon="copy" className="mt-2" onClick={() => { navigator.clipboard?.writeText(plainKey ?? ''); toast('کپی شد.', 'success'); }}><T>کپی کلید</T></Button>
      </Modal>
    </div>
  );
}


function GrantModal({ grant, orgName, onClose, onSave }: {
  grant: Grant | null; orgName: string; onClose: () => void; onSave: (g: Grant) => void;
}) {
  const [draft, setDraft] = useState<Grant | null>(null);
  const cur = draft && grant && draft.orgId === grant.orgId ? draft : grant;
  const set = (p: Partial<Grant>) => setDraft({ ...(cur as Grant), ...p });
  const close = () => { setDraft(null); onClose(); };

  return (
    <Modal open={!!grant} onClose={close} title={`حق اتصال API — ${orgName}`}
      footer={<>
        <Button variant="primary" icon="check" onClick={() => { onSave(cur as Grant); setDraft(null); }}>
          <T>ذخیره</T></Button>
        <Button variant="soft" onClick={close}><T>انصراف</T></Button>
      </>}>
      {cur && (
        <div className="grid gap-2">
          <div className="glass-sm p-2 flex items-center justify-between gap-2">
            <span className="text-sm"><T>دسترسی API فعال باشد</T></span>
            <Switch checked={cur.enabled !== false} onChange={(v) => set({ enabled: v })}
              ariaLabel="فعال یا غیرفعال کردن دسترسی API این سازمان" />
          </div>

          <Field label="نوع اشتراک API">
            <Select value={cur.billing ?? 'paid'} onChange={(e) => set({ billing: e.target.value as 'paid' | 'free' })}>
              <option value="paid">پولی (هزینهٔ ماهانهٔ جدا)</option>
              <option value="free">رایگان — استثنای قراردادی</option>
            </Select>
          </Field>

          {/* هزینه فقط وقتی معنا دارد که اشتراک پولی باشد */}
          {cur.billing !== 'free' && (
            <Field label="هزینهٔ ماهانه (ریال)">
              <Input ltr inputMode="numeric" value={cur.monthlyFeeRial ?? 0}
                onChange={(e) => set({ monthlyFeeRial: num(e.target.value) })} />
            </Field>
          )}

          <div className="grid gap-2" style={{ gridTemplateColumns: '1fr 1fr' }}>
            <Field label="سقف تعداد کلید">
              <Input ltr inputMode="numeric" value={cur.maxKeys ?? 2}
                onChange={(e) => set({ maxKeys: num(e.target.value, 1) })} />
            </Field>
            <Field label="سقف نرخ (درخواست در دقیقه)">
              <Input ltr inputMode="numeric" value={cur.rateLimitPerMin ?? 60}
                onChange={(e) => set({ rateLimitPerMin: num(e.target.value, 1) })} />
            </Field>
          </div>

          <Field label="تاریخ انقضای دسترسی" hint="خالی یعنی بی‌انقضا">
            <DatePicker value={cur.expiresAtISO ?? ''} onChange={(iso) => set({ expiresAtISO: iso })}
              ariaLabel="تاریخ انقضای دسترسی API" />
          </Field>

          <Field label="یادداشت">
            <Input value={cur.note ?? ''} onChange={(e) => set({ note: e.target.value })}
              placeholder="شمارهٔ قرارداد یا توضیح" />
          </Field>
        </div>
      )}
    </Modal>
  );
}
