'use client';
/* ماشین‌حساب زندهٔ توجیه — امضای صفحهٔ اصلی.
   به‌جای «عدد بزرگ + برچسب کوچک» که پاسخ قالبی هر لندینگ SaaS است،
   خودِ کاری که محصول می‌کند را در سه ثانیه و بدون ثبت‌نام نشان می‌دهد:
   اهرم را بکش، حکم اقتصادی عوض شود. */
import { useEffect, useMemo, useRef, useState } from 'react';
import { fmtDec, toFaDigits } from '@/lib/format';
import { irrOf } from '@/lib/engine/finance';

const YEARS = 5;
const UTIL = [0.3, 0.55, 0.75, 1, 1];
const INFL = 0.28;
const DISCOUNT = 0.3;

export interface Scenario { label: string; investBn: number; marginPct: number }

function compute(investBn: number, marginPct: number) {
  const invest = investBn * 1e9;
  const baseRevenue = invest * 0.62;
  const flows: number[] = [];
  for (let y = 1; y <= YEARS; y++) {
    flows.push(baseRevenue * UTIL[y - 1] * Math.pow(1 + INFL, y - 1) * (marginPct / 100));
  }
  let npv = -invest;
  flows.forEach((cf, i) => { npv += cf / Math.pow(1 + DISCOUNT, i + 1); });
  const irr = irrOf([-invest, ...flows]) ?? 0;
  const steady = flows[YEARS - 1];
  const bep = Math.min(99, Math.max(1, ((baseRevenue * 0.42) / Math.max(1, steady)) * 42));
  const pbp = steady > 0 ? Math.max(1, Math.round((invest / steady) * 12)) : null;

  let cum = -investBn;
  const points = flows.map((cf, i) => (cum += cf / 1e9 / Math.pow(1 + DISCOUNT, i + 1)));
  return { npv: npv / 1e9, irr, bep, pbp, points, investBn };
}

