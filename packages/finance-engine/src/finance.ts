/* موتور محاسباتی — هستهٔ ارزش سامانه.
   پورت وفادار از دمو (computeSimpleKPIs / wizComputeInvestment /
   computeDetailedKPIs) با تایپ کامل و بدون وابستگی به DOM، تا هم در
   مرورگر اجرا شود هم در تست نود هم در آیندهٔ SSR.

   قرارداد واحد: هر مبلغِ ورودی «ریال خام» است. خروجی‌های تجمیعی به
   «میلیون ریال» برگردانده می‌شوند (همان چیزی که در UI نشان داده می‌شود)
   و با پسوند Rial یعنی ریال خام مانده است. */

export const MILLION = 1_000_000;
export const TAX_RATE = 0.25;          // ردیف C35 اکسل — مالیات بر درآمد
export const DEFAULT_YEARS = 5;
export const DEFAULT_UTILIZATION = [0.3, 0.5, 0.7, 1.0, 1.0];

const n = (v: unknown): number => {
  const x = typeof v === 'number' ? v : parseFloat(String(v ?? '').replace(/,/g, ''));
  return isFinite(x) ? x : 0;
};

/* ── انواع ورودی ─────────────────────────────────────────── */
export interface ProductRow { name?: string; unit?: string; nominalCapacity?: number | string; practicalCapacity?: number | string; price?: number | string; minPrice?: number | string; maxPrice?: number | string; yearlyQty?: (number | string)[] }
export interface MachineRow { name?: string; qty?: number | string; unitPrice?: number | string; supplier?: string; origin?: string }
export interface PersonnelRow { position?: string; count?: number | string; salary?: number | string; level?: string }
export interface DirectCostRow { name?: string; annualQty?: number | string; unit?: string; unitCost?: number | string }
export interface EnergyRow { item?: string; annualCost?: number | string; variablePortion?: number | string }

export interface Draft {
  products?: ProductRow[];
  personnel?: PersonnelRow[];
  technical?: { machinery?: MachineRow[]; materials?: unknown[] };
  costs?: {
    direct?: DirectCostRow[]; energy?: EnergyRow[];
    annualRent?: number | string; insuranceRate?: number | string; bonusMonths?: number | string;
    maintenanceRate?: number | string; depreciationRate?: number | string;
  };
  finance?: {
    fixedCapitalItems?: Record<string, number | string>;
    contingencyRate?: number | string;
    workingCapitalOverride?: number | string;
  };
  assumptions?: {
    capacity?: number | string; price?: number | string; invest?: number | string;
    inflation?: number | string; discount?: number | string; costRatio?: number | string;
    utilization?: (number | string | null)[];
    projectLifeYears?: number | string; taxRate?: number | string;
  };
  [k: string]: unknown;
}

/* ── ریاضیات پایه ────────────────────────────────────────── */
export function npvOf(cashFlows: number[], rate: number): number {
  return cashFlows.reduce((a, cf, i) => a + cf / Math.pow(1 + rate, i), 0);
}

/* نقاط آزمون برای یافتن بازه‌ای که NPV در آن تغییر علامت می‌دهد. پیش‌تر فقط [-۹۰٪، ۵۰۰٪] جست‌وجو می‌شد و
   طرحِ به‌شدت زیان‌ده یا بسیار سودآور «IRR = ۰» می‌گرفت. حالا تا ‎-99.99٪‎ و ‎+۱۰۰ میلیون٪‎؛ اگر IRR تعریف
   نشود null. هم‌تراز با apps/api/app/services/finance_engine.py — همان نقاط و همان تعداد تکرار. */
export const IRR_GRID: readonly number[] = [
  -0.9999, -0.999, -0.99, -0.95, -0.9, -0.8, -0.7, -0.6, -0.5, -0.4, -0.3, -0.2, -0.1, 0.0,
  0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 7.5, 10.0, 20.0, 50.0,
  100.0, 1e3, 1e4, 1e6,
];
const IRR_ITERATIONS = 200;

