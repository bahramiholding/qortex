'use client';
/* تفکیک زندهٔ هزینه‌ها — همان لحظه که کاربر داده وارد می‌کند.

   چرا لازم شد: تفکیک هزینه فقط در مرحلهٔ ۲۱ (بازبینی) دیده می‌شد. یعنی
   کاربر بیست مرحله عدد وارد می‌کرد و تازه آخر کار می‌فهمید مثلاً
   «انرژی» ۷۰٪ کل هزینه شده یا «حقوق ماهانه» را اشتباه سالانه نوشته.
   برگشتن و اصلاح در آن نقطه گران است؛ دیدنِ اثر هر عدد همان‌جا که
   واردش می‌کنی، ارزان است.

   عمداً فقط در مرحله‌هایی نشان داده می‌شود که واقعاً روی این اعداد اثر
   دارند — وگرنه در بیست مرحله یک کارتِ همیشه‌ثابت، به نویز تبدیل
   می‌شود و کسی نگاهش نمی‌کند.

   واحد همه‌جا «میلیون ریال» است چون موتور مالی خروجی را همین‌طور
   می‌دهد؛ ورودی‌ها ریال‌اند و تبدیل داخل موتور انجام می‌شود. */
import { useMemo } from 'react';
import { Card, Icon, SectionTitle } from '@/components/ui';
import { useT } from '@/lib/i18n';
import { computeDetailedKPIs } from '@/lib/engine/finance';
import { fmt, fmtDec, toFaDigits } from '@/lib/format';
import type { Draft } from '@/lib/wizard/draft';

/** مرحله‌هایی که عددهایشان مستقیم وارد این تفکیک می‌شوند */
export const COST_STEPS = new Set([
  'products',    // درآمد و ظرفیت
  'technical',   // ماشین‌آلات (سرمایهٔ ثابت) و مواد اولیه
  'personnel',   // حقوق
  'costs',       // مستقیم، انرژی، اجاره، نرخ‌های سربار
  'finance',     // سرمایهٔ ثابت و سرمایه در گردش
  'assumptions', // تنزیل، تورم، بهره‌برداری
]);

const ROWS: { key: keyof ReturnType<typeof computeDetailedKPIs>['breakdown']; label: string; icon: string }[] = [
  { key: 'personnel',    label: 'پرسنل',              icon: 'users' },
  { key: 'direct',       label: 'مواد و خدمت مستقیم', icon: 'layers' },
  { key: 'energy',       label: 'انرژی',              icon: 'zap' },
  { key: 'rent',         label: 'اجاره',              icon: 'building' },
  { key: 'maintenance',  label: 'تعمیر و نگهداری',    icon: 'settings' },
  { key: 'depreciation', label: 'استهلاک',            icon: 'trend' },
  { key: 'overhead',     label: 'سربار',              icon: 'briefcase' },
];

export function CostBreakdownPanel({ draft }: { draft: Draft }) {
  const t = useT();
  /* موتور مالی با هر کلید صدا زده می‌شود؛ useMemo نگهش می‌دارد تا
     تایپ در یک فیلد، بیست مرحله محاسبه را دوباره اجرا نکند. */
  const kpis = useMemo(() => computeDetailedKPIs(draft), [draft]);
  const b = kpis.breakdown;

  const rows = ROWS.map((r) => ({ ...r, value: Math.max(0, Math.round(b[r.key] as number)) }));
  const total = rows.reduce((s, r) => s + r.value, 0);
  const anyData = total > 0 || kpis.invest > 0 || kpis.revenueAt100 > 0;

  if (!anyData) {
    return (
      <Card className="mt-3">
        <SectionTitle icon="gauge" title="تفکیک هزینه‌ها"
          sub="به‌محض واردکردن اولین عدد، سهم هر بخش همین‌جا نشان داده می‌شود." />
      </Card>
    );
  }

  const money = (v: number) => toFaDigits(fmt(Math.round(v)));

  return (
    <Card className="mt-3">
      <SectionTitle icon="gauge" title="تفکیک هزینه‌ها — همین حالا"
        sub="بر اساس عددهایی که تا اینجا وارد کرده‌اید · همهٔ ارقام میلیون ریال، در ظرفیت ۱۰۰٪" />

      <div className="grid gap-2 mb-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))' }}>
        <Figure label="درآمد سالانه"          value={money(kpis.revenueAt100)} tone="success" />
        <Figure label="هزینهٔ ثابت سالانه"     value={money(b.fixedAt100)} />
        <Figure label="هزینهٔ متغیر سالانه"    value={money(b.variableAt100)} />
        <Figure label="سرمایهٔ ثابت"           value={money(kpis.investment.fixedCapital)} />
        <Figure label="سرمایه در گردش"        value={money(kpis.investment.workingCapital)} tone="warning" />
      </div>

      {total > 0 && (
        <ul className="grid gap-1" style={{ listStyle: 'none', padding: 0, margin: 0 }}>
          {rows.filter((r) => r.value > 0).sort((a, c) => c.value - a.value).map((r) => {
            const pct = (r.value / total) * 100;
            return (
              <li key={String(r.key)} className="flex items-center gap-2">
                <span className="text-muted shrink-0"><Icon name={r.icon} size={14} /></span>
                <span className="text-sm shrink-0" style={{ minWidth: 118 }}>{t(r.label)}</span>
                {/* نوار سهم — عرضش نسبت واقعی است، نه تزئین */}
                <span className="flex-1" style={{
                  height: 8, borderRadius: 99, background: 'rgb(var(--line) / .6)', overflow: 'hidden',
                }}>
                  <span style={{
                    display: 'block', height: '100%', width: `${pct.toFixed(1)}%`,
                    background: 'linear-gradient(90deg, rgb(var(--accent)), rgb(var(--accent-2)))',
                  }} />
                </span>
                <span className="num text-sm shrink-0" style={{ minWidth: 92, textAlign: 'end' }}>
                  {money(r.value)}
                </span>
                <span className="num text-xs text-muted shrink-0" style={{ minWidth: 48, textAlign: 'end' }}>
                  {toFaDigits(fmtDec(pct, 1))}٪
                </span>
              </li>
            );
          })}
        </ul>
      )}

      {kpis.revenueAt100 > 0 && b.variableAt100 > kpis.revenueAt100 && (
        <p className="text-xs mt-2" style={{ color: 'rgb(var(--danger))' }} role="status">
          {t('هزینهٔ متغیر از درآمد بیشتر شده — احتمالاً یکی از عددها در واحد اشتباه وارد شده (مثلاً حقوق سالانه به‌جای ماهانه).')}
        </p>
      )}
    </Card>
  );
}

function Figure({ label, value, tone }: { label: string; value: string; tone?: 'success' | 'warning' }) {
  const t = useT();
  const color = tone === 'success' ? 'rgb(var(--success))'
    : tone === 'warning' ? 'rgb(var(--warning))' : undefined;
  return (
    <div className="glass-sm p-2">
      <div className="text-xs text-muted">{t(label)}</div>
      <div className="num font-bold" style={{ fontSize: 'var(--fs-num-sm)', color }}>{value}</div>
    </div>
  );
}
