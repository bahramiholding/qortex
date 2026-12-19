'use client';
/* نمودارها — Recharts برای انواع استاندارد، SVG دست‌ساز برای مواردی که
   Recharts معادل ندارد (گیج شعاعی، ماتریس BCG، تورنادوی حساسیت).

   دو قاعدهٔ ثابت که از تجربهٔ نسخهٔ canvas آمده‌اند:
     ۱) برچسب فارسی هرگز عمودیِ چرخیده نمی‌شود → میلهٔ افقی.
     ۲) رنگ همیشه از resolveColor می‌آید، نه رشتهٔ var(). */
import { T } from '@/components/ui/T';
import { useMemo } from 'react';
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ComposedChart, Legend, Line,
  Label, Pie, PieChart, PolarAngleAxis, RadialBar, RadialBarChart, ReferenceArea, ReferenceLine, ResponsiveContainer,
  Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis,
} from 'recharts';
import { alpha, useChartTokens, type ChartTokens } from './tokens';
import { fmt, fmtDec, fmtShort, toFaDigits } from '@/lib/format';
import { moneyUnitLabel, rialToDisplay, useMoneyDisplay } from '@/lib/money-display';
import { useI18n } from '@/lib/i18n';
import { Icon } from '@/components/ui/Icon';

export { useChartTokens };

/* ── قاب مشترک ───────────────────────────────────────── */
export function ChartFrame({ title, sub, kpi, height = 260, children, action }: {
  title: string; sub?: string; kpi?: React.ReactNode; height?: number; children: React.ReactNode; action?: React.ReactNode;
}) {
  return (
    <div className="chart-card animate-in">
      <div className="flex items-start justify-between gap-2 flex-wrap">
        <div className="min-w-0">
          <div className="chart-title truncate">{title}</div>
          {sub && <div className="chart-sub">{sub}</div>}
        </div>
        {kpi ?? action}
      </div>
      <div style={{ width: '100%', height }}>{children}</div>
    </div>
  );
}

function useAxis(tk: ChartTokens) {
  const { lang } = useI18n();
  return {
    tick: { fill: tk.text2, fontSize: 11 },
    axisLine: { stroke: tk.line },
    tickLine: false as const,
    numberFmt: (v: number) => (lang === 'fa' ? toFaDigits(fmtShort(v)) : fmtShort(v, 'en')),
  };
}

/* جعبهٔ راهنمای نمودار.

   Recharts این را داخل SVG/portal رندر می‌کند، جایی که رنگِ ارث‌بری‌شده
   قابل اتکا نیست — قبلاً فقط کلاس glass-strong داشت و متن و پس‌زمینه‌اش
   با عوض‌شدن تم گم می‌شد. حالا سطح، متن و حاشیه را صریح از توکن‌های تم
   می‌گیرد. نامِ سری متن است پس با توکنِ متن رنگ می‌شود، نه با رنگ سری؛
   هویتِ سری را مربعِ رنگی کنارش می‌رساند. */
function TooltipBox({ active, payload, label, unit }: any) {
  const { lang } = useI18n();
  const tk = useChartTokens();
  if (!active || !payload?.length) return null;
  const d = (v: number) => (lang === 'fa' ? toFaDigits(fmtDec(v, 1)) : fmtDec(v, 1, 'en'));
  return (
    <div className="p-2 text-xs"
      style={{
        minWidth: 150,
        background: tk.bg1,
        color: tk.text0,
        border: `1px solid ${tk.line}`,
        borderRadius: 10,
        boxShadow: '0 8px 24px rgb(0 0 0 / .22)',
      }}>
      {label != null && <div className="font-bold mb-1" style={{ color: tk.text0 }}>{label}</div>}
      {payload.map((p: any, i: number) => (
        <div key={i} className="flex items-center justify-between gap-3">
          <span className="flex items-center gap-1" style={{ color: tk.text1 }}>
            <i style={{ width: 8, height: 8, borderRadius: 2, background: p.color ?? p.fill, display: 'inline-block', flex: 'none' }} />
            {p.name}
          </span>
          <span className="num font-semibold" style={{ color: tk.text0 }}>{d(p.value)}{unit ? ` ${unit}` : ''}</span>
        </div>
      ))}
    </div>
  );
}


/* نام محور — بدون این، کاربر نمی‌داند عدد روی محور چیست (گزارش ۴).
   offset منفی چون Recharts برچسب را داخل ناحیهٔ رسم می‌گذارد و ما
   می‌خواهیم زیر/کنار محور بنشیند؛ margin نمودار جا را باز کرده. */
/* ⚠️ تابع ساده، نه کامپوننت: Recharts فرزند XAxis/YAxis را از روی نوعش (Label) می‌شناسد و
   کامپوننتِ پوشاننده را دور می‌ریزد — نام محورها تا v1.2.0 به همین دلیل اصلاً دیده نمی‌شد. */
