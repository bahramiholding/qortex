'use client';
import { useT } from '@/lib/i18n';
/* قوانین اعتبارسنجی طرح — پورت کامل از دمو (`pageValidation`).

   ══ چه چیزی کم بود ══

   نسخهٔ قبلی فقط یک جدول خواندنی بود با یک کلید فعال/غیرفعال. نسبت به
   دمو این‌ها نبودند: کارت‌های آماری، ساخت/ویرایش/حذف قانون برای
   سوپرادمین، «تنظیم سازمانی» برای مدیر سازمان (تغییر شدت یا خاموشی
   بدون دست‌زدن به قانون سراسری)، و جدول «ثبت‌های اجباری» — یعنی
   مواردی که کسی اعتبارسنجی را دور زده و برای حسابرسی ثبت شده.

   ══ و یک باگ خاموش ══

   بازنویسی سازمانی با **کد** قانون کلید می‌خورد و شکلش
   `{ severity?, disabled? }` است. صفحه `overrides[rule.id]?.isActive`
   می‌خواند، پس بازنویسیِ موجود در دادهٔ اولیه هرگز اثر نداشت. تفسیر
   حالا در `lib/selectors.ts` است — یک‌جا، مثل بقیهٔ شکل‌های رکورد.

   ══ دو نقش، دو اختیار ══

   سوپرادمین قانون سراسری می‌سازد و حذف می‌کند. مدیر سازمان فقط
   می‌تواند برای سازمان خودش شدت را عوض کند یا خاموشش کند — نمی‌تواند
   قانون سراسری را پاک کند. همان قاعدهٔ دمو. */
import { T } from '@/components/ui/T';
import { useMemo, useState } from 'react';
import {
  Badge, Button, Card, Empty, Field, Input, Modal, Note, SectionTitle,
  Select, StatCard, Switch, Table,
} from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useLocalScope, useSession } from '@/lib/store/app-store';
import { VALIDATION_CHECKS } from '@/lib/generated/constants';
import { effectiveRule, ruleOverrideFor, ruleParamText, type ValidationRule } from '@/lib/selectors';
import { fmt, toFaDigits, toJalali } from '@/lib/format';

const CHECKS = VALIDATION_CHECKS as Record<string, { label: string; needsParam: false | 'number' | 'range' }>;

const emptyRule = (): ValidationRule => ({
  id: '', label: '', code: '', field: '', check: 'required',
  param: '', rowKey: '', severity: 'error', hint: '', step: 1, isActive: true,
});

