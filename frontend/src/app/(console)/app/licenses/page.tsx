'use client';
import { useT } from '@/lib/i18n';
/* پنل لایسنس سوپرادمین — تعریف پلن، قیمت، تخفیف، کد تخفیف، قابلیت‌های
   هر پلن، و تعدیل لایسنس‌های صادرشده.

   ══ چرا این فایل بازنویسی شد ══

   نسخهٔ قبلی جدول‌ها را با نامِ *غلطِ* فیلدها می‌خواند: `p.price` به‌جای
   `priceRial`، `p.freeProposals` به‌جای `freeProposalCount`،
   `p.buyableBy` به‌جای `subjectType`، و در کدهای تخفیف `c.kind` به‌جای
   `discountType`. هیچ‌کدام خطا نمی‌دادند — `undefined` بی‌صدا صفر و
   «سازمان» و «مبلغ ثابت» نشان می‌داد. نتیجه‌اش این بود که مالک می‌دید
   قیمت پلن‌ها صفر است و تخفیف‌ها ناپدید شده‌اند.

   نام درست همان نام بک‌اند است — `app/models/licensing.py`:
     LicensePlan   → priceRial, durationDays, freeProposalCount,
                     subjectType, workflowEnabled, isActive, features
     DiscountCode  → discountType, value, maxUses, usedCount, isActive
   و همان چیزی که `demo/src/app.js` (مرجع رفتاری) می‌سازد.

   ══ چه چیزی نبود و اضافه شد ══

   دمو برای هر سه (پلن، دسته، کد تخفیف) فرمِ ساخت داشت؛ فرانت فقط جدولِ
   خواندنی داشت. حالا هر سه ساخت/ویرایش/حذف دارند، و لایسنس‌ها «تعدیل»
   (کم و زیاد، نه فقط زیاد) و «جزئیات» گرفتند.

   ══ قابلیت‌های پلن (کلیدهای پیانویی) ══

   `LicensePlan.features` در بک‌اند یک JSONB است و هیچ رابطی نداشت.
   حالا شبکهٔ کلیدها در ویرایشگر پلن است. قرارداد پیش‌فرض عمداً بسته
   است — دلیلش در `planFeatureOn` در `lib/entitlements.ts` نوشته شده. */
import { T } from '@/components/ui/T';
import React, { useEffect, useMemo, useState } from 'react';
import { Badge, Button, Card, Empty, Field, Icon, Input, Modal, Note, SectionTitle, Select, Switch, Table, Tabs, Money } from '@/components/ui';
import { DatePicker } from '@/components/ui/DatePicker';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore } from '@/lib/store/app-store';
import { fmt, toFaDigits, toJalali, daysUntil } from '@/lib/format';
import { isLicenseActive, licenseSubjectName, licenseTotalProposals, licenseRemaining } from '@/lib/selectors';
import { DEFAULT_RATES, budgetRates, planFeatureOn, sellableFeatures, type AddOnRates, type BudgetRates } from '@/lib/entitlements';
import { adminRequestsAny, decideAny } from '@/lib/api/purchase-flow';
import {
  addCategoryServer, addDiscountServer, adjustLicenseServer, grantServer, pullLicensingAdmin, savePlanServer, setLicenseActiveServer,
} from '@/lib/api/licensing-admin';
import { listOrgs, listUsers } from '@/lib/api/directory-service';

/* حالت api: هر تغییرِ این صفحه اول روی سرور؛ خطا به‌صورت پیام نشان داده می‌شود و دادهٔ محلی دست نمی‌خورد. */
const live = () => entitlementIsLive;
const NOT_ON_SERVER = 'این تغییر هنوز از پنل روی سرور پشتیبانی نمی‌شود.';
async function server(toast: any, fn: () => Promise<void>, ok: string): Promise<boolean> {
  try { await fn(); toast(ok, 'success'); return true; } catch (e: any) { toast(String(e?.message ?? e), 'error'); return false; }
}
import { entitlementIsLive, getRates, putRates, type AdminPurchaseRow } from '@/lib/api/entitlement-service';
import { ORG_FEATURES } from '@/lib/generated/features';

const SUBJECT_LABEL: Record<string, string> = {
  both: 'سازمان و کاربر مستقل', organization: 'فقط سازمان', user: 'فقط کاربر مستقل',
};

/** عدد از ورودی — رشتهٔ خالی صفر می‌شود، نه NaN. */
const num = (v: string | number) => (v === '' || v == null ? 0 : Number(v) || 0);

/** پلنِ خالی برای فرم «پلن جدید» — همان پیش‌فرض‌های دمو. */
const emptyPlan = (categoryId: string) => ({
  id: '', name: '', categoryId, durationDays: 365, priceRial: 0,
  maxUsers: 5, maxProposals: 10, freeProposalCount: 0, maxBudgets: 1,
  subjectType: 'both', workflowEnabled: true, isActive: true,
  features: {} as Record<string, boolean>, description: '',
});

const emptyDiscount = () => ({
  id: '', code: '', discountType: 'percent', value: 0,
  maxUses: '', usedCount: 0, validUntilISO: '', isActive: true,
});

export default function LicensesPage() {
  const db = useAppStore((s) => s.db);
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);
  /* صف درخواست‌ها نخستین چیزی است که سوپرادمین باید ببیند — پیش‌تر فقط در حالت سرور بود و
     اولین زبانه هم نبود. شمار درخواست‌های باز روی زبانه نشان داده می‌شود. */
  const [tab, setTab] = useState('requests');
  const [openCount, setOpenCount] = useState(0);
  useEffect(() => {
    if (!live()) return;
    void pullLicensingAdmin().catch((e) => toast(`خواندن لایسنس‌ها از سرور ناموفق بود: ${e?.message ?? e}`, 'error'));
  }, []);
  useEffect(() => {
    void Promise.all([adminRequestsAny('awaiting_approval'), adminRequestsAny('awaiting_payment')])
      .then(([a, b]) => setOpenCount(a.length + b.length)).catch(() => setOpenCount(0));
  }, [tab, db.purchaseRequests]);

  return (
    <div className="grid gap-3">
      <PageHeader icon="key" title="مدیریت لایسنس‌ها" sub={`${toFaDigits(fmt((db.licenses ?? []).length))} لایسنس`} />
      <Tabs active={tab} onChange={setTab} tabs={[
        { key: 'requests', label: openCount ? `درخواست‌های خرید (${toFaDigits(openCount)})` : 'درخواست‌های خرید', icon: 'clock' },
        { key: 'licenses', label: 'لایسنس‌ها', icon: 'key' },
        { key: 'plans', label: 'پلن‌ها', icon: 'card' },
        { key: 'categories', label: 'دسته‌بندی طرح', icon: 'layers' },
        { key: 'discounts', label: 'کدهای تخفیف', icon: 'percent' },
        { key: 'rates', label: 'نرخ افزودنی‌ها', icon: 'currency' },
      ]} />

      {tab === 'licenses' && <LicensesTab db={db} commit={commit} toast={toast} />}
      {tab === 'plans' && <PlansTab db={db} commit={commit} toast={toast} />}
      {tab === 'categories' && <CategoriesTab db={db} commit={commit} toast={toast} />}
      {tab === 'discounts' && <DiscountsTab db={db} commit={commit} toast={toast} />}
      {tab === 'rates' && <AddOnRatesPanel />}
      {tab === 'requests' && <PurchaseQueueTab toast={toast} />}
    </div>
  );
}


/* ══════════ ۱) لایسنس‌های صادرشده ══════════ */

/** یک پلهٔ کم/زیاد. دکمهٔ «−» همان‌قدر لازم است که «+» — نسخهٔ قبلی فقط
    افزودن داشت و اگر اشتباهی می‌زدی راهی برای پس‌گرفتنش نبود. */
function Stepper({ label, value, onDelta, min = 0 }: {
  label: string; value: number; onDelta: (d: number) => void; min?: number;
}) {
  const t = useT();
  return (
    <div className="flex items-center gap-1">
      <span className="text-xs text-muted" style={{ minWidth: 36 }}><T>{label}</T></span>
      <Button size="sm" variant="soft" aria-label={`${t('کاهش')} ${t(label)}`} disabled={value <= min}
        onClick={() => onDelta(-1)}>−</Button>
      <span className="num text-sm" style={{ minWidth: 24, textAlign: 'center' }}>{toFaDigits(value)}</span>
      <Button size="sm" variant="soft" aria-label={`${t('افزایش')} ${t(label)}`} onClick={() => onDelta(+1)}>+</Button>
    </div>
  );
}