function axisLabel(value: string, axis: 'x' | 'y', tk: ChartTokens) {
  return axis === 'x'
    ? <Label value={value} position="insideBottom" offset={-16}
        style={{ fill: tk.text1, fontSize: 11, fontWeight: 600 }} />
    : <Label value={value} angle={-90} position="insideRight" offset={0}
        style={{ fill: tk.text1, fontSize: 11, fontWeight: 600, textAnchor: 'middle' }} />;
}

/* گرادیان عمودی برای میله‌ها — حسِ حجم می‌دهد بدون سه‌بعدیِ گمراه‌کننده.
   بالای میله روشن‌تر، پایین سیر: چشم آن را برجسته می‌بیند ولی طولِ
   میله که حاملِ داده است دست‌نخورده می‌ماند.

   ⚠️ این تابع است و نه کامپوننت، و خروجی‌اش باید *داخل* یک <defs> که
   خودش فرزند مستقیم نمودار است بنشیند. Recharts فرزندانش را بر اساس
   نوعشان می‌شناسد و هر چیز ناشناخته را دور می‌ریزد؛ وقتی این را به شکل
   <BarGradients/> نوشتم، اصلاً رندر نشد و همهٔ fillها به url(#…)ی
   اشاره می‌کردند که وجود نداشت — میله‌ها کامل ناپدید شدند. */
function barGradientStops(colors: string[], idPrefix: string) {
  return colors.map((c, i) => (
    <linearGradient key={i} id={`${idPrefix}-${i}`} x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stopColor={c} stopOpacity={1} />
      <stop offset="55%" stopColor={c} stopOpacity={0.88} />
      <stop offset="100%" stopColor={c} stopOpacity={0.6} />
    </linearGradient>
  ));
}

/* ── روند سطحی (درآمد/هزینه/سود) ─────────────────────── */
export function AreaTrend({ data, series, xKey = 'name', height = 260, unit, xLabel, yLabel }: {
  data: Record<string, any>[];
  series: { key: string; label: string; color?: 'accent' | 'primary' | 'success' | 'danger' }[];
  xKey?: string; height?: number; unit?: string; xLabel?: string; yLabel?: string;
}) {
  const tk = useChartTokens();
  const ax = useAxis(tk);
  const colorOf = (c?: string) => (c ? (tk as any)[c === 'primary' ? 'primary' : c] ?? tk.accent : tk.accent);
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: xLabel ? 26 : 0 }}>
        <defs>
          {series.map((s) => (
            <linearGradient key={s.key} id={`g-${s.key}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={colorOf(s.color)} stopOpacity={0.42} />
              <stop offset="100%" stopColor={colorOf(s.color)} stopOpacity={0.03} />
            </linearGradient>
          ))}
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke={tk.line} vertical={false} />
        <XAxis dataKey={xKey} tick={ax.tick} axisLine={ax.axisLine} tickLine={ax.tickLine} reversed>
          {xLabel && axisLabel(xLabel, 'x', tk)}
        </XAxis>
        <YAxis tick={ax.tick} axisLine={false} tickLine={false} tickFormatter={ax.numberFmt} orientation="right" width={yLabel ? 80 : 58}>
          {yLabel && axisLabel(yLabel, 'y', tk)}
        </YAxis>
        <Tooltip content={<TooltipBox unit={unit} />} cursor={{ stroke: tk.text2, strokeDasharray: '3 3' }} />
        {series.length > 1 && <Legend verticalAlign={xLabel ? 'top' : 'bottom'} wrapperStyle={{ fontSize: 11, color: tk.text1 }} />}
        {series.map((s) => (
          /* activeDot باید fill صریح بگیرد: بدون آن fillِ سری را ارث
             می‌برد که اینجا url(#gradient) است و روی یک نقطهٔ ۴ پیکسلی
             تقریباً نامرئی می‌شود. */
          <Area key={s.key} type="monotone" dataKey={s.key} name={s.label}
            stroke={colorOf(s.color)} fill={`url(#g-${s.key})`} strokeWidth={2.2}
            activeDot={{ r: 4, fill: colorOf(s.color), stroke: tk.bg1, strokeWidth: 2 }} />
        ))}
      </AreaChart>
    </ResponsiveContainer>
  );
}