export default function ValidationPage() {
  const t = useT();
  const db = useAppStore((s) => s.db);
  const session = useSession();
  const scope = useLocalScope();   // شناسهٔ محلی، نه شناسهٔ سرور
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);

  const isSuper = session?.role === 'super_admin';
  const orgId = scope.orgId ?? null;
  const rules: ValidationRule[] = db.validationRules ?? [];
  const overrides = db.orgValidationOverrides ?? {};
  const forced = db.forcedSubmissions ?? [];

  const [edit, setEdit] = useState<ValidationRule | null>(null);
  const [del, setDel] = useState<ValidationRule | null>(null);
  const [ovEdit, setOvEdit] = useState<ValidationRule | null>(null);

  /* شمارش روی قانونِ *مؤثر* است نه سراسری — مدیر سازمان باید ببیند در
     سازمانِ خودش چند قانون واقعاً فعال است. */
  const stats = useMemo(() => {
    const eff = rules.map((r) => (isSuper ? { ...r, overridden: false } : effectiveRule(r, overrides, orgId)));
    return {
      active: eff.filter((r) => r.isActive).length,
      blocking: eff.filter((r) => r.isActive && r.severity === 'error').length,
      warning: eff.filter((r) => r.isActive && r.severity === 'warning').length,
      forced: forced.length,
    };
  }, [rules, overrides, orgId, isSuper, forced.length]);

  const saveRule = (r: ValidationRule) => {
    const code = String(r.code ?? '').trim();
    const label = String(r.label ?? '').trim();
    if (!label) { toast('عنوان قانون را وارد کنید.', 'error'); return; }
    if (!code) { toast('کد یکتای قانون را وارد کنید.', 'error'); return; }
    if (rules.some((x) => x.code === code && x.id !== r.id)) { toast('این کد از قبل استفاده شده.', 'error'); return; }
    if (!String(r.field ?? '').trim()) { toast('مسیر فیلد را وارد کنید.', 'error'); return; }

    /* پارامتر بسته به نوع بررسی تفسیر می‌شود: عدد، بازه، یا هیچ. */
    const needs = CHECKS[r.check ?? '']?.needsParam;
    let param: unknown;
    if (needs === 'number') param = Number(r.param) || 0;
    else if (needs === 'range') {
      const parts = String(r.param ?? '').split(/[,،-]/).map((x) => Number(x.trim()) || 0);
      param = [parts[0] ?? 0, parts[1] ?? 0];
    }

    commit((d: any) => {
      const rec = { ...r, code, label, param, step: Number(r.step) || 1 };
      d.validationRules = r.id
        ? (d.validationRules ?? []).map((x: ValidationRule) => (x.id === r.id ? rec : x))
        : [...(d.validationRules ?? []), { ...rec, id: `vr${Date.now()}` }];
    });
    setEdit(null);
    toast(r.id ? 'قانون به‌روز شد.' : `قانون «${label}» ساخته شد.`, 'success');
  };

  const setOverride = (rule: ValidationRule, patch: { severity?: string; disabled?: boolean } | null) => {
    commit((d: any) => {
      d.orgValidationOverrides = d.orgValidationOverrides ?? {};
      const key = orgId ?? '_platform';
      const cur = { ...(d.orgValidationOverrides[key] ?? {}) };
      if (patch === null) delete cur[rule.code ?? ''];
      else cur[rule.code ?? ''] = patch;
      d.orgValidationOverrides[key] = cur;
    });
    toast(patch === null ? 'به پیش‌فرض سراسری برگشت.' : 'تنظیم سازمانی ذخیره شد.', 'success');
    setOvEdit(null);
  };

  return (
    <div className="grid gap-3">
      <PageHeader icon="check" title="قوانین اعتبارسنجی"
        sub={`${toFaDigits(fmt(rules.length))} قانون — روی ویزارد و ثبت طرح اعمال می‌شود`}
        action={isSuper
          ? <Button variant="primary" icon="plus" onClick={() => setEdit(emptyRule())}><T>قانون جدید</T></Button>
          : undefined} />

      <Note tone="info">
        {isSuper
          ? <T>قوانین سراسری‌اند و روی همهٔ سازمان‌ها اعمال می‌شوند. هر سازمان می‌تواند شدت یک قانون را کم یا زیاد کند یا خاموشش کند، ولی نمی‌تواند قانون سراسری را حذف کند.</T>
          : <T>قوانین سراسری را سوپرادمین تعریف می‌کند. شما می‌توانید برای سازمان خودتان شدت هر قانون را تغییر دهید یا غیرفعالش کنید.</T>}
      </Note>

      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))' }}>
        <StatCard icon="check" label="قانون فعال" value={toFaDigits(fmt(stats.active))} />
        <StatCard icon="alert" label="قانون بازدارنده" value={toFaDigits(fmt(stats.blocking))} tone="danger" />
        <StatCard icon="clock" label="هشدار" value={toFaDigits(fmt(stats.warning))} tone="warning" />
        <StatCard icon="shield" label="ثبت اجباری ثبت‌شده" value={toFaDigits(fmt(stats.forced))}
          tone={stats.forced ? 'danger' : 'accent'} />
      </div>

      <Card>
        <Table nowrapHead
          head={['قانون', 'فیلد', 'نوع بررسی', 'پارامتر', 'شدت مؤثر', 'وضعیت', 'عملیات']}
          empty={<Empty icon="check" title="قانونی تعریف نشده" />}>
          {rules.map((r) => {
            const eff = isSuper ? { ...r, overridden: false } : effectiveRule(r, overrides, orgId);
            const ov = ruleOverrideFor(overrides, orgId, r);
            const chk = CHECKS[r.check ?? ''];
            return (
              <tr key={r.id ?? r.code}>
                <td>
                  <div className="font-semibold text-sm">{r.label}</div>
                  <div className="text-faint text-xs en">{r.code}</div>
                  {r.hint && <div className="text-xs text-muted">{r.hint}</div>}
                </td>
                <td className="en text-xs text-muted">{r.field}</td>
                <td className="text-sm">{chk?.label ?? r.check}</td>
                <td className="num">{ruleParamText(r.param) ?? '—'}</td>
                <td>
                  <div className="flex gap-1 flex-wrap">
                    <Badge tone={eff.severity === 'error' ? 'danger' : 'warning'}>
                      {eff.severity === 'error' ? 'خطا (بازدارنده)' : 'هشدار'}
                    </Badge>
                    {ov && <Badge tone="accent"><T>سازمانی</T></Badge>}
                  </div>
                </td>
                <td>
                  {isSuper
                    ? <Switch checked={r.isActive !== false} ariaLabel={`${t('فعال/غیرفعال')} ${t(r.label ?? '')}`}
                      onChange={(v) => {
                        commit((d: any) => {
                          d.validationRules = (d.validationRules ?? []).map((x: ValidationRule) =>
                            (x.id === r.id ? { ...x, isActive: v } : x));
                        });
                        toast(v ? 'قانون فعال شد.' : 'قانون غیرفعال شد.', 'info');
                      }} />
                    : <Badge tone={eff.isActive !== false ? 'success' : 'default'} dot>
                      {eff.isActive !== false ? 'فعال' : 'غیرفعال'}</Badge>}
                </td>
                <td>
                  <div className="flex gap-1">
                    {isSuper ? (
                      <>
                        <Button size="sm" variant="soft" icon="edit"
                          onClick={() => setEdit({ ...r, param: ruleParamText(r.param) ?? '' })}><T>ویرایش</T></Button>
                        <Button size="sm" variant="danger" icon="trash" aria-label="حذف قانون"
                          onClick={() => setDel(r)} />
                      </>
                    ) : (
                      <>
                        <Button size="sm" variant="soft" icon="settings"
                          onClick={() => setOvEdit(r)}><T>تنظیم سازمانی</T></Button>
                        {ov && (
                          <Button size="sm" variant="ghost" icon="refresh" aria-label="بازگشت به پیش‌فرض"
                            onClick={() => setOverride(r, null)} />
                        )}
                      </>
                    )}
                  </div>
                </td>
              </tr>
            );
          })}
        </Table>
      </Card>

      {/* ثبت‌های اجباری — دور زدن اعتبارسنجی، برای حسابرسی */}
      {forced.length > 0 && (
        <Card>
          <SectionTitle icon="shield" title="ثبت‌های اجباری"
            sub="مواردی که اعتبارسنجی دور زده شده — با دلیل ثبت‌شده" />
          <Table nowrapHead head={['تاریخ', 'طرح', 'کاربر', 'خطاهای دورزده', 'دلیل']}>
            {forced.map((f: any, i: number) => (
              <tr key={f.id ?? i}>
                <td className="num">{f.atISO ? toJalali(f.atISO) : '—'}</td>
                <td className="font-semibold">{f.proposalTitle}</td>
                <td>{f.byName}</td>
                <td className="num">{toFaDigits(fmt(f.bypassedCount ?? 0))}</td>
                <td className="text-sm text-muted">{f.reason}</td>
              </tr>
            ))}
          </Table>
        </Card>
      )}

      <RuleModal rule={edit} onClose={() => setEdit(null)} onSave={saveRule} />

      <OverrideModal rule={ovEdit} current={ovEdit ? ruleOverrideFor(overrides, orgId, ovEdit) : undefined}
        onClose={() => setOvEdit(null)} onSave={(patch) => setOverride(ovEdit as ValidationRule, patch)} />

      <Modal open={!!del} onClose={() => setDel(null)} title="حذف قانون"
        footer={<>
          <Button variant="danger" icon="trash" onClick={() => {
            commit((d: any) => {
              d.validationRules = (d.validationRules ?? []).filter((x: ValidationRule) => x.id !== del?.id);
            });
            toast('قانون حذف شد.', 'success'); setDel(null);
          }}><T>حذف</T></Button>
          <Button variant="soft" onClick={() => setDel(null)}><T>انصراف</T></Button>
        </>}>
        <div className="text-sm"><T>قانون</T> «{del?.label}» <T>برای همهٔ سازمان‌ها حذف شود؟</T></div>
      </Modal>
    </div>
  );
}