function bisect(f: (r: number) => number, a: number, b: number, fa: number): number {
  for (let i = 0; i < IRR_ITERATIONS; i++) {
    const mid = (a + b) / 2;
    if (mid === a || mid === b) break;
    const fm = f(mid);
    if (fm === 0) return mid;
    if ((fa < 0) !== (fm < 0)) b = mid; else { a = mid; fa = fm; }
  }
  return (a + b) / 2;
}

/** IRR به درصد، یا null اگر تعریف نشود (بدون تغییر علامت یا بدون ریشه در بازه) — عدد جعلی نمی‌سازیم.
    در جریان نامتعارف با چند ریشه، ریشهٔ نزدیک‌تر به صفر. */
export function irrOf(cashFlows: number[]): number | null {
  const flows = cashFlows.map(Number);
  const nz = flows.filter((x) => x !== 0);
  if (!nz.length || nz.every((x) => x > 0) || nz.every((x) => x < 0)) return null;
  const f = (r: number) => npvOf(flows, r);
  let best: number | null = null;
  let prevR = IRR_GRID[0], prevV = f(prevR);
  for (const r of IRR_GRID.slice(1)) {
    const v = f(r);
    let root: number | null = null;
    if (!(isFinite(v) && isFinite(prevV))) { /* بازهٔ نامعتبر */ }
    else if (prevV === 0) root = prevR;
    else if ((prevV < 0) !== (v < 0) && v !== 0) root = bisect(f, prevR, r, prevV);
    else if (v === 0) root = r;
    if (root !== null && (best === null || Math.abs(root) < Math.abs(best))) best = root;
    prevR = r; prevV = v;
  }
  return best === null ? null : best * 100;
}

/* ── موتور ساده — برای ثبت سریع طرح ──────────────────────── */
export interface SimpleInput { capacity: number; price: number; invest: number; inflation: number; discount: number; costRatio: number; years?: number }
export interface YearlySimple { year: number; utilization: number; revenue: number; cost: number; net: number }
export interface SimpleKPIs { npv: number; irr: number | null; bep: number; invest: number; ror: number; pbp: number | null; yearly: YearlySimple[] }

export function computeSimpleKPIs({ capacity, price, invest, inflation, discount, costRatio, years = DEFAULT_YEARS }: SimpleInput): SimpleKPIs {
  // years > ۵ قبلاً util[y-1] را undefined و همهٔ شاخص‌ها را NaN می‌کرد
  const util = Array.from({ length: years }, (_, i) => DEFAULT_UTILIZATION[i] ?? 1);
  const cashFlows = [-invest];
  const yearly: YearlySimple[] = [];
  let npv = -invest;
  for (let y = 1; y <= years; y++) {
    const infl = Math.pow(1 + inflation, y);
    const revenue = (capacity * util[y - 1] * price * infl) / MILLION;
    const cost = revenue * costRatio;
    const net = revenue - cost;
    yearly.push({ year: y, utilization: util[y - 1], revenue, cost, net });
    cashFlows.push(net);
    npv += net / Math.pow(1 + discount, y);
  }
  const irr = irrOf(cashFlows);
  const bep = Math.min(99, Math.round(costRatio * 0.4 * 100)); // فرض: ۴۰٪ هزینه‌ها ثابت
  // سال عادی به قیمت ثابت — همان مبنای موتور تفصیلی (نه سودِ تورم‌خوردهٔ آخرین سال)
  const steadyNet = (capacity * price / MILLION) * (1 - costRatio);
  const ror = invest > 0 ? +(((steadyNet * MILLION) / invest) * 100).toFixed(1) : 0;
  const pbp = steadyNet > 0 ? +((invest / (steadyNet * MILLION)) * 12).toFixed(1) : null;
  return { npv: Math.round(npv), irr: irr !== null ? +irr.toFixed(1) : null, bep, invest: Math.round(invest / MILLION), ror, pbp, yearly };
}

/* ── سرمایه‌گذاری ثابت و در گردش (جدول‌های ۱۹/۲۰/۲۱ اکسل) ── */
export interface Investment {
  land: number; sitePrep: number; building: number; installations: number;
  labEquipment: number; vehicles: number; officeFurniture: number;
  machinery: number; itemsSum: number; contingencyRate: number; contingency: number;
  preOpTraining: number; fixedCapitalRial: number;
  workingCapitalFormula: number; workingCapitalRial: number; totalInvestRial: number;
  annualPersonnelCost: number; directAt100Rial: number; energyAt100Rial: number; rentRial: number;
}

