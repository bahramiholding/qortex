'use client';
import { CurrencyLive } from '@/components/live/CurrencyLive';
import { DATA_MODE } from '@/lib/api/client';
/* نرخ ارز — ویرایش دستی و اتصال API، هر دو از پنل سوپرادمین.

   ══ چه چیزی کم بود ══

   صفحه فقط یک جدول خواندنی بود. گزارش مالک: «مدیریت نرخ ارز به‌صورت
   دستی و اتصال API با رشتهٔ کد را نگذاشتی — قرار بود بدون کدنویسی،
   یا دستی یا با رشتهٔ کد API آپلود شود تا نرخ‌ها به‌روز شود».

   حالا هر سه هست:
     · ویرایش دستی هر نرخ (فقط سوپرادمین)
     · پیکربندی سرویس API — نشانی، رشتهٔ کلید، تناوب به‌روزرسانی
     · «به‌روزرسانی همین حالا» که از همان سرویس می‌خواند

   ══ قاعدهٔ اولویت ══

   نرخِ دستی همیشه بر نرخِ API مقدم است. دلیلش این است که وقتی
   سوپرادمین عددی را دستی می‌گذارد، تصمیم گرفته — و یک سرویس بیرونی
   نباید نیم‌ساعت بعد بی‌صدا رویش بنویسد. هر نرخ منبعش را نشان می‌دهد
   تا معلوم باشد کدام از کجا آمده. */
import { T } from '@/components/ui/T';
import { useMemo, useState } from 'react';
import {
  Badge, Button, Card, Empty, Field, Input, Modal, Note, SectionTitle,
  Select, StatCard, Switch, Table,
} from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useSession } from '@/lib/store/app-store';
import { fmt, fmtDec, toFaDigits, toJalali } from '@/lib/format';
import { HBar, ChartFrame } from '@/components/charts';
import { ChartControls, DEFAULT_CHART_VIEW, applyChartView } from '@/components/charts/ChartControls';

interface Currency {
  code: string; name: string; rialRate?: number; isBase?: boolean;
  source?: string; updatedAtISO?: string;
}

interface FxConfig {
  provider?: string; endpoint?: string; apiKey?: string;
  autoRefresh?: boolean; refreshHours?: number;
  lastSyncISO?: string; lastError?: string;
}

/** منبع نرخ به فارسی — «دستی» یعنی سوپرادمین خودش گذاشته. */
const SOURCE_FA = (s?: string) => {
  const v = (s ?? '').toLowerCase();
  if (v.includes('manual') || v.includes('دستی')) return 'دستی';
  if (v.includes('api')) return 'سرویس API';
  return s || '—';
};
const isManual = (c: Currency) => SOURCE_FA(c.source) === 'دستی';

/* حالت api نسخهٔ متصل به سرور را نشان می‌دهد؛ این نسخهٔ محلی فقط برای دموست. */
export default function CurrencyPage() {
  return DATA_MODE === 'api' ? <CurrencyLive /> : <CurrencyPageLocal />;
}