/** شمارندهٔ نرم — عدد از مقدار قبلی می‌رود به جدید، نه جهش */
function useEased(target: number, ms = 560) {
  const [v, setV] = useState(target);
  const from = useRef(target);
  useEffect(() => {
    const start = performance.now();
    const a = from.current;
    let raf = 0;
    const tick = (now: number) => {
      const p = Math.min(1, (now - start) / ms);
      const e = 1 - Math.pow(1 - p, 3);
      setV(a + (target - a) * e);
      if (p < 1) raf = requestAnimationFrame(tick); else from.current = target;
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, ms]);
  return v;
}

export function VerdictCalculator({ scenarios, labels, lang }: {
  scenarios: Scenario[];
  labels: { title: string; sub: string; viable: string; notViable: string };
  lang: 'fa' | 'en';
}) {
  const [idx, setIdx] = useState(Math.min(1, scenarios.length - 1));
  const [touched, setTouched] = useState(false);
  const sc = scenarios[idx] ?? scenarios[0];
  const [margin, setMargin] = useState(sc?.marginPct ?? 30);
  const [invest, setInvest] = useState(sc?.investBn ?? 45);

  useEffect(() => { if (sc) { setMargin(sc.marginPct); setInvest(sc.investBn); } }, [idx, sc]);

  /* چرخش خودکار تا وقتی کاربر دست نزده — بعد از آن متوقف، چون
     عوض‌شدنِ خودکارِ چیزی که کاربر تنظیم کرده آزاردهنده است. */
  useEffect(() => {
    if (touched || scenarios.length < 2) return;
    const id = setInterval(() => setIdx((i) => (i + 1) % scenarios.length), 4200);
    return () => clearInterval(id);
  }, [touched, scenarios.length]);

  const r = useMemo(() => compute(invest, margin), [invest, margin]);
  const ok = r.npv > 0;
  const npv = useEased(r.npv);
  const irr = useEased(r.irr);
  const bep = useEased(r.bep);
  const d = (n: number, dec = 1) => (lang === 'fa' ? toFaDigits(fmtDec(n, dec)) : fmtDec(n, dec, 'en'));

  const all = [-invest, ...r.points];
  const mn = Math.min(...all), mx = Math.max(...all), rng = mx - mn || 1;
  const X = (i: number) => 8 + i * (304 / YEARS);
  const Y = (v: number) => 68 - ((v - mn) / rng) * 56;
  const path = [`M ${X(0)} ${Y(-invest)}`, ...r.points.map((v, i) => `L ${X(i + 1)} ${Y(v)}`)].join(' ');
  const area = `${path} L ${X(YEARS)} 74 L ${X(0)} 74 Z`;
  const color = ok ? 'rgb(var(--success))' : 'rgb(var(--danger))';

  return (
    <div className="glass p-3 animate-in" style={{ display: 'grid', gap: 14 }}>
      <div className="flex items-start justify-between gap-2 flex-wrap">
        <div className="min-w-0">
          <div className="font-bold">{labels.title}</div>
          <div className="text-xs text-muted">{labels.sub}</div>
        </div>
        <span className="badge" style={{ background: `color-mix(in srgb, ${color} 15%, transparent)`, color }}>
          {ok ? '✓ ' : '✕ '}{ok ? labels.viable : labels.notViable}
        </span>
      </div>

      <div className="flex gap-1 flex-wrap" role="tablist">
        {scenarios.map((s, i) => (
          <button key={s.label} role="tab" aria-selected={i === idx}
            className={`btn btn-sm ${i === idx ? 'btn-primary' : ''}`}
            onClick={() => { setIdx(i); setTouched(true); }}>{s.label}</button>
        ))}
      </div>

      <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(2, 1fr)' }}>
        <Kpi label={lang === 'fa' ? 'NPV (میلیارد ریال)' : 'NPV (bn IRR)'} value={d(npv)} tone={ok ? 'success' : 'danger'} />
        <Kpi label="IRR" value={`${d(irr)}${lang === 'fa' ? '٪' : '%'}`} tone={ok ? 'success' : 'danger'} />
        <Kpi label={lang === 'fa' ? 'نقطهٔ سربه‌سر' : 'Break-even'} value={`${d(bep, 0)}${lang === 'fa' ? '٪' : '%'}`} />
        <Kpi label={lang === 'fa' ? 'بازگشت سرمایه' : 'Payback'} value={r.pbp ? `${d(r.pbp, 0)} ${lang === 'fa' ? 'ماه' : 'mo'}` : '—'} />
      </div>

      {/* اهرم‌ها — همان چیزی که کارت را «زنده» می‌کند */}
      <div className="grid gap-2">
        <Lever label={lang === 'fa' ? 'سرمایه‌گذاری (میلیارد ریال)' : 'Investment (bn IRR)'}
          value={invest} min={5} max={200} step={1} display={d(invest, 0)}
          onChange={(v) => { setInvest(v); setTouched(true); }} />
        <Lever label={lang === 'fa' ? 'حاشیهٔ سود (٪)' : 'Profit margin (%)'}
          value={margin} min={5} max={60} step={1} display={d(margin, 0)}
          onChange={(v) => { setMargin(v); setTouched(true); }} />
      </div>

      <svg viewBox="0 0 320 80" style={{ width: '100%', height: 80 }} aria-label={lang === 'fa' ? 'جریان نقدی تجمعی تنزیل‌شده' : 'Cumulative discounted cash flow'}>
        <defs>
          <linearGradient id="vc-fill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor={color} stopOpacity=".3" />
            <stop offset="1" stopColor={color} stopOpacity="0" />
          </linearGradient>
        </defs>
        <line x1="8" y1={Y(0)} x2="312" y2={Y(0)} stroke="rgb(var(--text-2) / .35)" strokeDasharray="3 4" />
        <path d={area} fill="url(#vc-fill)" />
        <path d={path} fill="none" stroke={color} strokeWidth="2.2" strokeLinejoin="round" strokeLinecap="round" />
        {r.points.map((v, i) => <circle key={i} cx={X(i + 1)} cy={Y(v)} r="2.6" fill={color} />)}
      </svg>
      <div className="text-xs text-muted text-center">
        {lang === 'fa' ? 'جریان نقدی تجمعی تنزیل‌شده — نقطهٔ عبور از خط، بازگشت سرمایه است' : 'Cumulative discounted cash flow — crossing the line is payback'}
      </div>
    </div>
  );
}

function Kpi({ label, value, tone }: { label: string; value: string; tone?: 'success' | 'danger' }) {
  return (
    <div className="glass-sm p-2">
      <div className="text-xs text-muted truncate">{label}</div>
      <div className="num font-extrabold" style={{ fontSize: 'var(--fs-num-sm)', color: tone ? `rgb(var(--${tone}))` : undefined }}>{value}</div>
    </div>
  );
}

function Lever({ label, value, min, max, step, display, onChange }: {
  label: string; value: number; min: number; max: number; step: number; display: string; onChange: (v: number) => void;
}) {
  return (
    <label className="grid gap-1">
      <span className="flex items-center justify-between text-xs">
        <span className="text-muted">{label}</span>
        <span className="num font-bold" style={{ color: 'rgb(var(--accent-2))' }}>{display}</span>
      </span>
      <input type="range" min={min} max={max} step={step} value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        style={{ width: '100%', accentColor: 'rgb(var(--accent))' }} />
    </label>
  );
}