function RuleModal({ rule, onClose, onSave }: {
  rule: ValidationRule | null; onClose: () => void; onSave: (r: ValidationRule) => void;
}) {
  const [draft, setDraft] = useState<ValidationRule | null>(null);
  const key = rule?.id ?? rule?.code ?? '';
  const cur = draft && (draft.id ?? draft.code ?? '') === key ? draft : rule;
  const set = (p: Partial<ValidationRule>) => setDraft({ ...(cur as ValidationRule), ...p });
  const close = () => { setDraft(null); onClose(); };
  const needs = CHECKS[cur?.check ?? '']?.needsParam;

  return (
    <Modal open={!!rule} onClose={close} wide title={rule?.id ? `ویرایش قانون «${rule.label}»` : 'قانون اعتبارسنجی جدید'}
      footer={<>
        <Button variant="primary" icon="check" onClick={() => { onSave(cur as ValidationRule); setDraft(null); }}>
          <T>ذخیرهٔ قانون</T></Button>
        <Button variant="soft" onClick={close}><T>انصراف</T></Button>
      </>}>
      {cur && (
        <div className="grid gap-2">
          <Field label="عنوان" hint="همین متن به کاربر نشان داده می‌شود">
            <Input value={cur.label ?? ''} onChange={(e) => set({ label: e.target.value })}
              placeholder="مثلاً عنوان طرح الزامی است" />
          </Field>

          <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
            <Field label="کد یکتا">
              <Input ltr value={cur.code ?? ''} onChange={(e) => set({ code: e.target.value })} placeholder="market.share" />
            </Field>
            <Field label="مسیر فیلد">
              <Input ltr value={cur.field ?? ''} onChange={(e) => set({ field: e.target.value })}
                placeholder="market.targetSharePercent" />
            </Field>
          </div>

          <Note tone="info">
            <T>برای شاخص‌های محاسبه‌شده از پیشوند</T>{' '}
            <span className="en">__kpi.</span>{' '}
            <T>استفاده کنید — مثل</T> <span className="en">__kpi.npv</span> <T>یا</T> <span className="en">__kpi.irr</span>
          </Note>

          <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
            <Field label="نوع بررسی">
              <Select value={cur.check ?? 'required'} onChange={(e) => set({ check: e.target.value, param: '' })}>
                {Object.entries(CHECKS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
              </Select>
            </Field>
            <Field label="شدت">
              <Select value={cur.severity ?? 'error'} onChange={(e) => set({ severity: e.target.value })}>
                <option value="error">خطا — جلوی ثبت را می‌گیرد</option>
                <option value="warning">هشدار — فقط اطلاع‌رسانی</option>
              </Select>
            </Field>
          </div>

          {/* فیلد پارامتر فقط وقتی نشان داده می‌شود که این نوع بررسی
              واقعاً پارامتر بخواهد — وگرنه کاربر عددی وارد می‌کند که
              هیچ‌جا خوانده نمی‌شود. */}
          {needs && (
            <Field label={needs === 'range' ? 'بازه — «حداقل,حداکثر»' : 'پارامتر (عدد)'}
              hint={needs === 'range' ? 'مثلاً ۵,۶۰' : 'مثلاً ۵۰'}>
              <Input ltr value={String(cur.param ?? '')} onChange={(e) => set({ param: e.target.value })}
                placeholder={needs === 'range' ? '5,60' : '50'} />
            </Field>
          )}

          <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
            <Field label="کلید ردیف (برای جدول‌ها)" hint="فقط برای بررسی‌های ردیفی — وگرنه خالی">
              <Input ltr value={cur.rowKey ?? ''} onChange={(e) => set({ rowKey: e.target.value })} />
            </Field>
            <Field label="مرحلهٔ ویزارد">
              <Input ltr inputMode="numeric" value={cur.step ?? 1}
                onChange={(e) => set({ step: Number(e.target.value) || 1 })} />
            </Field>
          </div>

          <Field label="راهنما (اختیاری)" hint="کنار پیام خطا نشان داده می‌شود">
            <Input value={cur.hint ?? ''} onChange={(e) => set({ hint: e.target.value })} />
          </Field>

          <Switch checked={cur.isActive !== false} onChange={(v) => set({ isActive: v })} label="قانون فعال باشد" />
        </div>
      )}
    </Modal>
  );
}


function OverrideModal({ rule, current, onClose, onSave }: {
  rule: ValidationRule | null;
  current?: { severity?: string; disabled?: boolean };
  onClose: () => void;
  onSave: (patch: { severity?: string; disabled?: boolean }) => void;
}) {
  const [draft, setDraft] = useState<{ severity: string; disabled: boolean } | null>(null);
  const base = { severity: current?.severity ?? rule?.severity ?? 'error', disabled: current?.disabled ?? false };
  const cur = draft ?? base;
  const close = () => { setDraft(null); onClose(); };

  return (
    <Modal open={!!rule} onClose={close} title={`تنظیم سازمانی — ${rule?.label ?? ''}`}
      footer={<>
        <Button variant="primary" icon="check" onClick={() => { onSave(cur); setDraft(null); }}>
          <T>ذخیره برای سازمان من</T></Button>
        <Button variant="soft" onClick={close}><T>انصراف</T></Button>
      </>}>
      {rule && (
        <div className="grid gap-2">
          <Note tone="info">
            <T>این تنظیم فقط روی سازمان شما اثر دارد. قانون سراسری دست‌نخورده می‌ماند و سازمان‌های دیگر تغییری نمی‌بینند.</T>
          </Note>
          <Field label="شدت در سازمان من">
            <Select value={cur.severity} onChange={(e) => setDraft({ ...cur, severity: e.target.value })}>
              <option value="error">خطا — جلوی ثبت را می‌گیرد</option>
              <option value="warning">هشدار — فقط اطلاع‌رسانی</option>
            </Select>
          </Field>
          <Switch checked={cur.disabled} onChange={(v) => setDraft({ ...cur, disabled: v })}
            label="این قانون در سازمان من غیرفعال باشد" />
        </div>
      )}
    </Modal>
  );
}