export function computeInvestment(w: Draft): Investment {
  const fc = w.finance?.fixedCapitalItems ?? {};
  const machinery = (w.technical?.machinery ?? []).reduce((s, m) => s + n(m.qty) * n(m.unitPrice), 0);
  const itemsSum = Object.values(fc).reduce<number>((s, v) => s + n(v), 0) + machinery;
  const contingencyRate = w.finance ? n(w.finance.contingencyRate) : 0.05;
  const contingency = itemsSum * contingencyRate;

  const personnel = (w.personnel ?? []).filter((p) => p.position);
  const monthlySalarySum = personnel.reduce((s, p) => s + n(p.count) * n(p.salary), 0);
  const insuranceRate = n(w.costs?.insuranceRate);
  const bonusMonths = n(w.costs?.bonusMonths);
  const annualPersonnelCost = monthlySalarySum * 12 * (1 + insuranceRate) + monthlySalarySum * bonusMonths;
  const preOpTraining = annualPersonnelCost * 0.02; // جدول ۲۰ — آموزش پرسنل، ۲٪ حقوق سالانه

  const fixedCapitalRial = itemsSum + contingency + preOpTraining;
  const directAt100Rial = (w.costs?.direct ?? []).filter((x) => x.name).reduce((s, x) => s + n(x.annualQty) * n(x.unitCost), 0);
  const energyAt100Rial = (w.costs?.energy ?? []).filter((x) => x.item).reduce((s, x) => s + n(x.annualCost), 0);
  const rentRial = n(w.costs?.annualRent);

  // جدول ۲۱: سه ماه از (حقوق + هزینهٔ مستقیم + اجاره) + ۱۵ روز انرژی
  const workingCapitalFormula = (annualPersonnelCost + directAt100Rial + rentRial) / 4 + energyAt100Rial * (15 / 365);
  const overrideWC = n(w.finance?.workingCapitalOverride);
  const workingCapitalRial = overrideWC > 0 ? overrideWC : workingCapitalFormula;

  return {
    land: n(fc.land), sitePrep: n(fc.sitePrep), building: n(fc.building), installations: n(fc.installations),
    labEquipment: n(fc.labEquipment), vehicles: n(fc.vehicles), officeFurniture: n(fc.officeFurniture),
    machinery, itemsSum, contingencyRate, contingency, preOpTraining, fixedCapitalRial,
    workingCapitalFormula, workingCapitalRial, totalInvestRial: fixedCapitalRial + workingCapitalRial,
    annualPersonnelCost, directAt100Rial, energyAt100Rial, rentRial,
  };
}

/* ── موتور تفصیلی ────────────────────────────────────────── */
export interface YearlyDetailed {
  year: number; utilization: number; revenue: number; variableCost: number; fixedCost: number;
  net: number; tax: number; netAfterTax: number; cashFlow: number; discountedCashFlow: number; cumulativeDiscounted: number;
  depreciation?: number;
}
export interface CostBreakdown {
  personnel: number; direct: number; energy: number; rent: number; maintenance: number;
  depreciation: number; overhead: number; contingency: number; fixedAt100: number; variableAt100: number;
}
export interface DetailedKPIs {
  /** null = تعریف‌نشده (IRR: جریان نقدی بدون تغییر علامت؛ BEP: حاشیهٔ مشارکت صفر یا منفی، یعنی هرگز سربه‌سر نمی‌شود) */
  npv: number; irr: number | null; bep: number | null; invest: number;
  ror: number; pbp: number | null; adjRor: number; adjPbp: number | null;
  employmentRatio: number | null; headcount: number;
  yearly: YearlyDetailed[]; breakdown: CostBreakdown;
  investment: { fixedCapital: number; workingCapital: number; items: Investment };
  revenueAt100: number;
}