/* ── میله‌ای افقی — تنها شکل درست برای برچسب فارسی ───── */
export function HBar({ data, height = 240, unit, color, xLabel }: {
  data: { name: string; value: number }[]; height?: number; unit?: string; color?: string; xLabel?: string;
}) {
  const tk = useChartTokens();
  const ax = useAxis(tk);
  const fills = data.map((_, i) => color ?? tk.palette[i % tk.palette.length]);
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout="vertical" margin={{ top: 4, right: 12, left: 4, bottom: xLabel ? 24 : 4 }}>
        <defs>{barGradientStops(fills, 'hb')}</defs>
        <CartesianGrid strokeDasharray="3 3" stroke={tk.line} horizontal={false} />
        <XAxis type="number" tick={ax.tick} axisLine={false} tickLine={false} tickFormatter={ax.numberFmt}>
          {xLabel && axisLabel(xLabel, 'x', tk)}
        </XAxis>
        <YAxis type="category" dataKey="name" tick={{ fill: tk.text1, fontSize: 11 }} axisLine={false} tickLine={false}
          width={110} orientation="right" />
        <Tooltip content={<TooltipBox unit={unit} />} cursor={{ fill: alpha(tk.accent, 0.071) }} />
        <Bar dataKey="value" name={unit ?? 'مقدار'} radius={[0, 6, 6, 0]} maxBarSize={22}>
          {fills.map((_, i) => <Cell key={i} fill={`url(#hb-${i})`} />)}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

/* ── میله‌ای عمودی (محور زمان/سال) ───────────────────── */
export function VBar({ data, series, xKey = 'name', height = 240, unit, stacked, xLabel, yLabel }: {
  data: Record<string, any>[]; series: { key: string; label: string; color?: string }[];
  xKey?: string; height?: number; unit?: string; stacked?: boolean; xLabel?: string; yLabel?: string;
}) {
  const tk = useChartTokens();
  const ax = useAxis(tk);
  const fills = series.map((s, i) => s.color ?? tk.palette[i % tk.palette.length]);
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 4, left: 0, bottom: xLabel ? 26 : 0 }}>
        <defs>{barGradientStops(fills, 'vb')}</defs>
        <CartesianGrid strokeDasharray="3 3" stroke={tk.line} vertical={false} />
        <XAxis dataKey={xKey} tick={ax.tick} axisLine={ax.axisLine} tickLine={false} reversed>
          {xLabel && axisLabel(xLabel, 'x', tk)}
        </XAxis>
        <YAxis tick={ax.tick} axisLine={false} tickLine={false} tickFormatter={ax.numberFmt} orientation="right" width={yLabel ? 92 : 58}>
          {yLabel && axisLabel(yLabel, 'y', tk)}
        </YAxis>
        <Tooltip content={<TooltipBox unit={unit} />} cursor={{ fill: alpha(tk.accent, 0.063) }} />
        {series.length > 1 && <Legend verticalAlign={xLabel ? 'top' : 'bottom'} wrapperStyle={{ fontSize: 11 }} />}
        {series.map((s, i) => (
          <Bar key={s.key} dataKey={s.key} name={s.label} stackId={stacked ? 'a' : undefined}
            fill={`url(#vb-${i})`} radius={stacked ? 0 : [6, 6, 0, 0]} maxBarSize={40} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}

/* ── دونات با عدد مرکزی ──────────────────────────────── */
export function Donut({ data, height = 220, centerValue, centerLabel, unit }: {
  data: { name: string; value: number; color?: string }[];
  height?: number; centerValue?: string; centerLabel?: string; unit?: string;
}) {
  const tk = useChartTokens();
  const total = data.reduce((a, d) => a + d.value, 0);
  return (
    <div className="relative" style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie data={data} dataKey="value" nameKey="name" innerRadius="62%" outerRadius="88%"
            paddingAngle={2} startAngle={90} endAngle={-270} stroke="none">
            {data.map((d, i) => <Cell key={i} fill={d.color ?? tk.palette[i % tk.palette.length]} />)}
          </Pie>
          <Tooltip content={<TooltipBox unit={unit} />} />
        </PieChart>
      </ResponsiveContainer>
      <div className="absolute inset-0 grid place-content-center text-center pointer-events-none">
        <div className="num font-extrabold" style={{ fontSize: 'var(--fs-num-sm)' }}>{centerValue ?? toFaDigits(fmt(total))}</div>
        {centerLabel && <div className="text-xs text-muted">{centerLabel}</div>}
      </div>
    </div>
  );
}

export function DonutLegend({ data }: { data: { name: string; value: number; color?: string }[] }) {
  const tk = useChartTokens();
  const total = data.reduce((a, d) => a + d.value, 0) || 1;
  return (
    <div className="grid gap-1" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))' }}>
      {data.map((d, i) => (
        <div key={i} className="flex items-center justify-between gap-2 text-xs">
          <span className="flex items-center gap-1 min-w-0">
            <i style={{ width: 9, height: 9, borderRadius: 3, background: d.color ?? tk.palette[i % tk.palette.length] }} />
            <span className="truncate">{d.name}</span>
          </span>
          <span className="num text-muted">{toFaDigits(fmtDec((d.value / total) * 100, 0))}٪</span>
        </div>
      ))}
    </div>
  );
}

