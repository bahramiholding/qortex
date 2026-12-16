/* فیکسچر تطابق نرخ‌گذاری — خروجی موتور TypeScript، برای مقایسه با پایتون. */
import fs from 'node:fs';
import path from 'node:path';
/* اجرا: node --experimental-strip-types --import ./tests/alias.mjs scripts/make-entitlements-fixture.mjs
   (هوک alias لازم است چون entitlements.ts از «@/» می‌خواند — بدون آن این اسکریپت از ابتدا اجرا نمی‌شد) */
import { priceCart, sellableFeatures } from '../src/lib/entitlements.ts';

const rates = {
  proposal: 2.5, user: 4,
  features: { backup: 6, teamTools: 9, users: 12, roles: 5, trash: 0, budget: 15 },
  volumeTiers: [{ minQty: 10, discountPct: 5 }, { minQty: 25, discountPct: 10 }, { minQty: 50, discountPct: 15 }],
  vatPct: 10,
  budget: { user: 3, calcPack: 1.5, calcPackSize: 100, exportPack: 1.2, exportPackSize: 20, included: { users: 5, calcs: 500, exports: 50 } },
};

const cases = [
  { name: 'سبد خالی', selection: { proposals: 0, users: 0, features: [] } },
  { name: 'کوچک — بدون تخفیف', selection: { proposals: 4, users: 2, features: [] } },
  { name: 'پلهٔ اول ۵٪', selection: { proposals: 10, users: 0, features: [] } },
  { name: 'پلهٔ دوم ۱۰٪', selection: { proposals: 25, users: 12, features: [] } },
  { name: 'پلهٔ سوم ۱۵٪', selection: { proposals: 60, users: 50, features: [] } },
  { name: 'فقط ویژگی', selection: { proposals: 0, users: 0, features: ['backup', 'teamTools', 'users'] } },
  { name: 'ترکیبی کامل', selection: { proposals: 30, users: 7, features: ['backup', 'roles'] } },
  { name: 'ویژگی با نرخ صفر', selection: { proposals: 0, users: 0, features: ['trash'] } },
  { name: 'ویژگی ناشناخته', selection: { proposals: 1, users: 0, features: ['does-not-exist'] } },
  { name: 'عدد اعشاری و منفی', selection: { proposals: 3.9, users: -4, features: [] } },
  // کورتکس پلاس — ماژول بودجه
  { name: 'فعال‌سازی بودجه', selection: { proposals: 0, users: 0, features: ['budget'] } },
  { name: 'بودجه با سهمیه', selection: { proposals: 0, users: 0, features: ['budget'], budgetUsers: 4, budgetCalcPacks: 3, budgetExportPacks: 2 } },
  { name: 'سهمیهٔ بودجه با تخفیف پله', selection: { proposals: 0, users: 0, features: [], budgetUsers: 12, budgetCalcPacks: 25, budgetExportPacks: 50 } },
  { name: 'بودجه اعشاری/منفی', selection: { proposals: 0, users: 0, features: [], budgetUsers: 2.7, budgetCalcPacks: -3, budgetExportPacks: 1 } },
];

const catalog = Object.fromEntries(sellableFeatures().map((f) => [f.key, f.label]));
const fixture = { rates, catalog, cases: cases.map((c) => ({ ...c, result: priceCart(c.selection, rates) })) };

/* دو مصرف‌کننده: آزمون تطابق پایتون و آزمون تطابق دمو (مسیر قبلی «backend-additions» دیگر وجود نداشت) */
for (const rel of ['../apps/api/tests/entitlements_fixture.json', '../demo/tests/fixtures/entitlements_fixture.json']) {
  fs.writeFileSync(path.resolve(rel), JSON.stringify(fixture, null, 1));
}
console.log(`fixture: ${cases.length} سناریو`);
for (const c of fixture.cases) console.log(`  ${c.name.padEnd(24)} جمع=${c.result.subtotal}  تخفیف=${c.result.discount}  نهایی=${c.result.total}`);