export function computeDetailedKPIs(w: Draft): DetailedKPIs {
  const a = w.assumptions ?? {};
  /* فیلد ویزارد و قالب اکسل «projectLifetimeYears» است؛ موتور فقط «projectLifeYears» را می‌خواند
     و عمر واردشدهٔ کاربر نادیده می‌ماند (همیشه ۵ سال). هر دو نام پذیرفته می‌شود، نام فیلد فرم اولویت دارد.
     هم‌تراز با apps/api/app/services/finance_engine.py — هر تغییر باید در هر دو باشد. */
  const lifeRaw = n((a as Record<string, unknown>).projectLifetimeYears as number | string | undefined) || n(a.projectLifeYears);
  const years = Math.max(1, Math.min(15, Math.round(lifeRaw || DEFAULT_YEARS)));
  const utilDefault = Array.from({ length: years }, (_, i) => DEFAULT_UTILIZATION[i] ?? 1);
  /* ضریب بهره‌برداری: مقادیر واردشده برای سال‌های اول، پیش‌فرض برای بقیه.
     قبلاً اگر طول آرایه با عمر پروژه برابر نبود، همهٔ مقادیر کاربر دور ریخته می‌شد. */
  const util: (number | null)[] = utilDefault.map((_, i) => {
    const x = Array.isArray(a.utilization) ? a.utilization[i] : undefined;
    return x === '' || x == null ? null : n(x);
  });
  const inflation = n(a.inflation);
  const discount = n(a.discount);
  const taxRate = a.taxRate != null && n(a.taxRate) > 0 ? n(a.taxRate) : TAX_RATE;

  const items = (w.products ?? []).filter((p) => p.name && (n(p.nominalCapacity) || n(p.practicalCapacity)));
  const revenueAtUtil = (u: number) => (items.length
    ? items.reduce((s, it) => s + (n(it.practicalCapacity) || n(it.nominalCapacity)) * u * n(it.price), 0) / MILLION
    : (n(a.capacity) * u * n(a.price)) / MILLION);

  /* درآمد سال: اگر کاربر «تعداد تولید» آن سال را صریح داده (جدول ۲ اکسل)
     همان مبناست، وگرنه ظرفیت × درصد بهره‌برداری. */
  const revenueForYear = (yearIdx: number, u: number) => {
    if (!items.length) return (n(a.capacity) * u * n(a.price)) / MILLION;
    return items.reduce((s, it) => {
      const ov = it.yearlyQty?.[yearIdx];
      const qty = ov !== undefined && ov !== null && ov !== '' ? n(ov) : (n(it.practicalCapacity) || n(it.nominalCapacity)) * u;
      return s + qty * n(it.price);
    }, 0) / MILLION;
  };

  const inv = computeInvestment(w);
  const directAt100 = inv.directAt100Rial / MILLION;
  const energyItems = (w.costs?.energy ?? []).filter((x) => x.item);
  const energyFixed = energyItems.reduce((s, x) => s + n(x.annualCost) * (1 - n(x.variablePortion)), 0) / MILLION;
  const energyVarAt100 = energyItems.reduce((s, x) => s + n(x.annualCost) * n(x.variablePortion), 0) / MILLION;
  const headcount = (w.personnel ?? []).filter((p) => p.position).reduce((s, p) => s + n(p.count), 0);
  const personnelAnnual = inv.annualPersonnelCost / MILLION;
  const rent = inv.rentRial / MILLION;
  const maintenance = (inv.fixedCapitalRial * n(w.costs?.maintenanceRate)) / MILLION;
  // استهلاک: زمین مستهلک نمی‌شود؛ مبلغ سال‌به‌سال تا سقف ارزش دارایی (گام ۱۵)
  const depreciableBase = Math.max(0, inv.fixedCapitalRial - inv.land) / MILLION;
  const depreciation = depreciableBase * n(w.costs?.depreciationRate);

  const preSum = personnelAnnual + energyFixed + energyVarAt100 + rent + maintenance + depreciation + directAt100;
  const opContingency = preSum * 0.05;
  const overhead = (preSum + opContingency) * 0.05;

  const fixedAt100 = personnelAnnual + energyFixed + rent + maintenance + depreciation + opContingency + overhead;
  const variableAt100 = directAt100 + energyVarAt100;

  let investRial = inv.totalInvestRial;
  if (investRial <= 0) investRial = n(a.invest);

  const yearly: YearlyDetailed[] = [];
  const cashFlows = [-investRial / MILLION];
  let npv = -investRial / MILLION;
  let cumulative = -investRial / MILLION;
  let accumulatedDep = 0;

  for (let y = 1; y <= years; y++) {
    const uY = util[y - 1] == null ? utilDefault[y - 1] : (util[y - 1] as number);
    const inflMul = Math.pow(1 + inflation, y);
    const revenue = revenueForYear(y - 1, uY) * inflMul;
    const variableCost = variableAt100 * uY * inflMul;
    // استهلاک هزینهٔ غیرنقدی است و با تورم بالا نمی‌رود
    const depY = Math.min(depreciation, Math.max(0, depreciableBase - accumulatedDep));
    accumulatedDep += depY;
    const fixedCost = (fixedAt100 - depreciation) * inflMul + depY;
    const net = revenue - (variableCost + fixedCost);
    const tax = Math.max(0, net) * taxRate;
    const netAfterTax = net - tax;
    let cf = netAfterTax + depY;
    if (y === years) cf += inv.workingCapitalRial / MILLION;   // بازیافت سرمایه در گردش
    const discountedCf = cf / Math.pow(1 + discount, y);
    cumulative += discountedCf;
    yearly.push({ year: y, utilization: uY, revenue, variableCost, fixedCost, net, tax, netAfterTax, depreciation: depY, cashFlow: cf, discountedCashFlow: discountedCf, cumulativeDiscounted: cumulative });
    cashFlows.push(cf);
    npv += discountedCf;
  }

  const irr = irrOf(cashFlows);
  const revenue100 = revenueAtUtil(1);
  const contribution100 = revenue100 - variableAt100;
  // حاشیهٔ مشارکت ≤ ۰ → هرگز سربه‌سر نمی‌شود (null، نه ۰ که یعنی «از ابتدا سودده»). سقف ۱۵۰٪ برداشته شد.
  const bepPct = contribution100 > 0 ? (fixedAt100 / contribution100) * 100 : null;

  /* سال عادی به قیمت ثابت: ظرفیت کامل، بدون تورم (روش متداول طرح‌های توجیهی/کامفار).
     قبلاً سود «آخرین سالِ تورم‌خورده» مبنا بود؛ با تورم ۳۰٪ در سال هفتم سود ~۶ برابر می‌شد و
     دورهٔ بازگشت سرمایهٔ ۱٬۷۰۰ میلیارد ریالی «۴ ماه» درمی‌آمد. هم‌تراز با finance_engine.py. */
  const steadyNet = revenue100 - variableAt100 - fixedAt100;
  const ror = investRial > 0 ? +(((steadyNet * MILLION) / investRial) * 100).toFixed(1) : 0;
  const pbp = steadyNet > 0 ? +((investRial / (steadyNet * MILLION)) * 12).toFixed(1) : null;
  const adjNetBase = steadyNet + overhead;
  const adjRor = investRial > 0 ? +(((adjNetBase * MILLION) / investRial) * 100).toFixed(1) : 0;
  const adjPbp = adjNetBase + depreciation > 0 ? +((investRial / ((adjNetBase + depreciation) * MILLION)) * 12).toFixed(1) : null;
  const employmentRatio = headcount > 0 ? +((investRial / MILLION) / headcount).toFixed(1) : null;

  return {
    npv: Math.round(npv), irr: irr !== null ? +irr.toFixed(1) : null,
    bep: bepPct !== null ? +bepPct.toFixed(1) : null,
    invest: Math.round(investRial / MILLION),
    ror, pbp, adjRor, adjPbp, employmentRatio, headcount, yearly,
    breakdown: { personnel: personnelAnnual, direct: directAt100, energy: energyFixed + energyVarAt100, rent, maintenance, depreciation, overhead, contingency: opContingency, fixedAt100, variableAt100 },
    investment: { fixedCapital: Math.round(inv.fixedCapitalRial / MILLION), workingCapital: Math.round(inv.workingCapitalRial / MILLION), items: inv },
    revenueAt100: revenue100,
  };
}