/* ── گیج شعاعی (BEP / پیشرفت) ────────────────────────── */
export function Gauge({ value, size = 150, label, sub, tone, undefinedSub = 'در هیچ ظرفیتی سربه‌سر نمی‌شود' }: {
  /** null = شاخص تعریف نمی‌شود (مثلاً سربه‌سر وقتی حاشیهٔ مشارکت ≤ ۰): حلقهٔ پر قرمز و «—»، نه ۰٪ که یعنی عالی */
  value: number | null | undefined; size?: number; label?: string; sub?: string; undefinedSub?: string;
  tone?: 'accent' | 'success' | 'danger' | 'warning';
}) {
  const tk = useChartTokens();
  const undef = value == null || !isFinite(value);
  const v = undef ? 100 : (value as number);
  const color = undef ? tk.danger : tone ? (tk as any)[tone] : v <= 40 ? tk.success : v <= 70 ? tk.warning : tk.danger;
  const data = [{ name: label ?? '', value: Math.max(0, Math.min(100, v)), fill: color }];
  if (undef) sub = undefinedSub;
  return (
    <div className="relative" style={{ width: size, height: size }}>
      <ResponsiveContainer width="100%" height="100%">
        <RadialBarChart innerRadius="68%" outerRadius="100%" data={data} startAngle={220} endAngle={-40} barSize={12}>
          <PolarAngleAxis type="number" domain={[0, 100]} tick={false} />
          <RadialBar background={{ fill: alpha(tk.text2, 0.145) }} dataKey="value" cornerRadius={99} />
        </RadialBarChart>
      </ResponsiveContainer>
      {/* متن باید داخل دایرهٔ خالیِ وسط بماند.

          innerRadius=68٪ یعنی قطر داخلی size*0.68؛ بزرگ‌ترین مربعی که
          داخلش جا می‌شود ضلعش همان تقسیم بر √۲ است. عدد قبلی
          size*0.19 بود (۲۸.۵ پیکسل روی گیج ۱۵۰) و «۱۰۰.۰٪» از دایره
          می‌زد بیرون و روی حلقه می‌افتاد. */}
      <div className="absolute inset-0 grid place-content-center text-center"
        style={{ padding: size * 0.04 }}>
        <div className="num font-extrabold leading-none"
          style={{
            fontSize: size * 0.145,
            color,
            maxWidth: (size * 0.68) / Math.SQRT2,
            overflowWrap: 'anywhere',
          }}>
          {undef ? '—' : `${toFaDigits(fmtDec(v, 1))}٪`}
        </div>
        {sub && (
          <div className="text-muted leading-tight"
            style={{ fontSize: Math.max(9, size * 0.062), maxWidth: (size * 0.68) / Math.SQRT2, marginTop: 2 }}>
            {sub}
          </div>
        )}
      </div>
    </div>
  );
}