function LicensesTab({ db, commit, toast }: { db: any; commit: any; toast: any }) {
  const [q, setQ] = useState('');
  const [status, setStatus] = useState('');
  const [subjType, setSubjType] = useState('');
  const [grant, setGrant] = useState<any>(null);
  const [detail, setDetail] = useState<any>(null);
  const [adjust, setAdjust] = useState<any>(null);

  const subjectOf = (l: any) => licenseSubjectName(l, db.orgs ?? [], db.users ?? []);
  const planOf = (id: string) => (db.licensePlans ?? []).find((p: any) => p.id === id);

  const patch = (id: string, fn: (l: any) => any) => commit((s: any) => {
    s.licenses = (s.licenses ?? []).map((x: any) => (x.id === id ? fn({ ...x }) : x));
  });
  /* اعطا در حالت api فقط به سازمان/کاربرِ واقعیِ سرور ممکن است (شناسهٔ محلی با سرور یکی نیست) */
  const [srv, setSrv] = useState<{ orgs: any[]; users: any[] } | null>(null);
  useEffect(() => {
    if (!live()) return;
    void Promise.all([listOrgs(), listUsers({ pageSize: 200 })])
      .then(([o, u]) => setSrv({ orgs: o.items, users: u.items })).catch(() => setSrv({ orgs: [], users: [] }));
  }, []);
  const subjDb = live() && srv ? { ...db, orgs: srv.orgs, users: srv.users } : db;

  const licenses = useMemo(() => (db.licenses ?? []).filter((l: any) => {
    const name = licenseSubjectName(l, db.orgs ?? [], db.users ?? []);
    if (q.trim() && !name.includes(q) && !String(l.licenseNumber ?? '').includes(q)) return false;
    const left = daysUntil(l.expiresAtISO ?? '');
    if (status === 'active' && !isLicenseActive(l)) return false;
    if (status === 'inactive' && isLicenseActive(l)) return false;
    if (status === 'expiring' && !(isLicenseActive(l) && left >= 0 && left <= 30)) return false;
    if (status === 'expired' && left >= 0) return false;
    if (subjType && (l.subjectType ?? 'organization') !== subjType) return false;
    return true;
  }), [db.licenses, db.orgs, db.users, q, status, subjType]);

  return (
    <Card>
      <div className="grid gap-2 mb-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))' }}>
        <Field label="جست‌وجو"><Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="نام مشترک یا شمارهٔ لایسنس" /></Field>
        <Field label="وضعیت">
          <Select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">همه</option>
            <option value="active">فعال</option>
            <option value="expiring">در حال انقضا (زیر ۳۰ روز)</option>
            <option value="expired">منقضی</option>
            <option value="inactive">غیرفعال</option>
          </Select>
        </Field>
        <Field label="نوع مشترک">
          <Select value={subjType} onChange={(e) => setSubjType(e.target.value)}>
            <option value="">همه</option>
            <option value="organization">سازمان</option>
            <option value="user">کاربر مستقل</option>
          </Select>
        </Field>
        <div className="flex items-end">
          <Button variant="primary" icon="plus" onClick={() => setGrant({
            subjectType: 'organization', subjectId: (subjDb.orgs ?? [])[0]?.id,
            planId: (db.licensePlans ?? []).find((p: any) => p.isActive !== false)?.id,
            free: false, discountCode: '',
          })}><T>اعطای لایسنس</T></Button>
        </div>
      </div>

      <div className="text-sm text-muted mb-2">
        <span className="num">{toFaDigits(fmt(licenses.length))}</span>{' '}<T>از</T>{' '}
        <span className="num">{toFaDigits(fmt((db.licenses ?? []).length))}</span>{' '}
        <T>لایسنس — روی هر ردیف بزنید تا جزئیاتش باز شود</T>
      </div>

      <Table nowrapHead
        head={['مشترک', 'شمارهٔ لایسنس', 'پلن', 'طرح (مصرف/کل)', 'کاربر', 'انقضا', 'وضعیت', 'تعدیل سریع', 'عملیات']}
        empty={<Empty icon="key" title="لایسنسی نیست" />}>
        {licenses.map((l: any) => {
          const total = licenseTotalProposals(l);
          const d = daysUntil(l.expiresAtISO ?? '');
          return (
            <tr key={l.id} style={{ cursor: 'pointer' }} title="نمایش جزئیات لایسنس"
              onClick={() => setDetail(l)}>
              <td className="font-semibold">{subjectOf(l)}
                <div className="text-xs text-muted">{l.subjectType === 'user' ? 'کاربر مستقل' : 'سازمان'}</div></td>
              <td className="num en text-muted">{l.licenseNumber}</td>
              <td>{planOf(l.planId)?.name ?? l.planId ?? '—'}</td>
              <td className="num">{toFaDigits(l.proposalsUsed ?? 0)} / {toFaDigits(total)}</td>
              <td className="num">{toFaDigits(l.maxUsers ?? 0)}</td>
              <td className="num">{l.expiresAtISO ? toJalali(l.expiresAtISO) : '—'}
                <div className="text-xs" style={{ color: d < 30 ? 'rgb(var(--danger))' : 'rgb(var(--text-2))' }}>
                  {toFaDigits(fmt(Math.max(0, d)))} روز</div></td>

              {/* ستون‌های تعاملی رویداد را بالا نمی‌فرستند، وگرنه هر
                  کلیکِ کلید و دکمه مودالِ جزئیات را هم باز می‌کرد. */}
              <td onClick={(e) => e.stopPropagation()}>
                <Switch checked={isLicenseActive(l)} onChange={(v) => {
                  if (live()) { void server(toast, () => setLicenseActiveServer(l.id, v), v ? 'لایسنس فعال شد.' : 'لایسنس غیرفعال شد.'); return; }
                  patch(l.id, (x) => ({ ...x, status: v ? 'فعال' : 'غیرفعال' }));
                  toast(v ? 'لایسنس فعال شد.' : 'لایسنس غیرفعال شد.', 'info');
                }} />
              </td>
              <td onClick={(e) => e.stopPropagation()}>
                <div className="grid gap-1" style={{ minWidth: 170 }}>
                  <Stepper label="طرح" value={l.freeProposalBonus ?? 0}
                    onDelta={(dd) => (live()
                      ? void server(toast, () => adjustLicenseServer(l.id, { deltaFree: dd }), 'سهمیهٔ طرح تعدیل شد.')
                      : patch(l.id, (x) => ({ ...x, freeProposalBonus: Math.max(0, (x.freeProposalBonus ?? 0) + dd) })))} />
                  <Stepper label="کاربر" value={l.maxUsers ?? 0}
                    onDelta={(dd) => (live()
                      ? void server(toast, () => adjustLicenseServer(l.id, { maxUsers: Math.max(0, (l.maxUsers ?? 0) + dd) }), 'سقف کاربر تعدیل شد.')
                      : patch(l.id, (x) => ({ ...x, maxUsers: Math.max(0, (x.maxUsers ?? 0) + dd) })))} />
                  <Stepper label="بودجه" value={l.maxBudgets ?? 1}
                    onDelta={(dd) => (live()
                      ? void server(toast, () => adjustLicenseServer(l.id, { maxBudgets: Math.max(0, (l.maxBudgets ?? 1) + dd) }), 'سقف بودجه تعدیل شد.')
                      : patch(l.id, (x) => ({ ...x, maxBudgets: Math.max(0, (x.maxBudgets ?? 1) + dd) })))} />
                </div>
              </td>
              <td onClick={(e) => e.stopPropagation()}>
                <div className="flex gap-1">
                  <Button size="sm" variant="soft" icon="eye" onClick={() => setDetail(l)}><T>جزئیات</T></Button>
                  <Button size="sm" variant="ghost" icon="edit" onClick={() => setAdjust({
                    id: l.id, delta: '0', maxUsers: String(l.maxUsers ?? 0),
                    maxProposals: String(l.maxProposals ?? 0), expiresAtISO: l.expiresAtISO ?? '',
                  })}><T>تعدیل</T></Button>
                </div>
              </td>
            </tr>
          );
        })}
      </Table>

      <LicenseDetailModal license={detail} onClose={() => setDetail(null)}
        plan={detail ? planOf(detail.planId) : undefined}
        subjectName={detail ? subjectOf(detail) : ''} />

      <AdjustModal adjust={adjust} onClose={() => setAdjust(null)} onSave={(a: any) => {
        if (live()) {
          void server(toast, () => adjustLicenseServer(a.id, {
            deltaFree: num(a.delta), maxUsers: Math.max(0, num(a.maxUsers)), maxProposals: Math.max(0, num(a.maxProposals)),
          }), 'لایسنس تعدیل شد.').then((ok) => ok && setAdjust(null));
          return;
        }
        patch(a.id, (x) => ({
          ...x,
          freeProposalBonus: Math.max(0, (x.freeProposalBonus ?? 0) + num(a.delta)),
          maxUsers: Math.max(0, num(a.maxUsers)),
          maxProposals: Math.max(0, num(a.maxProposals)),
          expiresAtISO: a.expiresAtISO || x.expiresAtISO,
        }));
        setAdjust(null); toast('لایسنس تعدیل شد.', 'success');
      }} />

      <GrantModal grant={grant} db={subjDb} onClose={() => setGrant(null)} onGrant={(g: any) => {
        if (live()) {
          void server(toast, () => grantServer(g), 'لایسنس اعطا شد.').then((ok) => ok && setGrant(null));
          return;
        }
        commit((d: any) => {
          const plan = (d.licensePlans ?? []).find((p: any) => p.id === g.planId);
          const exp = new Date();
          exp.setDate(exp.getDate() + (plan?.durationDays ?? 365));
          const list = g.subjectType === 'user' ? (d.users ?? []) : (d.orgs ?? []);
          const subject = list.find((o: any) => o.id === g.subjectId);
          const code = String(g.discountCode ?? '').trim().toUpperCase();
          const dc = code ? (d.discountCodes ?? []).find((x: any) => x.code === code && x.isActive !== false) : undefined;
          const base = plan?.priceRial ?? 0;
          const paid = g.free ? 0
            : dc ? Math.max(0, dc.discountType === 'percent' ? base - (base * dc.value) / 100 : base - dc.value)
              : base;
          if (dc) {
            d.discountCodes = (d.discountCodes ?? []).map((x: any) =>
              (x.id === dc.id ? { ...x, usedCount: (x.usedCount ?? 0) + 1 } : x));
          }
          d.licenses = [{
            id: `l${Date.now()}`, subjectType: g.subjectType, subjectId: g.subjectId,
            subjectName: subject?.name, planId: g.planId, status: 'فعال',
            licenseNumber: `QTX-${new Date().getFullYear()}-${String(Date.now()).slice(-6)}`,
            isFree: !!g.free, pricePaidRial: paid,
            maxProposals: plan?.maxProposals ?? 0, maxUsers: plan?.maxUsers ?? 1, maxBudgets: plan?.maxBudgets ?? 1,
            freeProposalBonus: plan?.freeProposalCount ?? 0, proposalsUsed: 0,
            startsAtISO: new Date().toISOString().slice(0, 10),
            expiresAtISO: exp.toISOString().slice(0, 10), extraFeatures: [],
          }, ...(d.licenses ?? [])];
        });
        setGrant(null); toast('لایسنس اعطا شد.', 'success');
      }} />
    </Card>
  );
}