/* ── تحلیل حساسیت ────────────────────────────────────────── */
export interface SensitivityPoint { delta: number; npv: number; irr: number | null }
export interface SensitivityResult { variable: 'price' | 'variableCost' | 'invest' | 'utilization'; label: string; points: SensitivityPoint[]; switchingDelta: number | null }

const STEPS = [-0.2, -0.1, -0.05, 0, 0.05, 0.1, 0.2];

/** طرح را با تغییر درصدیِ یک متغیر بازمحاسبه می‌کند و «نقطهٔ برگشت»
    (درصدی که NPV صفر می‌شود) را هم می‌دهد — همان چیزی که تصمیم‌گیر
    واقعاً می‌خواهد بداند: «چقدر جا برای خطا داریم؟» */
export function sensitivity(w: Draft, variable: SensitivityResult['variable']): SensitivityResult {
  const label = { price: 'قیمت فروش', variableCost: 'هزینهٔ متغیر', invest: 'سرمایه‌گذاری', utilization: 'درصد بهره‌برداری' }[variable];
  const points = STEPS.map((delta) => {
    const k = computeDetailedKPIs(applyDelta(w, variable, delta));
    return { delta, npv: k.npv, irr: k.irr };
  });
  let switchingDelta: number | null = null;
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1], b = points[i];
    if (a.npv === 0) { switchingDelta = a.delta; break; }
    if (a.npv * b.npv < 0) {
      switchingDelta = +(a.delta + ((0 - a.npv) / (b.npv - a.npv)) * (b.delta - a.delta)).toFixed(3);
      break;
    }
  }
  return { variable, label, points, switchingDelta };
}