/* ── جریان نقدی تجمعی + نقطهٔ سربه‌سری ───────────────── */
export function CashFlowChart({ yearly, height = 280 }: { yearly: { year: number; cashFlow: number; cumulativeDiscounted: number }[]; height?: number }) {
  const tk = useChartTokens();
  const ax = useAxis(tk);
  /* ورودی میلیون ریال؛ نمایش به ارز/واحد انتخابی کاربر (پیش‌تر همیشه «میلیون ریال») */
  useMoneyDisplay();
  const conv = (m: number) => Math.round(rialToDisplay(m * 1_000_000) * 100) / 100;
  const unit = moneyUnitLabel('fa');
  const data = yearly.map((y) => ({ name: toFaDigits(`سال ${y.year}`), جریان: conv(y.cashFlow), تجمعی: conv(y.cumulativeDiscounted) }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ComposedChart data={data} margin={{ top: 8, right: 4, left: 0, bottom: 26 }}>
        <defs>
          <linearGradient id="cf-pos" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={tk.success} stopOpacity={1} />
            <stop offset="100%" stopColor={tk.success} stopOpacity={0.58} />
          </linearGradient>
          <linearGradient id="cf-neg" x1="0" y1="1" x2="0" y2="0">
            <stop offset="0%" stopColor={tk.danger} stopOpacity={1} />
            <stop offset="100%" stopColor={tk.danger} stopOpacity={0.58} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 3" stroke={tk.line} vertical={false} />
        <XAxis dataKey="name" tick={ax.tick} axisLine={ax.axisLine} tickLine={false} reversed>
          {axisLabel('سال طرح', 'x', tk)}
        </XAxis>
        <YAxis tick={ax.tick} axisLine={false} tickLine={false} tickFormatter={ax.numberFmt} orientation="right" width={80}>
          {axisLabel(unit, 'y', tk)}
        </YAxis>
        <Tooltip content={<TooltipBox unit={unit} />} cursor={{ fill: alpha(tk.accent, 0.063) }} />
        <Legend verticalAlign="top" wrapperStyle={{ fontSize: 11 }} />
        <ReferenceLine y={0} stroke={tk.text2} strokeDasharray="4 4" />
        <Bar dataKey="جریان" maxBarSize={38} radius={[6, 6, 0, 0]}>
          {data.map((d, i) => <Cell key={i} fill={d.جریان >= 0 ? 'url(#cf-pos)' : 'url(#cf-neg)'} />)}
        </Bar>
        <Line type="monotone" dataKey="تجمعی" stroke={tk.accent} strokeWidth={2.6}
          dot={{ r: 3, fill: tk.accent, stroke: tk.bg1, strokeWidth: 1.5 }}
          activeDot={{ r: 5, fill: tk.accent, stroke: tk.bg1, strokeWidth: 2 }} />
      </ComposedChart>
    </ResponsiveContainer>
  );
}

/* ── ماتریس BCG ──────────────────────────────────────

   بازنویسی: نسخهٔ قبل چهار مربع رنگی را در یک <div> جدا با padding
   ثابت («8px 58px 26px 12px») می‌کشید و روی ۵۰٪/۵۰٪ تقسیم می‌کرد،
   ولی خطوط مرجع در مختصات *داده* بودند (x=1 و آستانهٔ رشد). آن دو
   دستگاه مختصات هیچ‌وقت روی هم نمی‌افتادند — مگر تصادفاً — و نتیجه‌اش
   همان «خط‌چین با پس‌زمینه جابه‌جاست» بود. حالا مربع‌ها با
   ReferenceArea کشیده می‌شوند که خودش در مختصات داده کار می‌کند، پس
   تطابق با خطوط مرجع ساختاری است نه تنظیمی. */

/** نمادهای چهار ربع BCG.
    فایل‌های اصلی از svgrepo آمده‌اند و viewBox و حالتِ رنگ هر کدام فرق
    دارد — بعضی پرشده‌اند و بعضی خطی. به‌جای بازکشیدنشان، همان مسیر
    اصلی با viewBox خودش نگه داشته می‌شود و هنگام رسم مقیاس می‌گیرد؛
    این‌طور شکل دقیقاً همان چیزی می‌ماند که تأیید شده. */
const BCG_GLYPH: Record<string, { d: string; viewBox: string; mode: 'fill' | 'stroke' }> = {
  star: {
    // ستاره
    viewBox: '0 0 24 24',
    mode: 'stroke',
    d: 'M11.2691 4.41115C11.5006 3.89177 11.6164 3.63208 11.7776 3.55211C11.9176 3.48263 12.082 3.48263 12.222 3.55211C12.3832 3.63208 12.499 3.89177 12.7305 4.41115L14.5745 8.54808C14.643 8.70162 14.6772 8.77839 14.7302 8.83718C14.777 8.8892 14.8343 8.93081 14.8982 8.95929C14.9705 8.99149 15.0541 9.00031 15.2213 9.01795L19.7256 9.49336C20.2911 9.55304 20.5738 9.58288 20.6997 9.71147C20.809 9.82316 20.8598 9.97956 20.837 10.1342C20.8108 10.3122 20.5996 10.5025 20.1772 10.8832L16.8125 13.9154C16.6877 14.0279 16.6252 14.0842 16.5857 14.1527C16.5507 14.2134 16.5288 14.2807 16.5215 14.3503C16.5132 14.429 16.5306 14.5112 16.5655 14.6757L17.5053 19.1064C17.6233 19.6627 17.6823 19.9408 17.5989 20.1002C17.5264 20.2388 17.3934 20.3354 17.2393 20.3615C17.0619 20.3915 16.8156 20.2495 16.323 19.9654L12.3995 17.7024C12.2539 17.6184 12.1811 17.5765 12.1037 17.56C12.0352 17.5455 11.9644 17.5455 11.8959 17.56C11.8185 17.5765 11.7457 17.6184 11.6001 17.7024L7.67662 19.9654C7.18404 20.2495 6.93775 20.3915 6.76034 20.3615C6.60623 20.3354 6.47319 20.2388 6.40075 20.1002C6.31736 19.9408 6.37635 19.6627 6.49434 19.1064L7.4341 14.6757C7.46898 14.5112 7.48642 14.429 7.47814 14.3503C7.47081 14.2807 7.44894 14.2134 7.41394 14.1527C7.37439 14.0842 7.31195 14.0279 7.18708 13.9154L3.82246 10.8832C3.40005 10.5025 3.18884 10.3122 3.16258 10.1342C3.13978 9.97956 3.19059 9.82316 3.29993 9.71147C3.42581 9.58288 3.70856 9.55304 4.27406 9.49336L8.77835 9.01795C8.94553 9.00031 9.02911 8.99149 9.10139 8.95929C9.16534 8.93081 9.2226 8.8892 9.26946 8.83718C9.32241 8.77839 9.35663 8.70162 9.42508 8.54808L11.2691 4.41115Z',
  },
  cow: {
    // گاو شیرده
    viewBox: '0 0 475.695 475.696',
    mode: 'fill',
    d: 'M473.006,155.496 L421.754,102.028 L444.061,87.801 L445.363,76.713 L435.016,76.096 L408.182,95.397 L374.697,95.426 L354.199,82.91 L346.857,84.409 L346.965,92.546 L360.178,107.18 L358.436,114.867 L202.938,131.59 L41.869,127.092 L24.512,134.368 L11.727,150.614 L5.149,188.614 L3.987,215.93 L0,241.437 L1.096,266.842 L5.58,267.759 L12.098,260.583 L17.397,236.746 L13.102,203.678 L14.596,203.453 L24.692,253.795 L17.815,297.485 L24.094,384.681 L24.692,394.337 L30.811,399.557 L57.866,399.599 L66.584,396.962 L42.379,357.545 L54.387,307.489 L60.676,307.5 L82.619,374.053 L93.93,391.139 L99.51,394.574 L129.375,394.596 L133.207,389.801 L107.354,373.92 L89.825,319.936 L94.219,311.172 L104.516,312.128 L110.981,327.958 L120.346,312.528 L129.42,328.024 L137.106,311.198 L159.729,293.808 L240.008,286.12 L253.482,302.593 L264.838,383.123 L270.812,394.694 L298.166,394.683 L301.115,390.347 L284.489,367.206 L282.491,323.141 L291.469,328.124 L300.926,357.395 L312.953,395.403 L318.346,399.584 L342.82,399.599 L344.852,394.072 L337.697,387.45 L314.619,342.349 L319.939,295.083 L345.799,275.954 L383.469,205.985 L426.826,185.969 L466.697,181.43 L470.115,177.724 L475.695,161.998 Z',
  },
  dog: {
    // سگ
    viewBox: '0 -32 576 576',
    mode: 'fill',
    d: 'M298.06,224,448,277.55V496a16,16,0,0,1-16,16H368a16,16,0,0,1-16-16V384H192V496a16,16,0,0,1-16,16H112a16,16,0,0,1-16-16V282.09C58.84,268.84,32,233.66,32,192a32,32,0,0,1,64,0,32.06,32.06,0,0,0,32,32ZM544,112v32a64,64,0,0,1-64,64H448v35.58L320,197.87V48c0-14.25,17.22-21.39,27.31-11.31L374.59,64h53.63c10.91,0,23.75,7.92,28.62,17.69L464,96h64A16,16,0,0,1,544,112Zm-112,0a16,16,0,1,0-16,16A16,16,0,0,0,432,112Z',
  },
  question: {
    // علامت سؤال
    viewBox: '0 0 64 64',
    mode: 'fill',
    d: 'M27.952,42.387c0.043,-2.56 0.333,-4.583 0.871,-6.068c0.538,-1.485 1.636,-3.131 3.293,-4.939l4.229,-4.358c1.807,-2.044 2.711,-4.239 2.711,-6.585c0,-2.259 -0.592,-4.029 -1.775,-5.31c-1.184,-1.28 -2.905,-1.92 -5.165,-1.92c-2.195,0 -3.96,0.581 -5.294,1.743c-1.334,1.162 -2.001,2.722 -2.001,4.68l-5.972,0c0.043,-3.486 1.286,-6.3 3.728,-8.441c2.443,-2.141 5.622,-3.212 9.539,-3.212c4.067,0 7.236,1.092 9.506,3.277c2.271,2.184 3.406,5.181 3.406,8.99c0,3.765 -1.743,7.478 -5.229,11.136l-3.519,3.486c-1.571,1.743 -2.356,4.25 -2.356,7.521l-5.972,0Zm-0.258,10.233c0,-0.968 0.296,-1.781 0.887,-2.437c0.592,-0.656 1.469,-0.985 2.631,-0.985c1.162,0 2.045,0.329 2.647,0.985c0.603,0.656 0.904,1.469 0.904,2.437c0,0.969 -0.301,1.77 -0.904,2.405c-0.602,0.635 -1.485,0.952 -2.647,0.952c-1.162,0 -2.039,-0.317 -2.631,-0.952c-0.591,-0.635 -0.887,-1.436 -0.887,-2.405Z',
  },
};

export function BcgMatrix({ items, growthThreshold = 10, height = 340 }: {
  items: { name: string; growthRate: number; relativeShare: number; invest?: number }[];
  growthThreshold?: number; height?: number;
}) {
  const tk = useChartTokens();
  const ax = useAxis(tk);

  /* دامنه‌ها را خودمان می‌بندیم تا ReferenceArea لبهٔ مشخصی داشته باشد.
     «auto» یا 'dataMax' اینجا کار نمی‌کند: ناحیه باید عدد بگیرد. */
  const dom = useMemo(() => {
    const shares = items.map((i) => i.relativeShare).filter(Number.isFinite);
    const growth = items.map((i) => i.growthRate).filter(Number.isFinite);
    const xMax = Math.max(2, Math.ceil((Math.max(0, ...shares) + 0.5) * 2) / 2);
    const yMin = Math.min(0, ...growth, growthThreshold) - 4;
    const yMax = Math.max(growthThreshold + 8, ...growth) + 4;
    return { xMin: 0, xMax, yMin, yMax };
  }, [items, growthThreshold]);

  /* چهار ربع در مختصات داده. محور x معکوس است (سهم بالا سمت راست)،
     ولی ReferenceArea خودش با reversed هماهنگ می‌شود چون x1/x2 را
     به‌عنوان مقدار داده می‌گیرد نه پیکسل. */
  const quads = [
    { x1: 1, x2: dom.xMax, y1: growthThreshold, y2: dom.yMax, label: 'ستاره',      glyph: 'star',     color: tk.success },
    { x1: dom.xMin, x2: 1, y1: growthThreshold, y2: dom.yMax, label: 'علامت سؤال', glyph: 'question', color: tk.warning },
    { x1: 1, x2: dom.xMax, y1: dom.yMin, y2: growthThreshold, label: 'گاو شیرده',  glyph: 'cow',      color: tk.accent },
    { x1: dom.xMin, x2: 1, y1: dom.yMin, y2: growthThreshold, label: 'سگ',         glyph: 'dog',      color: tk.danger },
  ];

  return (
    <ResponsiveContainer width="100%" height={height}>
      <ScatterChart margin={{ top: 10, right: 14, left: 6, bottom: 26 }}>
        <defs>
          {quads.map((q) => (
            <linearGradient key={q.glyph} id={`bcg-${q.glyph}`} x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor={q.color} stopOpacity={0.17} />
              <stop offset="100%" stopColor={q.color} stopOpacity={0.05} />
            </linearGradient>
          ))}
          <radialGradient id="bcg-dot" cx="34%" cy="30%" r="72%">
            <stop offset="0%" stopColor={tk.accent2} stopOpacity={0.98} />
            <stop offset="100%" stopColor={tk.accent} stopOpacity={0.72} />
          </radialGradient>
        </defs>

        {quads.map((q) => (
          <ReferenceArea key={q.label} x1={q.x1} x2={q.x2} y1={q.y1} y2={q.y2}
            fill={`url(#bcg-${q.glyph})`} stroke={q.color} strokeOpacity={0.3} strokeDasharray="5 5" ifOverflow="hidden">
            {/* فقط نماد، بدون متن: چهار برچسب فارسی روی نقاط داده
                می‌افتادند. نماد بزرگ‌تر و محوتر شد تا هم دیده شود هم
                با نقطه‌ها تداخل نکند. aria-label معنی را برای
                صفحه‌خوان نگه می‌دارد. */}
            <Label position="insideTopLeft" content={(props: any) => {
              const { viewBox } = props;
              if (!viewBox) return null;
              const { x, y, width, height } = viewBox;
              const g = BCG_GLYPH[q.glyph];
              if (!g) return null;
              const size = Math.max(34, Math.min(64, Math.min(width, height) * 0.36));
              // گوشهٔ بالا-راست ربع (چیدمان راست‌چین)
              const gx = x + width - size - 10, gy = y + 10;
              return (
                <g pointerEvents="none" opacity={0.26} role="img" aria-label={q.label}>
                  <title>{q.label}</title>
                  {/* هر نماد viewBox خودش را دارد و بعضی پرشده‌اند و
                      بعضی خطی، پس هر کدام با حالت خودش رسم می‌شود.
                      بازکشیدنشان ریسک تغییر شکل داشت. */}
                  <svg x={gx} y={gy} width={size} height={size}
                    viewBox={g.viewBox} preserveAspectRatio="xMidYMid meet"
                    fill={g.mode === 'fill' ? q.color : 'none'}
                    stroke={g.mode === 'stroke' ? q.color : 'none'}
                    strokeWidth={g.mode === 'stroke' ? 2 : 0}
                    strokeLinecap="round" strokeLinejoin="round">
                    <path d={g.d} />
                  </svg>
                </g>
              );
            }} />
          </ReferenceArea>
        ))}

        <XAxis type="number" dataKey="relativeShare" name="سهم نسبی بازار" reversed
          domain={[dom.xMin, dom.xMax]} allowDataOverflow
          tick={ax.tick} axisLine={ax.axisLine} tickLine={false}
          tickFormatter={(v) => toFaDigits(fmtDec(v, 1))}>
          {/* نام محور — بدون آن کاربر نمی‌داند عدد افقی چیست */}
          <Label value="سهم نسبی بازار (نسبت به رقیب اصلی)" position="insideBottom" offset={-18}
            style={{ fill: tk.text1, fontSize: 11, fontWeight: 600 }} />
        </XAxis>
        <YAxis type="number" dataKey="growthRate" name="رشد بازار" unit="٪" orientation="right" width={54}
          domain={[dom.yMin, dom.yMax]} allowDataOverflow
          tick={ax.tick} axisLine={false} tickLine={false} tickFormatter={(v) => toFaDigits(String(v))}>
          <Label value="نرخ رشد بازار (٪)" angle={90} position="insideRight" offset={-4}
            style={{ fill: tk.text1, fontSize: 11, fontWeight: 600, textAnchor: 'middle' }} />
        </YAxis>
        <ZAxis type="number" dataKey="invest" range={[90, 520]} name="سرمایه‌گذاری" />

        <ReferenceLine x={1} stroke={tk.text2} strokeDasharray="5 5" strokeOpacity={0.7} />
        <ReferenceLine y={growthThreshold} stroke={tk.text2} strokeDasharray="5 5" strokeOpacity={0.7} />

        <Tooltip cursor={{ strokeDasharray: '3 3', stroke: tk.text2 }} content={({ active, payload }: any) => {
          if (!active || !payload?.length) return null;
          const p = payload[0].payload;
          return (
            <div className="p-2 text-xs" style={{
              background: tk.bg1, color: tk.text0, border: `1px solid ${tk.line}`,
              borderRadius: 10, boxShadow: '0 8px 24px rgb(0 0 0 / .22)',
            }}>
              <div className="font-bold mb-1">{p.name}</div>
              <div><T>رشد بازار:</T> <span className="num">{toFaDigits(fmtDec(p.growthRate, 1))}٪</span></div>
              <div><T>سهم نسبی:</T> <span className="num">{toFaDigits(fmtDec(p.relativeShare, 2))}</span></div>
            </div>
          );
        }} />
        <Scatter data={items} fill="url(#bcg-dot)" shape="circle"
          stroke={tk.bg1} strokeWidth={1.5} />
      </ScatterChart>
    </ResponsiveContainer>
  );
}

/* ── تورنادوی حساسیت ─────────────────────────────────── */
export function Tornado({ rows, height = 240 }: { rows: { name: string; low: number; high: number }[]; height?: number }) {
  const tk = useChartTokens();
  const ax = useAxis(tk);
  const data = rows.map((r) => ({ name: r.name, کاهش: r.low, افزایش: r.high }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout="vertical" stackOffset="sign" margin={{ top: 4, right: 12, left: 4, bottom: 4 }}>
        <CartesianGrid strokeDasharray="3 3" stroke={tk.line} horizontal={false} />
        <XAxis type="number" tick={ax.tick} axisLine={false} tickLine={false} tickFormatter={ax.numberFmt} />
        <YAxis type="category" dataKey="name" width={110} orientation="right" tick={{ fill: tk.text1, fontSize: 11 }} axisLine={false} tickLine={false} />
        <Tooltip content={<TooltipBox unit="میلیون ریال" />} cursor={{ fill: alpha(tk.accent, 0.063) }} />
        <ReferenceLine x={0} stroke={tk.text2} />
        <Legend wrapperStyle={{ fontSize: 11 }} />
        <Bar dataKey="کاهش" fill={tk.danger} stackId="s" maxBarSize={20} />
        <Bar dataKey="افزایش" fill={tk.success} stackId="s" maxBarSize={20} />
      </BarChart>
    </ResponsiveContainer>
  );
}

/* ── اسپارک‌لاین کوچک برای کارت‌ها ───────────────────── */
export function Sparkline({ values, color, height = 38 }: { values: number[]; color?: string; height?: number }) {
  const tk = useChartTokens();
  const c = color ?? tk.accent;
  const data = values.map((v, i) => ({ i, v }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 2, right: 0, left: 0, bottom: 0 }}>
        <defs>
          <linearGradient id={`sp-${c.replace(/\W/g, '')}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={c} stopOpacity={0.4} /><stop offset="100%" stopColor={c} stopOpacity={0} />
          </linearGradient>
        </defs>
        <Area type="monotone" dataKey="v" stroke={c} strokeWidth={1.8} fill={`url(#sp-${c.replace(/\W/g, '')})`} dot={false} />
      </AreaChart>
    </ResponsiveContainer>
  );
}

/* ── نوار پیشرفت با برچسب ────────────────────────────── */
export function ProgressBar({ value, max = 100, tone = 'accent', label }: { value: number; max?: number; tone?: 'accent' | 'success' | 'danger' | 'warning'; label?: string }) {
  const pctv = Math.max(0, Math.min(100, (value / (max || 1)) * 100));
  const color = `rgb(var(--${tone === 'accent' ? 'accent' : tone}))`;
  return (
    <div className="w-full">
      {label && <div className="flex justify-between text-xs text-muted mb-1"><span>{label}</span><span className="num">{toFaDigits(fmtDec(pctv, 0))}٪</span></div>}
      <div style={{ height: 8, borderRadius: 99, background: 'rgb(var(--text-2) / .2)', overflow: 'hidden' }}>
        <div style={{ width: `${pctv}%`, height: '100%', background: `linear-gradient(90deg, ${color}, rgb(var(--accent-2)))`, borderRadius: 99, transition: 'width .5s cubic-bezier(.22,1,.36,1)' }} />
      </div>
    </div>
  );
}

export function KpiPill({ icon, value, tone = 'accent' }: { icon?: string; value: string; tone?: 'accent' | 'success' | 'danger' }) {
  const c = `rgb(var(--${tone}))`;
  return (
    <span className="badge" style={{ background: `color-mix(in srgb, ${c} 14%, transparent)`, color: c }}>
      {icon && <Icon name={icon} size={12} />}<span className="num">{value}</span>
    </span>
  );
}