function CurrencyPageLocal() {
  const db = useAppStore((s) => s.db);
  const session = useSession();
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);

  const isSuper = session?.role === 'super_admin';
  const list: Currency[] = db.currencies ?? [];
  const fx: FxConfig = db.fxConfig ?? {};

  const [edit, setEdit] = useState<Currency | null>(null);
  const [rate, setRate] = useState('');
  const [cfgOpen, setCfgOpen] = useState(false);
  const [draft, setDraft] = useState<FxConfig | null>(null);
  const [syncing, setSyncing] = useState(false);

  // مبدل سریع
  const [amount, setAmount] = useState('1000000000');
  const [from, setFrom] = useState('IRR');
  const [to, setTo] = useState('USD');

  /* بند ۱۶٫۳ — قبلاً `slice(0, 8)` بود: ارزهای بعد از هشتمی بی‌صدا از
     نمودار حذف می‌شدند و کاربر خبر نداشت. حالا کنترل مشترک تصمیم
     می‌گیرد و «چند از چند» را هم نشان می‌دهد. `kind` منبع نرخ است
     (دستی/خودکار) تا فیلتر نوع معنا داشته باشد. */
  const chart = list.filter((c) => !c.isBase && c.rialRate)
    .map((c) => ({
      name: c.name, value: c.rialRate as number,
      at: c.updatedAtISO ?? '', kind: isManual(c) ? 'دستی' : 'خودکار',
    }));
  const [chartView, setChartView] = useState(DEFAULT_CHART_VIEW);

  const manualCount = list.filter(isManual).length;

  const converted = useMemo(() => {
    const a = Number(String(amount).replace(/[^\d.]/g, '')) || 0;
    const rateOf = (code: string) => {
      const c = list.find((x) => x.code === code);
      if (!c) return 0;
      return c.isBase ? 1 : (c.rialRate ?? 0);
    };
    const rf = rateOf(from); const rt = rateOf(to);
    if (!rf || !rt) return null;
    return (a * rf) / rt;
  }, [amount, from, to, list]);

  const saveRate = () => {
    if (!edit) return;
    const v = Number(String(rate).replace(/[^\d.]/g, '')) || 0;
    if (v <= 0) { toast('نرخ باید بزرگ‌تر از صفر باشد.', 'error'); return; }
    commit((d: any) => {
      d.currencies = (d.currencies ?? []).map((c: Currency) =>
        (c.code === edit.code
          ? { ...c, rialRate: v, source: 'manual', updatedAtISO: new Date().toISOString().slice(0, 10) }
          : c));
    });
    setEdit(null);
    toast(`نرخ ${edit.code} دستی ثبت شد — بر نرخ API مقدم است.`, 'success');
  };

  /* به‌روزرسانی از سرویس. نرخ‌های دستی دست‌نخورده می‌مانند — اگر
     رویشان می‌نوشتیم، تصمیم سوپرادمین بی‌صدا پاک می‌شد. */
  const syncNow = async () => {
    if (!fx.endpoint?.trim() || !fx.apiKey?.trim()) {
      toast('اول نشانی سرویس و رشتهٔ کلید را تنظیم کنید.', 'error');
      setCfgOpen(true); setDraft({ ...fx }); return;
    }
    setSyncing(true);
    try {
      const res = await fetch(fx.endpoint, { headers: { Authorization: `Bearer ${fx.apiKey}` } });
      if (!res.ok) throw new Error(`سرویس پاسخ ${res.status} داد`);
      const data = await res.json() as Record<string, unknown>;
      /* شکل پاسخ سرویس‌ها یکی نیست؛ دو شکل رایج پذیرفته می‌شود:
         {rates:{USD:...}} و {USD:...} */
      const rates = (data.rates ?? data) as Record<string, unknown>;
      let n = 0;
      commit((d: any) => {
        d.currencies = (d.currencies ?? []).map((c: Currency) => {
          if (c.isBase || isManual(c)) return c;
          const v = Number(rates[c.code]);
          if (!v || Number.isNaN(v)) return c;
          n += 1;
          return { ...c, rialRate: v, source: 'api', updatedAtISO: new Date().toISOString().slice(0, 10) };
        });
        d.fxConfig = { ...(d.fxConfig ?? {}), lastSyncISO: new Date().toISOString(), lastError: '' };
      });
      toast(n ? `${toFaDigits(n)} نرخ از سرویس به‌روز شد. نرخ‌های دستی دست‌نخورده ماندند.` : 'سرویس پاسخ داد ولی نرخ تازه‌ای نداشت.', n ? 'success' : 'info');
    } catch (e) {
      const msg = e instanceof Error ? e.message : 'اتصال به سرویس ممکن نشد';
      commit((d: any) => { d.fxConfig = { ...(d.fxConfig ?? {}), lastError: msg }; });
      toast(`به‌روزرسانی نشد — ${msg}`, 'error');
    } finally { setSyncing(false); }
  };

  return (
    <div className="grid gap-3">
      <PageHeader icon="currency" title="نرخ ارز و طلا"
        sub="واحد پایه: ریال — هر واحد چند ریال است"
        action={isSuper ? (
          <div className="flex gap-1 flex-wrap">
            <Button variant="soft" icon="settings" onClick={() => { setDraft({ ...fx }); setCfgOpen(true); }}>
              <T>تنظیم سرویس API</T></Button>
            <Button variant="primary" icon="refresh" loading={syncing} onClick={() => void syncNow()}>
              <T>به‌روزرسانی همین حالا</T></Button>
          </div>
        ) : undefined} />

      {!isSuper && (
        <Note tone="info"><T>این نرخ‌ها فقط توسط مدیر پلتفرم قابل ویرایش‌اند.</T></Note>
      )}

      {isSuper && (
        <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
          <StatCard icon="currency" label="ارز تعریف‌شده" value={toFaDigits(fmt(list.length))} />
          <StatCard icon="edit" label="نرخ دستی" value={toFaDigits(fmt(manualCount))} tone="accent"
            sub="بر نرخ API مقدم است" />
          <StatCard icon="cpu" label="سرویس API"
            value={fx.endpoint ? 'تنظیم شده' : 'تنظیم نشده'}
            tone={fx.endpoint ? 'success' : 'warning'} />
          <StatCard icon="clock" label="آخرین همگام‌سازی"
            value={fx.lastSyncISO ? toJalali(fx.lastSyncISO) : '—'}
            tone={fx.lastError ? 'danger' : 'accent'}
            sub={fx.lastError ? 'آخرین تلاش ناموفق' : undefined} />
        </div>
      )}

      {isSuper && fx.lastError && (
        <Note tone="danger"><b><T>آخرین به‌روزرسانی ناموفق بود:</T></b> {fx.lastError}</Note>
      )}

      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(320px, 100%), 1fr))' }}>
        <Card>
          <SectionTitle icon="currency" title="نرخ ارزها نسبت به ریال"
            sub={isSuper ? 'نرخ دستی همیشه بر نرخ سرویس مقدم است' : undefined} />
          <Table nowrapHead head={isSuper
            ? ['ارز', 'کد', '۱ واحد = چند ریال', 'منبع', 'آخرین تغییر', 'عملیات']
            : ['ارز', 'کد', '۱ واحد = چند ریال', 'منبع', 'آخرین تغییر']}
            empty={<Empty icon="currency" title="نرخی ثبت نشده" />}>
            {list.map((c) => (
              <tr key={c.code}>
                <td className="font-semibold">{c.name}
                  {c.isBase && <Badge tone="accent"><T>مبنا</T></Badge>}</td>
                <td className="en num text-muted">{c.code}</td>
                <td className="num">{c.isBase ? toFaDigits(1) : toFaDigits(fmt(c.rialRate ?? 0))}</td>
                <td>
                  <Badge tone={isManual(c) ? 'accent' : c.isBase ? 'default' : 'success'}>
                    {c.isBase ? 'واحد پایه' : SOURCE_FA(c.source)}
                  </Badge>
                </td>
                <td className="num text-muted">{c.updatedAtISO ? toJalali(c.updatedAtISO) : '—'}</td>
                {isSuper && (
                  <td>
                    {!c.isBase && (
                      <Button size="sm" variant="soft" icon="edit"
                        onClick={() => { setEdit(c); setRate(String(c.rialRate ?? '')); }}>
                        <T>ویرایش دستی</T></Button>
                    )}
                  </td>
                )}
              </tr>
            ))}
          </Table>
        </Card>

        <div className="grid gap-3" style={{ alignContent: 'start' }}>
          <Card>
            <SectionTitle icon="trend" title="تبدیل سریع" />
            <div className="grid gap-2">
              <Field label="مبلغ">
                <Input ltr inputMode="numeric" value={amount} onChange={(e) => setAmount(e.target.value)} />
              </Field>
              <div className="grid gap-2" style={{ gridTemplateColumns: '1fr 1fr' }}>
                <Field label="از">
                  <Select value={from} onChange={(e) => setFrom(e.target.value)}>
                    {list.map((c) => <option key={c.code} value={c.code}>{c.code}</option>)}
                  </Select>
                </Field>
                <Field label="به">
                  <Select value={to} onChange={(e) => setTo(e.target.value)}>
                    {list.map((c) => <option key={c.code} value={c.code}>{c.code}</option>)}
                  </Select>
                </Field>
              </div>
              <div className="glass-sm p-3 text-center" style={{ background: 'rgb(var(--accent) / .08)' }}>
                <div className="text-faint text-xs mb-1"><T>نتیجه</T></div>
                <div className="num font-bold" style={{ fontSize: 'var(--fs-num)', color: 'rgb(var(--accent-2))' }}>
                  {converted == null ? '—' : toFaDigits(fmtDec(converted, 2))}
                </div>
                <div className="text-xs text-muted mt-1">{to}</div>
              </div>
            </div>
          </Card>

          <ChartFrame title="نرخ‌ها بر حسب ریال" height={240}
            action={<ChartControls data={chart} view={chartView} onChange={setChartView} />}>
            {chart.length
              ? <HBar data={applyChartView(chart, chartView)} unit="ریال" height={220} />
              : <Empty title="داده‌ای نیست" />}
          </ChartFrame>
        </div>
      </div>

      {/* ── ویرایش دستی نرخ ── */}
      <Modal open={!!edit} onClose={() => setEdit(null)} title={`نرخ دستی — ${edit?.name ?? ''}`}
        footer={<>
          <Button variant="primary" icon="check" onClick={saveRate}><T>ثبت نرخ</T></Button>
          {edit && isManual(edit) && (
            <Button variant="soft" icon="refresh" onClick={() => {
              commit((d: any) => {
                d.currencies = (d.currencies ?? []).map((c: Currency) =>
                  (c.code === edit.code ? { ...c, source: 'api' } : c));
              });
              setEdit(null);
              toast('به سرویس API سپرده شد — از این پس خودکار به‌روز می‌شود.', 'info');
            }}><T>سپردن به سرویس API</T></Button>
          )}
          <Button variant="ghost" onClick={() => setEdit(null)}><T>انصراف</T></Button>
        </>}>
        {edit && (
          <div className="grid gap-2">
            <Note tone="info">
              <T>نرخ دستی بر نرخ سرویس مقدم است — به‌روزرسانی خودکار رویش نمی‌نویسد.</T>
            </Note>
            <Field label={`۱ ${edit.code} = چند ریال؟`}>
              <Input ltr inputMode="numeric" value={rate} onChange={(e) => setRate(e.target.value)} autoFocus />
            </Field>
          </div>
        )}
      </Modal>

      {/* ── پیکربندی سرویس API ── */}
      <Modal open={cfgOpen} onClose={() => setCfgOpen(false)} title="اتصال سرویس نرخ ارز"
        footer={<>
          <Button variant="primary" icon="check" onClick={() => {
            commit((d: any) => { d.fxConfig = { ...(d.fxConfig ?? {}), ...(draft ?? {}) }; });
            setCfgOpen(false);
            toast('تنظیمات سرویس ذخیره شد.', 'success');
          }}><T>ذخیرهٔ تنظیمات</T></Button>
          <Button variant="soft" onClick={() => setCfgOpen(false)}><T>انصراف</T></Button>
        </>}>
        {draft && (
          <div className="grid gap-2">
            <Note tone="info">
              <T>نشانی سرویس و رشتهٔ کلید را همین‌جا وارد کنید — نیازی به کدنویسی نیست. پاسخ سرویس باید شکل</T>{' '}
              <span className="en">{'{ "rates": { "USD": 580000 } }'}</span> <T>یا</T>{' '}
              <span className="en">{'{ "USD": 580000 }'}</span> <T>داشته باشد.</T>
            </Note>
            <Field label="نام سرویس">
              <Input value={draft.provider ?? ''} placeholder="مثلاً نرخ‌یاب"
                onChange={(e) => setDraft({ ...draft, provider: e.target.value })} />
            </Field>
            <Field label="نشانی سرویس (Endpoint)">
              <Input ltr value={draft.endpoint ?? ''} placeholder="https://api.example.com/rates"
                onChange={(e) => setDraft({ ...draft, endpoint: e.target.value })} />
            </Field>
            <Field label="رشتهٔ کلید (API Key)" hint="در هدر Authorization فرستاده می‌شود">
              <Input ltr value={draft.apiKey ?? ''} placeholder="sk_live_..."
                onChange={(e) => setDraft({ ...draft, apiKey: e.target.value })} />
            </Field>
            <div className="grid gap-2" style={{ gridTemplateColumns: '1fr 1fr' }}>
              <Field label="تناوب به‌روزرسانی (ساعت)">
                <Input ltr inputMode="numeric" value={draft.refreshHours ?? 6}
                  onChange={(e) => setDraft({ ...draft, refreshHours: Math.max(1, Number(e.target.value) || 1) })} />
              </Field>
              <div className="flex items-end">
                <Switch checked={draft.autoRefresh !== false}
                  onChange={(v) => setDraft({ ...draft, autoRefresh: v })} label="به‌روزرسانی خودکار" />
              </div>
            </div>
            <Note tone="warning">
              <T>رشتهٔ کلید در همین مرورگر ذخیره می‌شود. برای نسخهٔ عملیاتی باید در سرور نگهداری شود تا در دسترس مرورگر کاربران نباشد.</T>
            </Note>
          </div>
        )}
      </Modal>
    </div>
  );
}