function applyDelta(w: Draft, variable: SensitivityResult['variable'], d: number): Draft {
  const c: Draft = JSON.parse(JSON.stringify(w));
  const m = 1 + d;
  if (variable === 'price') {
    if (c.products?.length) c.products = c.products.map((p) => ({ ...p, price: n(p.price) * m }));
    else if (c.assumptions) c.assumptions.price = n(c.assumptions.price) * m;
  } else if (variable === 'variableCost') {
    if (c.costs?.direct) c.costs.direct = c.costs.direct.map((x) => ({ ...x, unitCost: n(x.unitCost) * m }));
  } else if (variable === 'invest') {
    if (c.finance?.fixedCapitalItems) {
      c.finance.fixedCapitalItems = Object.fromEntries(Object.entries(c.finance.fixedCapitalItems).map(([k, v]) => [k, n(v) * m]));
    }
    if (c.technical?.machinery) c.technical.machinery = c.technical.machinery.map((x) => ({ ...x, unitPrice: n(x.unitPrice) * m }));
    if (c.assumptions?.invest) c.assumptions.invest = n(c.assumptions.invest) * m;
  } else if (variable === 'utilization') {
    const a = c.assumptions ?? (c.assumptions = {});
    const base = Array.isArray(a.utilization) && a.utilization.length ? a.utilization : DEFAULT_UTILIZATION;
    a.utilization = base.map((u) => Math.min(1, n(u) * m));
  }
  return c;
}

/* ── ماتریس BCG ──────────────────────────────────────────── */
export type BcgQuadrant = 'star' | 'cashCow' | 'questionMark' | 'dog';
export const BCG_LABEL: Record<BcgQuadrant, string> = { star: 'ستاره', cashCow: 'گاو شیرده', questionMark: 'علامت سؤال', dog: 'سگ' };

/** رشد بازار ٪ و سهم نسبی (سهم ما ÷ سهم بزرگ‌ترین رقیب) */
export function bcgQuadrant(growthRate: number, marketShare: number, competitorMaxShare: number, growthThreshold = 10): { quadrant: BcgQuadrant; relativeShare: number } {
  const relativeShare = competitorMaxShare > 0 ? marketShare / competitorMaxShare : marketShare > 0 ? 2 : 0;
  const highGrowth = growthRate >= growthThreshold;
  const highShare = relativeShare >= 1;
  const quadrant: BcgQuadrant = highGrowth ? (highShare ? 'star' : 'questionMark') : highShare ? 'cashCow' : 'dog';
  return { quadrant, relativeShare: +relativeShare.toFixed(2) };
}
