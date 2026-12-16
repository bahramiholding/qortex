/* تولید فیکسچر تطابق: ورودی‌ها + خروجی موتور TypeScript.
   بک‌اند پایتون باید دقیقاً همین اعداد را بدهد. */
import fs from 'node:fs';
import path from 'node:path';
import { computeDetailedKPIs, computeInvestment } from '../src/lib/engine/finance.ts';

const cases = [
  {
    name: 'کارخانهٔ پنل خورشیدی — طرح کامل',
    draft: {
      products: [
        { name: 'پنل خورشیدی', unit: 'عدد', nominalCapacity: 12000, practicalCapacity: 9500, price: 38000000, yearlyQty: ['', '', '', '', ''] },
        { name: 'اینورتر', unit: 'عدد', nominalCapacity: 4000, practicalCapacity: 3200, price: 61000000, yearlyQty: [800, '', '', '', ''] },
      ],
      personnel: [
        { position: 'اپراتور خط', count: 14, salary: 145000000, level: 'دیپلم' },
        { position: 'مهندس تولید', count: 3, salary: 320000000, level: 'کارشناسی' },
      ],
      technical: { machinery: [{ name: 'خط مونتاژ', qty: 2, unitPrice: 9500000000 }, { name: 'تستر', qty: 1, unitPrice: 1200000000 }] },
      costs: {
        direct: [{ name: 'سلول خورشیدی', annualQty: 570000, unitCost: 340000 }, { name: 'شیشهٔ سکوریت', annualQty: 9500, unitCost: 2100000 }],
        energy: [{ item: 'برق', annualCost: 4800000000, variablePortion: 0.7 }, { item: 'گاز', annualCost: 900000000, variablePortion: 0.3 }],
        annualRent: 3600000000, insuranceRate: 0.23, bonusMonths: 2, maintenanceRate: 0.04, depreciationRate: 0.1,
      },
      finance: {
        fixedCapitalItems: { land: 22000000000, sitePrep: 3000000000, building: 41000000000, installations: 7500000000, labEquipment: 2400000000, vehicles: 5000000000, officeFurniture: 1100000000 },
        contingencyRate: 0.05, workingCapitalOverride: 0,
      },
      assumptions: { inflation: 0.28, discount: 0.3, utilization: [0.3, 0.5, 0.7, 1, 1] },
    },
  },
  {
    name: 'طرح خدماتی کوچک — بدون ماشین‌آلات',
    draft: {
      products: [{ name: 'خدمت مشاوره', unit: 'نفرساعت', nominalCapacity: 9000, practicalCapacity: 7200, price: 9500000, yearlyQty: ['', '', '', '', '', '', ''] }],
      personnel: [{ position: 'مشاور', count: 5, salary: 280000000 }],
      costs: { direct: [], energy: [{ item: 'برق', annualCost: 240000000, variablePortion: 0.2 }], annualRent: 1200000000, insuranceRate: 0.23, bonusMonths: 2, maintenanceRate: 0.02, depreciationRate: 0.15 },
      finance: { fixedCapitalItems: { officeFurniture: 900000000 }, contingencyRate: 0.05 },
      assumptions: { inflation: 0.3, discount: 0.35, projectLifeYears: 7, utilization: [0.4, 0.6, 0.8, 1, 1, 1, 1] },
    },
  },
  {
    name: 'طرح زیان‌ده — NPV منفی، IRR بدون ریشه',
    draft: {
      products: [{ name: 'محصول', unit: 'عدد', nominalCapacity: 100, practicalCapacity: 80, price: 1000000, yearlyQty: ['', '', '', '', ''] }],
      personnel: [{ position: 'کارگر', count: 20, salary: 200000000 }],
      costs: { direct: [{ name: 'ماده', annualQty: 5000, unitCost: 900000 }], energy: [], annualRent: 2000000000, insuranceRate: 0.23, bonusMonths: 2, maintenanceRate: 0.05, depreciationRate: 0.1 },
      finance: { fixedCapitalItems: { building: 30000000000 }, contingencyRate: 0.05 },
      assumptions: { inflation: 0.1, discount: 0.4 },
    },
  },
  {
    name: 'حالت ساده — بدون محصول، با فرضیات کلی',
    draft: {
      products: [], personnel: [],
      costs: { direct: [], energy: [] },
      finance: { fixedCapitalItems: {}, contingencyRate: 0.05 },
      assumptions: { capacity: 5000, price: 12000000, invest: 40000000000, inflation: 0.25, discount: 0.3 },
    },
  },
];

const fixture = cases.map((c) => ({
  name: c.name,
  draft: c.draft,
  investment: computeInvestment(c.draft),
  kpis: computeDetailedKPIs(c.draft),
}));

// مسیر قبلی (backend-additions/…) از ساختار قدیمی مانده بود و فیکسچر واقعی را به‌روز نمی‌کرد
const out = path.resolve(path.dirname(new URL(import.meta.url).pathname), '../../apps/api/tests/engine_fixture.json');
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, JSON.stringify(fixture, null, 1));
console.log(`fixture written: ${fixture.length} cases → ${out}`);
for (const f of fixture) console.log(`  ${f.name.padEnd(42)} NPV=${f.kpis.npv}  IRR=${f.kpis.irr}  BEP=${f.kpis.bep}`);