function LicenseDetailModal({ license, plan, subjectName, onClose }: {
  license: any; plan: any; subjectName: string; onClose: () => void;
}) {
  const rows: [string, React.ReactNode][] = license ? [
    ['مشترک', subjectName],
    ['نوع مشترک', license.subjectType === 'user' ? 'کاربر مستقل' : 'سازمان'],
    ['شمارهٔ لایسنس', <span key="n" className="num en">{license.licenseNumber ?? '—'}</span>],
    ['پلن', plan?.name ?? license.planId ?? '—'],
    ['وضعیت', <Badge key="s" tone={isLicenseActive(license) ? 'success' : 'default'} dot>
      {isLicenseActive(license) ? 'فعال' : 'غیرفعال'}</Badge>],
    ['تاریخ شروع', license.startsAtISO ? toJalali(license.startsAtISO) : '—'],
    ['تاریخ انقضا', license.expiresAtISO ? toJalali(license.expiresAtISO) : '—'],
    ['روز باقی‌مانده', <span key="d" className="num">{toFaDigits(fmt(Math.max(0, daysUntil(license.expiresAtISO ?? ''))))}</span>],
    ['سقف طرح', <span key="p" className="num">{toFaDigits(fmt(license.maxProposals ?? 0))}</span>],
    ['طرح رایگان اضافه', <span key="f" className="num">{toFaDigits(fmt(license.freeProposalBonus ?? 0))}</span>],
    ['طرح مصرف‌شده', <span key="u" className="num">{toFaDigits(fmt(license.proposalsUsed ?? 0))}</span>],
    ['طرح باقی‌مانده', <span key="r" className="num">{toFaDigits(fmt(licenseRemaining(license)))}</span>],
    ['سقف کاربر', <span key="mu" className="num">{toFaDigits(fmt(license.maxUsers ?? 0))}</span>],
    ['نحوهٔ صدور', license.isFree ? 'اعطای رایگان' : 'خرید'],
    ['مبلغ پرداختی', <Money key="m" value={toFaDigits(fmt(license.pricePaidRial ?? 0))} unit="ریال" />],
  ] : [];

  const extra: string[] = license?.extraFeatures ?? [];
  const open = ORG_FEATURES.filter((f) => !f.grantable || planFeatureOn(plan, f.key) || extra.includes(f.key));
  const closed = ORG_FEATURES.filter((f) => f.grantable && !planFeatureOn(plan, f.key) && !extra.includes(f.key));

  return (
    <Modal open={!!license} onClose={onClose} wide title={`جزئیات لایسنس ${license?.licenseNumber ?? ''}`}>
      {license && (
        <div className="grid gap-3">
          <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
            {rows.map(([k, v]) => (
              <div key={k} className="glass-sm p-2">
                <div className="text-xs text-muted"><T>{k}</T></div>
                <div className="font-semibold text-sm mt-1">{v}</div>
              </div>
            ))}
          </div>

          <div>
            <SectionTitle icon="lock" title="قابلیت‌های این لایسنس"
              sub="قابلیت پایه با هر پلنی باز است؛ قابل‌اعطا یا با پلن می‌آید یا جداگانه خریده می‌شود" />
            <div className="flex gap-1 flex-wrap">
              {open.map((f) => <Badge key={f.key} tone={f.grantable ? 'accent' : 'default'}>{f.label}</Badge>)}
            </div>
            {closed.length > 0 && (
              <>
                <div className="text-xs text-muted mt-2"><T>بسته — قابل خرید</T></div>
                <div className="flex gap-1 flex-wrap mt-1">
                  {closed.map((f) => <Badge key={f.key}>{f.label}</Badge>)}
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </Modal>
  );
}

function AdjustModal({ adjust, onClose, onSave }: { adjust: any; onClose: () => void; onSave: (a: any) => void }) {
  /* مقدار ویرایش‌شده جدا از پرابِ ورودی نگه داشته می‌شود، ولی با باز
     شدنِ لایسنسِ دیگر باید ریست شود — کلیدِ مقایسه همان id است. */
  const [draft, setDraft] = useState<any>(null);
  const cur = draft && adjust && draft.id === adjust.id ? draft : adjust;
  const set = (p: any) => setDraft({ ...cur, ...p });

  return (
    <Modal open={!!adjust} onClose={onClose} title="تعدیل لایسنس"
      footer={<>
        <Button variant="primary" icon="check" onClick={() => onSave(cur)}><T>ذخیرهٔ تغییرات</T></Button>
        <Button variant="soft" onClick={onClose}><T>انصراف</T></Button>
      </>}>
      {cur && (
        <div className="grid gap-2">
          <Note tone="info"><T>عدد منفی در «طرح رایگان» کم می‌کند و مثبت اضافه. سقف‌ها را مستقیم بنویسید.</T></Note>
          <Field label="افزودن/کاهش طرح رایگان" hint="مثلاً 3- برای پس‌گرفتن سه طرح">
            <Input ltr inputMode="numeric" value={cur.delta} onChange={(e) => set({ delta: e.target.value })} />
          </Field>
          <Field label="سقف کاربر">
            <Input ltr inputMode="numeric" value={cur.maxUsers} onChange={(e) => set({ maxUsers: e.target.value })} />
          </Field>
          <Field label="سقف طرح">
            <Input ltr inputMode="numeric" value={cur.maxProposals} onChange={(e) => set({ maxProposals: e.target.value })} />
          </Field>
          {/* تقویم شمسی — `<input type="date">` بومیِ مرورگر همیشه
              میلادی است و زبانش را از ویندوز می‌گیرد، نه از زبان برنامه. */}
          <Field label="تاریخ انقضا" hint="خالی بماند یعنی بدون تغییر">
            <DatePicker value={cur.expiresAtISO} onChange={(iso) => set({ expiresAtISO: iso })}
              ariaLabel="تاریخ انقضای لایسنس" />
          </Field>
        </div>
      )}
    </Modal>
  );
}

function GrantModal({ grant, db, onClose, onGrant }: {
  grant: any; db: any; onClose: () => void; onGrant: (g: any) => void;
}) {
  const [draft, setDraft] = useState<any>(null);
  const cur = draft ?? grant;
  const set = (p: any) => setDraft({ ...cur, ...p });
  const close = () => { setDraft(null); onClose(); };
  const subjects = cur?.subjectType === 'user' ? (db.users ?? []) : (db.orgs ?? []);

  return (
    <Modal open={!!grant} onClose={close} title="اعطای لایسنس"
      footer={<>
        <Button variant="primary" icon="check" onClick={() => { onGrant(cur); setDraft(null); }}><T>صدور و فعال‌سازی</T></Button>
        <Button variant="soft" onClick={close}><T>انصراف</T></Button>
      </>}>
      {cur && (
        <div className="grid gap-2">
          <Field label="نوع مشترک">
            <Select value={cur.subjectType} onChange={(e) => {
              const t = e.target.value;
              const list = t === 'user' ? (db.users ?? []) : (db.orgs ?? []);
              set({ subjectType: t, subjectId: list[0]?.id });
            }}>
              <option value="organization">سازمان</option>
              <option value="user">کاربر مستقل (بدون سازمان)</option>
            </Select>
          </Field>
          <Field label="انتخاب از فهرست">
            <Select value={cur.subjectId ?? ''} onChange={(e) => set({ subjectId: e.target.value })}>
              {subjects.map((o: any) => <option key={o.id} value={o.id}>{o.name}</option>)}
            </Select>
          </Field>
          <Field label="پلن">
            <Select value={cur.planId ?? ''} onChange={(e) => set({ planId: e.target.value })}>
              {(db.licensePlans ?? []).filter((p: any) => p.isActive !== false).map((p: any) => (
                <option key={p.id} value={p.id}>{p.name} — {p.priceRial ? `${fmt(p.priceRial)} ریال` : 'رایگان'}</option>
              ))}
            </Select>
          </Field>
          <Switch checked={!!cur.free} onChange={(v) => set({ free: v })}
            label="اعطای کاملاً رایگان (صرف‌نظر از قیمت پلن)" />
          <Field label="کد تخفیف (اختیاری، فقط اگر رایگان نیست)">
            <Input ltr value={cur.discountCode ?? ''} onChange={(e) => set({ discountCode: e.target.value })} placeholder="QORTEX20" />
          </Field>
        </div>
      )}
    </Modal>
  );
}


/* ══════════ ۲) پلن‌ها ══════════ */

function PlansTab({ db, commit, toast }: { db: any; commit: any; toast: any }) {
  const cats = db.planCategories ?? [];
  const plans = db.licensePlans ?? [];
  const [edit, setEdit] = useState<any>(null);
  const [del, setDel] = useState<any>(null);

  const catName = (id: string) => cats.find((c: any) => c.id === id)?.name ?? '—';
  const usedBy = (planId: string) => (db.licenses ?? []).filter((l: any) => l.planId === planId).length;

  const save = (p: any) => {
    const name = String(p.name ?? '').trim();
    if (!name) { toast('نام پلن را وارد کنید.', 'error'); return; }
    const rec = {
      ...p, name,
      durationDays: Math.max(1, num(p.durationDays)),
      priceRial: Math.max(0, num(p.priceRial)),
      maxUsers: Math.max(0, num(p.maxUsers)),
      maxProposals: Math.max(0, num(p.maxProposals)),
      freeProposalCount: Math.max(0, num(p.freeProposalCount)),
      maxBudgets: Math.max(0, num(p.maxBudgets ?? 1)),
    };
    if (live()) {
      void server(toast, () => savePlanServer(rec), p.id ? `پلن «${name}» به‌روز شد.` : `پلن «${name}» ایجاد شد.`)
        .then((ok) => ok && setEdit(null));
      return;
    }
    commit((d: any) => {
      const list = d.licensePlans ?? [];
      d.licensePlans = rec.id
        ? list.map((x: any) => (x.id === rec.id ? rec : x))
        : [...list, { ...rec, id: `pl${Date.now()}` }];
    });
    setEdit(null);
    toast(p.id ? `پلن «${name}» به‌روز شد.` : `پلن «${name}» ایجاد شد.`, 'success');
  };

  return (
    <Card>
      <SectionTitle icon="card" title="پلن‌های لایسنس"
        sub={`${toFaDigits(fmt(plans.length))} پلن تعریف‌شده`}
        action={<Button variant="primary" icon="plus"
          onClick={() => setEdit(emptyPlan(cats[0]?.id ?? ''))}><T>پلن جدید</T></Button>} />

      <Table nowrapHead
        head={['نام پلن', 'دسته', 'مدت (روز)', 'قیمت', 'سقف کاربر', 'سقف طرح', 'طرح رایگان', 'بودجه', 'قابل خرید برای', 'گردش‌کار', 'قابلیت', 'وضعیت', 'عملیات']}
        empty={<Empty icon="card" title="پلنی تعریف نشده" hint="با دکمهٔ «پلن جدید» اولین پلن را بسازید" />}>
        {plans.map((p: any) => {
          const on = sellableFeatures().filter((f) => planFeatureOn(p, f.key)).length;
          return (
            <tr key={p.id}>
              <td className="font-semibold">{p.name}
                {p.description && <div className="text-xs text-muted">{p.description}</div>}</td>
              <td>{catName(p.categoryId)}</td>
              <td className="num">{toFaDigits(fmt(p.durationDays ?? 0))}</td>
              <td className="col-money">{p.priceRial
                ? <Money value={toFaDigits(fmt(p.priceRial))} unit="ریال" />
                : <Badge tone="success"><T>رایگان</T></Badge>}</td>
              <td className="num">{toFaDigits(fmt(p.maxUsers ?? 0))}</td>
              <td className="num">{toFaDigits(fmt(p.maxProposals ?? 0))}</td>
              <td className="num">{toFaDigits(fmt(p.freeProposalCount ?? 0))}</td>
              <td className="num">{toFaDigits(fmt(p.maxBudgets ?? 1))}</td>
              <td><Badge tone="accent">{SUBJECT_LABEL[p.subjectType ?? 'both'] ?? p.subjectType}</Badge></td>
              <td>{p.workflowEnabled !== false
                ? <Badge tone="success" dot><T>فعال</T></Badge>
                : <Badge><T>غیرفعال</T></Badge>}</td>
              <td className="num">{toFaDigits(on)} / {toFaDigits(sellableFeatures().length)}</td>
              <td>
                <Switch checked={p.isActive !== false} onChange={(v) => {
                  if (live()) { void server(toast, () => savePlanServer({ ...p, isActive: v }), v ? `پلن «${p.name}» فعال شد.` : `پلن «${p.name}» غیرفعال شد.`); return; }
                  commit((d: any) => {
                    d.licensePlans = (d.licensePlans ?? []).map((x: any) => (x.id === p.id ? { ...x, isActive: v } : x));
                  });
                  toast(v ? `پلن «${p.name}» فعال شد.` : `پلن «${p.name}» غیرفعال شد.`, 'info');
                }} />
              </td>
              <td>
                <div className="flex gap-1">
                  <Button size="sm" variant="soft" icon="edit" onClick={() => setEdit({ ...emptyPlan(cats[0]?.id ?? ''), ...p })}><T>ویرایش</T></Button>
                  <Button size="sm" variant="ghost" icon="trash" onClick={() => setDel(p)} aria-label="حذف پلن" />
                </div>
              </td>
            </tr>
          );
        })}
      </Table>

      <PlanEditor plan={edit} cats={cats} onClose={() => setEdit(null)} onSave={save} />

      <ConfirmDelete
        target={del} onClose={() => setDel(null)}
        title="حذف پلن"
        message={del ? `پلن «${del.name}» حذف شود؟` : ''}
        blocked={del && usedBy(del.id) > 0
          ? `این پلن روی ${toFaDigits(fmt(usedBy(del.id)))} لایسنس صادرشده نشسته است. اول آن لایسنس‌ها را به پلن دیگری ببرید یا پلن را غیرفعال کنید.`
          : ''}
        onConfirm={() => {
          if (live()) { void server(toast, () => savePlanServer({ ...del, isActive: false }), `پلن «${del.name}» غیرفعال شد (پلنِ دارای لایسنس حذف نمی‌شود).`); setDel(null); return; }
          commit((d: any) => { d.licensePlans = (d.licensePlans ?? []).filter((x: any) => x.id !== del.id); });
          toast(`پلن «${del.name}» حذف شد.`, 'success'); setDel(null);
        }} />
    </Card>
  );
}

/** ویرایشگر پلن — همان فیلدهای دمو، به‌اضافهٔ شبکهٔ قابلیت‌ها. */
function PlanEditor({ plan, cats, onClose, onSave }: {
  plan: any; cats: any[]; onClose: () => void; onSave: (p: any) => void;
}) {
  const [draft, setDraft] = useState<any>(null);
  const cur = draft && plan && draft.__k === plan.id ? draft : (plan ? { ...plan, __k: plan.id } : null);
  const set = (p: any) => setDraft({ ...cur, ...p });
  const toggleFeature = (key: string) =>
    set({ features: { ...(cur.features ?? {}), [key]: !planFeatureOn(cur, key) } });
  const close = () => { setDraft(null); onClose(); };

  return (
    <Modal open={!!plan} onClose={close} wide title={plan?.id ? `ویرایش پلن «${plan.name}»` : 'پلن جدید'}
      footer={<>
        <Button variant="primary" icon="check" onClick={() => { onSave(cur); setDraft(null); }}><T>ذخیرهٔ پلن</T></Button>
        <Button variant="soft" onClick={close}><T>انصراف</T></Button>
      </>}>
      {cur && (
        <div className="grid gap-3">
          <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
            <Field label="نام پلن"><Input value={cur.name ?? ''} onChange={(e) => set({ name: e.target.value })} placeholder="مثلاً حرفه‌ای" /></Field>
            <Field label="دسته‌بندی نوع طرح">
              <Select value={cur.categoryId ?? ''} onChange={(e) => set({ categoryId: e.target.value })}>
                <option value="">—</option>
                {cats.map((c: any) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </Select>
            </Field>
            <Field label="مدت اعتبار (روز)">
              <Input ltr inputMode="numeric" value={cur.durationDays} onChange={(e) => set({ durationDays: e.target.value })} />
            </Field>
            <Field label="قیمت (ریال)" hint="صفر یعنی رایگان">
              <Input ltr inputMode="numeric" value={cur.priceRial} onChange={(e) => set({ priceRial: e.target.value })} />
            </Field>
            <Field label="سقف تعداد کاربر">
              <Input ltr inputMode="numeric" value={cur.maxUsers} onChange={(e) => set({ maxUsers: e.target.value })} />
            </Field>
            <Field label="سقف تعداد طرح">
              <Input ltr inputMode="numeric" value={cur.maxProposals} onChange={(e) => set({ maxProposals: e.target.value })} />
            </Field>
            <Field label="طرح رایگان همراه">
              <Input ltr inputMode="numeric" value={cur.freeProposalCount} onChange={(e) => set({ freeProposalCount: e.target.value })} />
            </Field>
            <Field label="تعداد بودجهٔ سالانه" hint="هر بودجه = یک سال مالی؛ با روشن‌بودن «بودجهٔ سالانه»">
              <Input ltr inputMode="numeric" value={cur.maxBudgets ?? 1} onChange={(e) => set({ maxBudgets: e.target.value })} />
            </Field>
            <Field label="قابل خرید برای">
              <Select value={cur.subjectType ?? 'both'} onChange={(e) => set({ subjectType: e.target.value })}>
                <option value="both">سازمان و کاربر مستقل</option>
                <option value="organization">فقط سازمان</option>
                <option value="user">فقط کاربر مستقل</option>
              </Select>
            </Field>
          </div>

          <Field label="توضیح کوتاه (اختیاری)">
            <Input value={cur.description ?? ''} onChange={(e) => set({ description: e.target.value })} />
          </Field>

          <div className="flex gap-4 flex-wrap">
            <Switch checked={cur.workflowEnabled !== false} onChange={(v) => set({ workflowEnabled: v })} label="گردش‌کار تأیید فعال باشد" />
            <Switch checked={cur.isActive !== false} onChange={(v) => set({ isActive: v })} label="پلن فعال است (در فهرست خرید دیده می‌شود)" />
          </div>

          {/* ── کلیدهای قابلیت ── */}
          <div>
            <SectionTitle icon="lock" title="قابلیت‌های همراه این پلن"
              sub="قابلیت پایه با هر پلنی باز است و کلید ندارد؛ بقیه فقط اگر اینجا روشن شوند با پلن می‌آیند"
              action={
                <div className="flex gap-1">
                  <Button size="sm" variant="soft" onClick={() => set({
                    features: Object.fromEntries(sellableFeatures().map((f) => [f.key, true])),
                  })}><T>روشن‌کردن همه</T></Button>
                  <Button size="sm" variant="ghost" onClick={() => set({ features: {} })}><T>خاموش‌کردن همه</T></Button>
                </div>
              } />
            <div className="grid gap-1" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(250px, 1fr))' }}>
              {ORG_FEATURES.map((f) => {
                const on = planFeatureOn(cur, f.key);
                return (
                  <div key={f.key} className="glass-sm p-2 flex items-center gap-2" style={{ opacity: on ? 1 : 0.62 }}>
                    <span style={{ color: 'rgb(var(--accent))' }}><Icon name={f.icon} size={17} /></span>
                    <span style={{ flex: 1, minWidth: 0 }}>
                      <span className="font-semibold text-sm" style={{ display: 'block' }}>{f.label}</span>
                      <span className="text-faint" style={{ fontSize: 11 }}>{f.grantable ? f.key : 'قابلیت پایه'}</span>
                    </span>
                    {f.grantable
                      ? <Switch checked={on} onChange={() => toggleFeature(f.key)} ariaLabel={`${on ? 'خاموش کردن' : 'روشن کردن'} ${f.label}`} />
                      : <span className="text-faint" style={{ fontSize: 11 }}><T>همیشه باز</T></span>}
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      )}
    </Modal>
  );
}


/* ══════════ ۳) دسته‌بندی نوع طرح ══════════ */

function CategoriesTab({ db, commit, toast }: { db: any; commit: any; toast: any }) {
  const cats = db.planCategories ?? [];
  const [edit, setEdit] = useState<any>(null);
  const [del, setDel] = useState<any>(null);
  const planCount = (id: string) => (db.licensePlans ?? []).filter((p: any) => p.categoryId === id).length;

  const save = (c: any) => {
    const name = String(c.name ?? '').trim();
    if (!name) { toast('نام دسته‌بندی را وارد کنید.', 'error'); return; }
    if (cats.some((x: any) => x.name === name && x.id !== c.id)) { toast('این دسته‌بندی از قبل وجود دارد.', 'error'); return; }
    if (live()) {
      if (c.id) { toast(NOT_ON_SERVER, 'info'); return; }
      void server(toast, () => addCategoryServer(name, c.description), `دسته‌بندی «${name}» ایجاد شد.`).then((ok) => ok && setEdit(null));
      return;
    }
    commit((d: any) => {
      const list = d.planCategories ?? [];
      d.planCategories = c.id
        ? list.map((x: any) => (x.id === c.id ? { ...x, name, description: c.description } : x))
        : [...list, { id: `c${Date.now()}`, name, description: c.description ?? '' }];
    });
    setEdit(null); toast(c.id ? 'دسته‌بندی به‌روز شد.' : `دسته‌بندی «${name}» ایجاد شد.`, 'success');
  };

  return (
    <Card>
      <SectionTitle icon="layers" title="دسته‌بندی نوع طرح"
        sub="مثلاً تولیدی، خدماتی، کشاورزی — هنگام تعریف پلن یکی از این‌ها انتخاب می‌شود"
        action={<Button variant="primary" icon="plus"
          onClick={() => setEdit({ id: '', name: '', description: '' })}><T>دستهٔ جدید</T></Button>} />

      <Table nowrapHead head={['نام دسته', 'شرح', 'تعداد پلن', 'عملیات']}
        empty={<Empty icon="layers" title="دسته‌ای تعریف نشده" />}>
        {cats.map((c: any) => (
          <tr key={c.id}>
            <td className="font-semibold">{c.name}</td>
            <td className="text-sm text-muted">{c.description || '—'}</td>
            <td className="num">{toFaDigits(fmt(planCount(c.id)))}</td>
            <td>
              <div className="flex gap-1">
                <Button size="sm" variant="soft" icon="edit" onClick={() => setEdit({ ...c })}><T>ویرایش</T></Button>
                <Button size="sm" variant="ghost" icon="trash" onClick={() => setDel(c)} aria-label="حذف دسته" />
              </div>
            </td>
          </tr>
        ))}
      </Table>

      <SimpleEditor item={edit} onClose={() => setEdit(null)} onSave={save}
        title={edit?.id ? 'ویرایش دسته‌بندی' : 'دسته‌بندی جدید'}
        fields={[
          { key: 'name', label: 'نام دسته‌بندی', placeholder: 'مثلاً تولیدی' },
          { key: 'description', label: 'توضیح (اختیاری)' },
        ]} />

      <ConfirmDelete target={del} onClose={() => setDel(null)} title="حذف دسته‌بندی"
        message={del ? `دستهٔ «${del.name}» حذف شود؟` : ''}
        blocked={del && planCount(del.id) > 0
          ? `${toFaDigits(fmt(planCount(del.id)))} پلن به این دسته وصل‌اند. اول دستهٔ آن‌ها را عوض کنید.`
          : ''}
        onConfirm={() => {
          if (live()) { toast(NOT_ON_SERVER, 'info'); setDel(null); return; }
          commit((d: any) => { d.planCategories = (d.planCategories ?? []).filter((x: any) => x.id !== del.id); });
          toast('دسته‌بندی حذف شد.', 'success'); setDel(null);
        }} />
    </Card>
  );
}


/* ══════════ ۴) کدهای تخفیف ══════════ */

function DiscountsTab({ db, commit, toast }: { db: any; commit: any; toast: any }) {
  const codes = db.discountCodes ?? [];
  const [edit, setEdit] = useState<any>(null);
  const [del, setDel] = useState<any>(null);

  const save = (c: any) => {
    const code = String(c.code ?? '').trim().toUpperCase();
    if (!code) { toast('کد تخفیف را وارد کنید.', 'error'); return; }
    if (codes.some((x: any) => x.code === code && x.id !== c.id)) { toast('این کد از قبل وجود دارد.', 'error'); return; }
    const value = Math.max(0, num(c.value));
    if (c.discountType === 'percent' && value > 100) { toast('تخفیف درصدی نمی‌تواند بیش از ۱۰۰ باشد.', 'error'); return; }
    const rec = {
      ...c, code, value,
      maxUses: c.maxUses === '' || c.maxUses == null ? null : Math.max(0, num(c.maxUses)),
      usedCount: Math.max(0, num(c.usedCount)),
      validUntilISO: c.validUntilISO || null,
    };
    if (live()) {
      if (c.id) { toast(NOT_ON_SERVER, 'info'); return; }
      void server(toast, () => addDiscountServer(rec), `کد تخفیف «${code}» ایجاد شد.`).then((ok) => ok && setEdit(null));
      return;
    }
    commit((d: any) => {
      const list = d.discountCodes ?? [];
      d.discountCodes = rec.id
        ? list.map((x: any) => (x.id === rec.id ? rec : x))
        : [...list, { ...rec, id: `d${Date.now()}` }];
    });
    setEdit(null); toast(c.id ? `کد «${code}» به‌روز شد.` : `کد تخفیف «${code}» ایجاد شد.`, 'success');
  };

  return (
    <Card>
      <SectionTitle icon="percent" title="کدهای تخفیف"
        sub={`${toFaDigits(fmt(codes.length))} کد — روی خرید و روی اعطای دستی، هر دو اعمال می‌شود`}
        action={<Button variant="primary" icon="plus"
          onClick={() => setEdit(emptyDiscount())}><T>کد جدید</T></Button>} />

      <Table nowrapHead head={['کد', 'نوع', 'مقدار', 'استفاده / سقف', 'اعتبار تا', 'وضعیت', 'عملیات']}
        empty={<Empty icon="percent" title="کدی تعریف نشده" />}>
        {codes.map((c: any) => (
          <tr key={c.id}>
            <td className="en num font-semibold">{c.code}</td>
            <td>{c.discountType === 'percent' ? 'درصدی' : 'مبلغ ثابت'}</td>
            <td className="col-money">{c.discountType === 'percent'
              ? <span className="num">{toFaDigits(fmt(c.value ?? 0))}٪</span>
              : <Money value={toFaDigits(fmt(c.value ?? 0))} unit="ریال" />}</td>
            <td className="num">{toFaDigits(fmt(c.usedCount ?? 0))} / {c.maxUses ? toFaDigits(fmt(c.maxUses)) : '∞'}</td>
            <td className="num">{c.validUntilISO ? toJalali(c.validUntilISO) : '—'}</td>
            <td>
              <Switch checked={c.isActive !== false} onChange={(v) => {
                if (live()) { toast(NOT_ON_SERVER, 'info'); return; }
                commit((d: any) => {
                  d.discountCodes = (d.discountCodes ?? []).map((x: any) => (x.id === c.id ? { ...x, isActive: v } : x));
                });
                toast(v ? `کد «${c.code}» فعال شد.` : `کد «${c.code}» غیرفعال شد.`, 'info');
              }} />
            </td>
            <td>
              <div className="flex gap-1">
                <Button size="sm" variant="soft" icon="edit"
                  onClick={() => setEdit({ ...emptyDiscount(), ...c, maxUses: c.maxUses ?? '', validUntilISO: c.validUntilISO ?? '' })}><T>ویرایش</T></Button>
                <Button size="sm" variant="ghost" icon="trash" onClick={() => setDel(c)} aria-label="حذف کد" />
              </div>
            </td>
          </tr>
        ))}
      </Table>

      <DiscountEditor code={edit} onClose={() => setEdit(null)} onSave={save} />

      <ConfirmDelete target={del} onClose={() => setDel(null)} title="حذف کد تخفیف"
        message={del ? `کد «${del.code}» حذف شود؟ اگر فقط می‌خواهید دیگر کار نکند، غیرفعالش کنید.` : ''}
        onConfirm={() => {
          if (live()) { toast(NOT_ON_SERVER, 'info'); setDel(null); return; }
          commit((d: any) => { d.discountCodes = (d.discountCodes ?? []).filter((x: any) => x.id !== del.id); });
          toast('کد تخفیف حذف شد.', 'success'); setDel(null);
        }} />
    </Card>
  );
}

function DiscountEditor({ code, onClose, onSave }: { code: any; onClose: () => void; onSave: (c: any) => void }) {
  const [draft, setDraft] = useState<any>(null);
  const cur = draft && code && draft.__k === code.id ? draft : (code ? { ...code, __k: code.id } : null);
  const set = (p: any) => setDraft({ ...cur, ...p });
  const close = () => { setDraft(null); onClose(); };

  return (
    <Modal open={!!code} onClose={close} title={code?.id ? `ویرایش کد «${code.code}»` : 'کد تخفیف جدید'}
      footer={<>
        <Button variant="primary" icon="check" onClick={() => { onSave(cur); setDraft(null); }}><T>ذخیرهٔ کد</T></Button>
        <Button variant="soft" onClick={close}><T>انصراف</T></Button>
      </>}>
      {cur && (
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))' }}>
          <Field label="کد"><Input ltr value={cur.code ?? ''} onChange={(e) => set({ code: e.target.value.toUpperCase() })} placeholder="SUMMER25" /></Field>
          <Field label="نوع تخفیف">
            <Select value={cur.discountType} onChange={(e) => set({ discountType: e.target.value })}>
              <option value="percent">درصدی</option>
              <option value="fixed">مبلغ ثابت (ریال)</option>
            </Select>
          </Field>
          <Field label={cur.discountType === 'percent' ? 'مقدار (٪)' : 'مقدار (ریال)'}>
            <Input ltr inputMode="numeric" value={cur.value} onChange={(e) => set({ value: e.target.value })} />
          </Field>
          <Field label="سقف استفاده" hint="خالی یعنی نامحدود">
            <Input ltr inputMode="numeric" value={cur.maxUses} onChange={(e) => set({ maxUses: e.target.value })} />
          </Field>
          <Field label="اعتبار تا" hint="خالی یعنی بی‌انقضا">
            <DatePicker value={cur.validUntilISO ?? ''} onChange={(iso) => set({ validUntilISO: iso })}
              ariaLabel="تاریخ پایان اعتبار کد تخفیف" />
          </Field>
          <div className="flex items-end"><Switch checked={cur.isActive !== false} onChange={(v) => set({ isActive: v })} label="فعال" /></div>
        </div>
      )}
    </Modal>
  );
}


/* ══════════ ابزارهای مشترک ══════════ */

function SimpleEditor({ item, title, fields, onClose, onSave }: {
  item: any; title: string; onClose: () => void; onSave: (v: any) => void;
  fields: { key: string; label: string; placeholder?: string }[];
}) {
  const [draft, setDraft] = useState<any>(null);
  const cur = draft && item && draft.__k === item.id ? draft : (item ? { ...item, __k: item.id } : null);
  const close = () => { setDraft(null); onClose(); };

  return (
    <Modal open={!!item} onClose={close} title={title}
      footer={<>
        <Button variant="primary" icon="check" onClick={() => { onSave(cur); setDraft(null); }}><T>ذخیره</T></Button>
        <Button variant="soft" onClick={close}><T>انصراف</T></Button>
      </>}>
      {cur && (
        <div className="grid gap-2">
          {fields.map((f) => (
            <Field key={f.key} label={f.label}>
              <Input value={cur[f.key] ?? ''} placeholder={f.placeholder}
                onChange={(e) => setDraft({ ...cur, [f.key]: e.target.value })} />
            </Field>
          ))}
        </div>
      )}
    </Modal>
  );
}

/** تأیید حذف. `blocked` که پر باشد، حذف را می‌بندد و *دلیلش* را
    می‌گوید — به‌جای اینکه دکمه بی‌صدا کار نکند. */
function ConfirmDelete({ target, title, message, blocked, onClose, onConfirm }: {
  target: any; title: string; message: string; blocked?: string; onClose: () => void; onConfirm: () => void;
}) {
  return (
    <Modal open={!!target} onClose={onClose} title={title}
      footer={blocked
        ? <Button variant="soft" onClick={onClose}><T>باشد</T></Button>
        : <>
          <Button variant="danger" icon="trash" onClick={onConfirm}><T>حذف</T></Button>
          <Button variant="soft" onClick={onClose}><T>انصراف</T></Button>
        </>}>
      {blocked ? <Note tone="warning">{blocked}</Note> : <div className="text-sm">{message}</div>}
    </Modal>
  );
}


/* ══════════ ۵) نرخ‌گذاری افزودنی‌ها (سوپرادمین) ══════════
   این صفحه «قیمت‌نامه» است: مشتری در صفحهٔ خرید همین اعداد را می‌بیند و
   محاسبهٔ زنده روی همین‌ها انجام می‌شود.

   ⚠️ تا دیروز این پنل فقط به استور مرورگرِ *خودِ سوپرادمین* می‌نوشت،
   در حالی که بالای صفحه ادعا می‌کرد «فوری روی همهٔ سازمان‌ها اثر
   می‌گذارد». مشتری هیچ‌وقت این عددها را نمی‌دید و چون نرخِ همهٔ
   قابلیت‌ها صفر می‌ماند، صفحهٔ خرید همه را «رایگان» نشان می‌داد —
   ریشهٔ همان تناقضِ «در خرید فعال، در منو قفل». حالا روی
   `PUT /entitlements/rates` می‌نشیند. */
/* ══════════ صف تأیید خرید (فقط حالت سرور) ══════════
   پس از پرداخت موفق، درخواست «در انتظار تأیید سوپرادمین» می‌ماند و تا تأیید نشود روی لایسنس
   اعمال نمی‌شود (backend licensing.approve_purchase_request). پیش‌تر این صف در رابط نبود و
   سوپرادمین راهی برای فعال‌کردن خرید کاربرانِ پرداخت‌کرده نداشت. */
const REQ_STATUS: Record<string, [string, 'success' | 'warning' | 'danger' | 'default']> = {
  awaiting_payment: ['در انتظار پرداخت', 'default'],
  awaiting_approval: ['پرداخت‌شده — در انتظار تأیید', 'warning'],
  approved: ['تأییدشده', 'success'],
  rejected: ['ردشده', 'danger'],
  cancelled: ['لغوشده', 'danger'],
};

function cartSummary(r: AdminPurchaseRow): string {
  if (!r.cart) return r.planName ? (r.planName.startsWith('پلن') ? r.planName : `پلن ${r.planName}`) : '—';
  const s = r.cart.selection as Record<string, any>; const u = r.cart.units ?? {};
  const parts: string[] = [];
  const feats: string[] = Array.isArray(s.features) ? s.features : [];
  for (const k of feats) parts.push(k === 'budget' ? 'ماژول بودجهٔ سالانه' : (ORG_FEATURES.find((f) => f.key === k)?.label ?? k));
  if (s.proposals) parts.push(`${s.proposals} طرح`);
  if (s.users) parts.push(`${s.users} کاربر`);
  if (s.budgetBudgets) parts.push(`${s.budgetBudgets} بودجهٔ سالانهٔ اضافه`);
  if (u.budgetUsers) parts.push(`${u.budgetUsers} کاربر بودجه`);
  if (u.budgetCalcs) parts.push(`${u.budgetCalcs} محاسبهٔ بودجه`);
  if (u.budgetExports) parts.push(`${u.budgetExports} خروجی بودجه`);
  return toFaDigits(parts.join('، ') || '—');
}

function PurchaseQueueTab({ toast }: { toast: (m: string, tone?: any) => void }) {
  const [rows, setRows] = useState<AdminPurchaseRow[]>([]);
  const [filter, setFilter] = useState('open');
  const [busy, setBusy] = useState('');
  const [err, setErr] = useState('');
  const [reason, setReason] = useState('');
  const load = () => (filter === 'open'
    ? Promise.all([adminRequestsAny('awaiting_approval'), adminRequestsAny('awaiting_payment')]).then(([a, b]) => [...a, ...b])
    : adminRequestsAny(filter || undefined))
    .then((x) => { setRows(x); setErr(''); }).catch((e) => setErr(String(e?.message ?? e)));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { load(); }, [filter]);
  /* درخواستِ «در انتظار پرداخت» با «تأیید پرداخت دستی» فعال می‌شود (کارت‌به‌کارت یا فاکتور)؛
     شمارهٔ رسید در همان کادر یادداشت نوشته می‌شود و در ممیزی می‌ماند. */
  const decide = async (r: AdminPurchaseRow, approve: boolean) => {
    const manual = approve && r.status === 'awaiting_payment';
    if ((manual || !approve) && !reason.trim()) {
      toast(manual ? 'شمارهٔ رسید یا توضیح پرداخت را در کادر یادداشت بنویسید.' : 'دلیل رد را بنویسید.', 'error');
      return;
    }
    setBusy(r.id);
    try {
      await decideAny(r.id, approve, (manual || !approve) ? reason.trim() : undefined, manual);
      setReason('');
      toast(approve ? 'خرید تأیید و روی لایسنس اعمال شد' : 'درخواست رد شد', approve ? 'success' : 'info');
      await load();
    } catch (e: any) { toast(String(e?.message ?? e), 'error'); } finally { setBusy(''); }
  };
  return (
    <Card>
      <SectionTitle icon="clock" title="درخواست‌های خرید"
        sub="خرید پلن، طرح/کاربر اضافه و ماژول بودجه پس از پرداخت اینجا می‌آید؛ با تأیید شما روی لایسنس فعال می‌شود" />
      <div className="flex gap-2 items-end mb-2 flex-wrap">
        <Field label="وضعیت">
          <Select value={filter} onChange={(e: any) => setFilter(e.target.value)}>
            <option value="open">همهٔ درخواست‌های باز</option>
            <option value="awaiting_approval">پرداخت‌شده — در انتظار تأیید</option>
            <option value="awaiting_payment">در انتظار پرداخت</option>
            <option value="approved">تأییدشده</option>
            <option value="rejected">ردشده</option>
            <option value="">همه</option>
          </Select>
        </Field>
        <Field label="یادداشت (رسید پرداخت دستی یا دلیل رد)">
          <Input value={reason} maxLength={300} onChange={(e: any) => setReason(e.target.value)} placeholder="مثلاً: رسید ۴۵۸۲۱۹" />
        </Field>
        <Button variant="ghost" icon="refresh" onClick={load}>به‌روزرسانی</Button>
      </div>
      {err && <Note tone="danger">{err}</Note>}
      <Table nowrapHead head={['تاریخ', 'سازمان', 'نوع', 'اقلام', 'مبلغ (ریال)', 'وضعیت', '']}
        empty={<Empty icon="card" title="درخواستی در این وضعیت نیست" />}>
        {rows.map((r) => {
          const [label, tone] = REQ_STATUS[r.status] ?? [r.status, 'default'];
          return (
            <tr key={r.id}>
              <td className="num">{r.createdAtISO ? toJalali(r.createdAtISO.slice(0, 10)) : '—'}</td>
              <td className="font-semibold">{r.orgName}</td>
              <td><Badge tone={r.requestType === 'addon' ? 'accent' : 'default'}>{r.requestType === 'addon' ? 'بستهٔ ارتقا' : r.requestType === 'renewal' ? 'تمدید' : 'پلن'}</Badge></td>
              <td className="text-sm" style={{ maxWidth: 320 }}>{cartSummary(r)}</td>
              <td className="num">{r.priceRial === null ? '—' : toFaDigits(fmt(r.priceRial))}</td>
              <td><Badge dot tone={tone}>{label}</Badge></td>
              <td>
                {(r.status === 'awaiting_approval' || r.status === 'awaiting_payment') && (
                  <div className="flex gap-1">
                    <Button size="sm" icon="check" disabled={busy === r.id} onClick={() => decide(r, true)}>
                      {r.status === 'awaiting_payment' ? 'تأیید پرداخت دستی و فعال‌سازی' : 'تأیید و فعال‌سازی'}
                    </Button>
                    <Button size="sm" variant="ghost" disabled={busy === r.id} onClick={() => decide(r, false)}>رد</Button>
                  </div>
                )}
              </td>
            </tr>
          );
        })}
      </Table>
    </Card>
  );
}

function AddOnRatesPanel() {
  const db = useAppStore((s) => s.db);
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);
  const [serverRates, setServerRates] = useState<AddOnRates | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!entitlementIsLive) return;
    void getRates().then((r) => setServerRates(r as AddOnRates | null)).catch(() => setServerRates(null));
  }, []);

  const rates: AddOnRates = entitlementIsLive && serverRates
    ? { ...DEFAULT_RATES, ...serverRates }
    : { ...DEFAULT_RATES, ...(db.addOnRates ?? {}) };

  /* یک مسیر ذخیره برای هر تغییر — تا حالت محلی و سرور هرگز واگرا نشوند. */
  const persist = (next: AddOnRates) => {
    commit((d: any) => { d.addOnRates = next; });
    if (!entitlementIsLive) return;
    setServerRates(next);
    setSaving(true);
    void putRates(next as unknown as Record<string, unknown>)
      .then((saved) => setServerRates({ ...DEFAULT_RATES, ...(saved as unknown as AddOnRates) }))
      .catch((e) => toast((e as Error)?.message || 'ذخیرهٔ نرخ روی سرور انجام نشد.', 'error'))
      .finally(() => setSaving(false));
  };

  const save = (patch: Partial<AddOnRates>) => persist({ ...rates, ...patch });
  const br = budgetRates(rates);
  const saveBudget = (patch: Partial<BudgetRates>) => persist({ ...rates, budget: { ...br, ...patch } });
  const num = (v: string) => Number(v) || 0;
  const setFeatureRate = (key: string, value: number) => {
    persist({ ...rates, features: { ...(rates.features ?? {}), [key]: value } });
  };

  return (
    <div className="grid gap-3">
      <Note tone={entitlementIsLive ? 'info' : 'warning'}>
        {entitlementIsLive
          ? <T>این نرخ‌ها روی سرور ذخیره می‌شوند و همان لحظه در صفحهٔ خرید همهٔ سازمان‌ها دیده می‌شوند. قابلیتی که نرخش صفر باشد، برای مشتری «قابل خرید» نیست.</T>
          : <T>حالت دادهٔ محلی — این نرخ‌ها فقط در همین مرورگر ذخیره می‌شوند و به مشتری نمی‌رسند.</T>}
      </Note>
      {saving && <div className="text-xs text-muted"><T>در حال ذخیره روی سرور…</T></div>}

      <Card>
        <SectionTitle icon="currency" title="نرخ پایه" sub="میلیون ریال، برای هر واحد در یک دورهٔ لایسنس" />
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}>
          <Field label="هر طرح اضافه" hint="سقف طرح‌های سازمان را یک واحد بالا می‌برد">
            <Input ltr inputMode="decimal" value={rates.proposal}
              onChange={(e) => save({ proposal: Number(e.target.value) || 0 })} />
          </Field>
          <Field label="هر کاربر اضافه" hint="یک صندلی به سازمان اضافه می‌کند">
            <Input ltr inputMode="decimal" value={rates.user}
              onChange={(e) => save({ user: Number(e.target.value) || 0 })} />
          </Field>
          <Field label="مالیات بر ارزش افزوده (٪)">
            <Input ltr inputMode="decimal" value={rates.vatPct ?? 0}
              onChange={(e) => save({ vatPct: Number(e.target.value) || 0 })} />
          </Field>
        </div>
      </Card>

      <Card>
        <SectionTitle icon="lock" title="نرخ هر ویژگی"
          sub="فقط قابلیت‌های قابل‌اعطا فروشی‌اند — قابلیت‌های پایه با هر لایسنسی باز است" />
        <Table nowrapHead head={['ویژگی', 'کلید', 'نرخ (میلیون ریال)', 'وضعیت']}>
          {sellableFeatures().map((f) => {
            const v = rates.features?.[f.key] ?? 0;
            return (
              <tr key={f.key}>
                <td className="font-semibold"><span className="flex items-center gap-2"><Icon name={f.icon} size={15} className="text-accent" />{f.label}</span></td>
                <td className="en text-xs text-muted">{f.key}</td>
                <td style={{ maxWidth: 140 }}>
                  <Input ltr inputMode="decimal" value={v} style={{ padding: '6px 9px' }}
                    onChange={(e) => setFeatureRate(f.key, Number(e.target.value) || 0)} />
                </td>
                {/* نرخ صفر یعنی «هنوز قیمت‌گذاری نشده»، نه «رایگان است».
                    برچسب قبلی («رایگان / غیرفعال») همان حرفی بود که
                    صفحهٔ خرید هم تکرار می‌کرد و مشتری را گمراه می‌کرد. */}
                <td>{v > 0
                  ? <Badge tone="success" dot><T>قابل فروش</T></Badge>
                  : <Badge tone="warning" dot><T>نرخ تعریف نشده — قابل خرید نیست</T></Badge>}</td>
              </tr>
            );
          })}
        </Table>
      </Card>

      {/* کورتکس پلاس — ماژول بودجه مثل طرح تجاری قیمت و سهمیه دارد. مبلغ فعال‌سازی = نرخ ویژگی «budget» بالا. */}
      <Card>
        <SectionTitle icon="wallet" title="ماژول بودجهٔ سالانه — سهمیه و نرخ"
          sub="مبلغ فعال‌سازی ماژول همان نرخ ویژگی «بودجهٔ سالانه» در جدول بالاست؛ این‌ها سهمیهٔ همراه و نرخ واحدهای اضافه‌اند (میلیون ریال)" />
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))' }}>
          <Field label="هر کاربر بودجهٔ اضافه" hint="یک نفر بیشتر می‌تواند نقش بودجه‌ای بگیرد">
            <Input ltr inputMode="decimal" value={br.user} onChange={(e) => saveBudget({ user: num(e.target.value) })} />
          </Field>
          <Field label="نرخ هر بستهٔ محاسبه">
            <Input ltr inputMode="decimal" value={br.calcPack} onChange={(e) => saveBudget({ calcPack: num(e.target.value) })} />
          </Field>
          <Field label="تعداد محاسبه در هر بسته" hint="هر اجرای محرک، متره یا محاسبهٔ کل = یک محاسبه">
            <Input ltr inputMode="numeric" value={br.calcPackSize} onChange={(e) => saveBudget({ calcPackSize: Math.max(1, Math.floor(num(e.target.value))) })} />
          </Field>
          <Field label="نرخ هر بستهٔ خروجی">
            <Input ltr inputMode="decimal" value={br.exportPack} onChange={(e) => saveBudget({ exportPack: num(e.target.value) })} />
          </Field>
          <Field label="تعداد خروجی در هر بسته" hint="هر فایل PDF یا اکسل = یک خروجی">
            <Input ltr inputMode="numeric" value={br.exportPackSize} onChange={(e) => saveBudget({ exportPackSize: Math.max(1, Math.floor(num(e.target.value))) })} />
          </Field>
        </div>
        <div className="text-sm font-semibold mt-3 mb-1"><T>سهمیهٔ همراهِ فعال‌سازی ماژول</T></div>
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))' }}>
          <Field label="کاربر بودجه">
            <Input ltr inputMode="numeric" value={br.included.users} onChange={(e) => saveBudget({ included: { ...br.included, users: Math.floor(num(e.target.value)) } })} />
          </Field>
          <Field label="محاسبه">
            <Input ltr inputMode="numeric" value={br.included.calcs} onChange={(e) => saveBudget({ included: { ...br.included, calcs: Math.floor(num(e.target.value)) } })} />
          </Field>
          <Field label="خروجی">
            <Input ltr inputMode="numeric" value={br.included.exports} onChange={(e) => saveBudget({ included: { ...br.included, exports: Math.floor(num(e.target.value)) } })} />
          </Field>
        </div>
        <Note tone="info"><T>تا پرداخت و تأیید درخواست خرید، هیچ سهمیه‌ای به لایسنس اضافه نمی‌شود. سقف‌ها روی سرور اعمال می‌شوند؛ با پایان سهمیه، محاسبه و خروجی بودجه متوقف و کاربر به «خرید و ارتقا» هدایت می‌شود.</T></Note>
      </Card>

      <Card>
        <SectionTitle icon="percent" title="تخفیف پلکانی" sub="از این تعداد به بالا، روی همان قلم اعمال می‌شود" />
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
          {(rates.volumeTiers ?? []).map((tier, i) => (
            <div key={i} className="glass-sm p-2 grid gap-2" style={{ gridTemplateColumns: '1fr 1fr' }}>
              <Field label="از تعداد">
                <Input ltr inputMode="numeric" value={tier.minQty} style={{ padding: '6px 9px' }}
                  onChange={(e) => save({ volumeTiers: (rates.volumeTiers ?? []).map((x, j) => (j === i ? { ...x, minQty: Number(e.target.value) || 0 } : x)) })} />
              </Field>
              <Field label="تخفیف (٪)">
                <Input ltr inputMode="decimal" value={tier.discountPct} style={{ padding: '6px 9px' }}
                  onChange={(e) => save({ volumeTiers: (rates.volumeTiers ?? []).map((x, j) => (j === i ? { ...x, discountPct: Number(e.target.value) || 0 } : x)) })} />
              </Field>
            </div>
          ))}
        </div>
        <div className="flex gap-2 mt-2">
          <Button size="sm" variant="soft" icon="plus"
            onClick={() => save({ volumeTiers: [...(rates.volumeTiers ?? []), { minQty: 100, discountPct: 20 }] })}><T>افزودن پله</T></Button>
          <Button size="sm" variant="ghost" icon="refresh"
            onClick={() => { persist({ ...DEFAULT_RATES }); toast('نرخ‌ها به پیش‌فرض برگشت.', 'info'); }}><T>بازگشت به پیش‌فرض</T></Button>
        </div>
      </Card>
    </div>
  );
}
