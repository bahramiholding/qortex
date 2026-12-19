/* v8.3.1 — در حالت واقعی (api) هیچ موجودیت نمونه‌ای از seed در حافظهٔ مرورگر بار نمی‌شود (src/lib/store/db.ts):
     node /opt/npm-tools/node_modules/tsx/dist/cli.mjs tests_predeploy/no-demo-data.test.mts */
import assert from 'node:assert/strict';

const results: { name: string; ok: boolean; err?: string }[] = [];
async function test(name: string, fn: () => Promise<void> | void) {
  try { await fn(); results.push({ name, ok: true }); } catch (e) { results.push({ name, ok: false, err: (e as Error).stack }); }
}

const store = new Map<string, string>();
const g = globalThis as any;
g.window = g;
g.localStorage = { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); } };
g.location = { origin: 'https://qortexai.ir', host: 'qortexai.ir', pathname: '/app', search: '' };
process.env.NEXT_PUBLIC_DATA_MODE = 'api';

const { SEED, SCHEMA_VERSION } = await import('../src/lib/generated/seed');
const db = await import('../src/lib/store/db');
const S = SEED as Record<string, any>;
const idsOf = (k: string) => new Set(((S[k] ?? []) as any[]).map((x) => x?.id).filter(Boolean));

await test('state تازه در حالت واقعی: هیچ سازمان، کاربر، طرح، تیکت، اعلان، لایسنس یا مستأجر نمونه‌ای نیست', () => {
  const s = db.freshState();
  for (const k of db.SAMPLE_LISTS) {
    const ids = idsOf(k);
    const left = ((s[k] ?? []) as any[]).filter((x) => ids.has(x?.id));
    assert.equal(left.length, 0, `${k}: ${left.map((x) => x.id).join(',')}`);
  }
  for (const k of db.SAMPLE_MAPS) for (const key of Object.keys(S[k] ?? {})) assert.equal(key in (s[k] ?? {}), false, `${k}.${key}`);
  assert.equal(s.termsAcceptances.length, 0);
  assert.equal(s.apiAccessGrants.length, 0);
  const text = JSON.stringify(s);
  for (const needle of ['admin@qortex.ir', 'ali@ermis.ir', 'شرکت فناوران ارمیس', 'کاتالوگ دیجیتال AR-VR', 'گروه صنعتی الماس']) {
    assert.equal(text.includes(needle), false, needle);
  }
});

await test('دامنهٔ نمونهٔ seed («qortex.ir») جای دامنهٔ واقعی سایت نمی‌نشیند', () => {
  assert.equal(S.platformDomain, 'qortex.ir');
  assert.equal(db.freshState().platformDomain, 'qortexai.ir');
});

await test('تنظیمات و فهرست‌های مرجع می‌مانند (قواعد اعتبارسنجی، قوانین، نرخ افزونه، ظاهر)', () => {
  const s = db.freshState();
  assert.equal(s.validationRules.length, S.validationRules.length);
  assert.equal(s.terms.length, S.terms.length);
  assert.deepEqual(s.addOnRates, S.addOnRates);
  assert.equal(s.schemaVersion, SCHEMA_VERSION);
  assert.equal(s.permissionCatalog.length, S.permissionCatalog.length);
});

await test('دادهٔ ذخیره‌شدهٔ قدیمی: نمونه‌ها پاک می‌شوند و ساختهٔ کاربر واقعی می‌ماند', () => {
  const old = structuredClone(S);
  old.tenants.push({ id: 'tn-real-1', orgId: 'b2c1-real', slug: 'my-company', mode: 'subdomain' });
  old.savedReports = [{ id: 'rep-real', name: 'گزارش من' }];
  old.featureGrants['server-user-uuid'] = ['reports'];
  old.platformDomain = 'custom.example.ir';   // دامنه‌ای که کاربر خودش گذاشته
  store.set(db.LS_KEY, JSON.stringify(old));
  const s = db.loadState();
  assert.deepEqual(s.tenants.map((t: any) => t.id), ['tn-real-1']);
  assert.deepEqual(s.savedReports.map((r: any) => r.id), ['rep-real']);
  assert.deepEqual(Object.keys(s.featureGrants), ['server-user-uuid']);
  assert.equal(s.platformDomain, 'custom.example.ir');
  assert.equal(s.users.length, 0);
  assert.equal(s.orgs.length, 0);
});

await test('ادغام کلیدهای تازه (deepMergeDefaults) نمونه‌های نگاشت‌ها را برنمی‌گرداند', () => {
  const partial: any = { schemaVersion: SCHEMA_VERSION };   // state بی‌کلید — همه از seed ادغام می‌شوند
  store.set(db.LS_KEY, JSON.stringify(partial));
  const s = db.loadState();
  assert.equal(Object.keys(s.featureGrants ?? {}).length, 0);
  assert.equal(Object.keys(s.userProfiles ?? {}).length, 0);
  assert.equal(s.users.length, 0);
});

await test('importState در حالت واقعی هم نمونه‌ها را حذف می‌کند', () => {
  const s = db.importState(JSON.stringify({ state: structuredClone(S) }));
  assert.equal(s.orgs.length, 0);
  assert.equal(s.licenses.length, 0);
});

await test('withoutSamples روی state حالت نمایشی دقیقاً موجودیت‌های seed را برمی‌دارد', () => {
  const s = db.withoutSamples(structuredClone(S));
  for (const k of db.SAMPLE_LISTS) assert.equal((s[k] ?? []).length, 0, k);
});

for (const r of results) console.log(`${r.ok ? '✓' : '✗'} ${r.name}${r.ok ? '' : `\n${r.err}`}`);
const failed = results.filter((r) => !r.ok).length;
console.log(`\n${results.length - failed}/${results.length} passed`);
process.exit(failed ? 1 : 0);
