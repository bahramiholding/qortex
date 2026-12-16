'use client';
/* پنل درگاه پرداخت / سرویس پیامک — بخش «بدون دانش برنامه‌نویسی».

   ══ ایده ══

   سوپرادمین ارائه‌دهنده را از فهرست انتخاب می‌کند و فقط همان دو سه
   رشته‌ای را می‌چسباند که در پنل آن سرویس دارد — شناسهٔ پذیرنده، کلید
   API، شمارهٔ خط. بلوک JSONی که آداپتور لازم دارد را **سرور** می‌سازد
   (`apps/api/app/services/gateway_presets.py`)، نه این فرم.

   ══ چرا فیلدها اینجا فهرست نشده‌اند ══

   فرم از روی فراداده‌ای که سرور می‌دهد ساخته می‌شود. اگر نام فیلدها
   اینجا هم نوشته می‌شد، دو فهرست داشتیم که بی‌صدا واگرا می‌شوند و بعد
   فرم چیزی می‌فرستد که سرور نمی‌شناسد.

   ══ مقدار محرمانه ══

   سرور کلید را برنمی‌گرداند؛ به‌جایش «••••» می‌دهد. اگر کاربر دست
   نزند، همان ماسک پس فرستاده می‌شود و سرور مقدار قبلی را نگه می‌دارد.
   پس ویرایشِ نام یا وضعیت، کلید را پاک نمی‌کند.

   ══ بدون حالت آزمایشی (v8.3) ══

   پیش‌تر فرم «حالت آزمایشی» را به‌طور پیش‌فرض روشن ذخیره می‌کرد: سرویس پیامک «فعال» و سبز دیده
   می‌شد ولی هیچ پیامکی به سرویس نمی‌رفت، و درگاه در آن حالت پرداخت را بی‌تماس با بانک «موفق» می‌کرد.
   حالا چنین گزینه‌ای نیست؛ دکمهٔ «آزمون» همیشه درخواست واقعی می‌زند. */

import { useCallback, useEffect, useMemo, useState } from 'react';
import { T } from '@/components/ui/T';
import {
  Badge, Button, Card, Empty, Field, Input, Modal, Note,
  SectionTitle, Select, Switch, Table, Textarea,
} from '@/components/ui';
import { toFaDigits, toJalali } from '@/lib/format';
import {
  deleteGateway, listGateways, saveGateway, testGateway,
  type GatewayConfig, type GatewayInput, type GatewayKind, type GatewayPreset,
  type PresetCatalog, type TestOutcome,
} from '@/lib/api/gateway-service';

interface Props {
  kind: GatewayKind;
  catalog: PresetCatalog;
  title: string;
  sub: string;
  icon: string;
  /** توضیح بالای پنل — چرا این تنظیم مهم است */
  intro: string;
  onChanged?: () => void;
}

const BLANK = (preset: string): GatewayInput => ({
  name: '', isActive: false, preset, fields: {},
});

export function GatewayPanel({ kind, catalog, title, sub, icon, intro, onChanged }: Props) {
  const presets: GatewayPreset[] = kind === 'payment' ? catalog.payment : catalog.sms;

  const [rows, setRows] = useState<GatewayConfig[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [open, setOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [form, setForm] = useState<GatewayInput>(() => BLANK(presets[0]?.key ?? catalog.custom));
  const [rawJson, setRawJson] = useState('');
  const [saving, setSaving] = useState(false);

  const [testingId, setTestingId] = useState('');
  const [testPhone, setTestPhone] = useState('');
  /* پیامک: «کد تأیید» همان مسیر الگو را می‌آزماید که ثبت‌نام و بازیابی رمز می‌روند */
  const [testKind, setTestKind] = useState<'otp' | 'text'>('otp');
  const [outcome, setOutcome] = useState<{ id: string; result: TestOutcome } | null>(null);

  const preset = useMemo(
    () => presets.find((p) => p.key === form.preset),
    [presets, form.preset],
  );

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setRows(await listGateways(kind));
      setError('');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'خواندن تنظیمات ناموفق بود.');
    } finally {
      setLoading(false);
    }
  }, [kind]);
  useEffect(() => { void load(); }, [load]);

  const presetLabel = (key: string) =>
    presets.find((p) => p.key === key)?.label ?? (key === catalog.custom ? 'تنظیمات دستی' : key);

  const openNew = () => {
    setEditingId(null);
    setForm(BLANK(presets[0]?.key ?? catalog.custom));
    setRawJson('');
    setOpen(true);
  };

  const openEdit = (row: GatewayConfig) => {
    setEditingId(row.id);
    setForm({
      name: row.name, isActive: row.isActive,
      preset: row.preset, fields: { ...row.fields },
    });
    setRawJson('');
    setOpen(true);
  };

  const setField = (key: string, value: string) =>
    setForm((f) => ({ ...f, fields: { ...f.fields, [key]: value } }));

  const submit = async () => {
    setSaving(true);
    setError('');
    try {
      const input: GatewayInput = { ...form, name: form.name.trim() || presetLabel(form.preset) };
      if (form.preset === catalog.custom) {
        try {
          input.rawConfig = JSON.parse(rawJson || '{}');
        } catch {
          setError('بلوک تنظیمات JSON معتبر نیست.');
          return;
        }
      }
      await saveGateway(kind, input, editingId ?? undefined);
      setOpen(false);
      await load();
      onChanged?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'ذخیره ناموفق بود.');
    } finally {
      setSaving(false);
    }
  };

  const runTest = async (row: GatewayConfig) => {
    setTestingId(row.id);
    setError('');
    setOutcome(null);
    try {
      setOutcome({ id: row.id, result: await testGateway(kind, row.id, testPhone, kind === 'sms' ? testKind : undefined) });
    } catch (e) {
      setError(e instanceof Error ? e.message : 'آزمون انجام نشد.');
    } finally {
      setTestingId('');
    }
  };

  const remove = async (row: GatewayConfig) => {
    setError('');
    try {
      await deleteGateway(kind, row.id);
      await load();
      onChanged?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'حذف ناموفق بود.');
    }
  };

  const activeRow = rows.find((r) => r.isActive);

  return (
    <Card>
      <SectionTitle icon={icon} title={title} sub={sub}
        action={<Button size="sm" variant="soft" icon="plus" onClick={openNew}><T>افزودن</T></Button>} />

      <Note tone={activeRow ? 'success' : 'warning'}>
        {activeRow
          ? `${presetLabel(activeRow.preset)} فعال است. با دکمهٔ «آزمون» مطمئن شوید واقعاً کار می‌کند.`
          : intro}
      </Note>
      {error && <Note tone="danger">{error}</Note>}

      <Table nowrapHead head={['نام', 'ارائه‌دهنده', 'وضعیت', 'آخرین تغییر', '']}
        empty={<Empty icon={icon} title="هنوز چیزی تنظیم نشده"
          hint="با دکمهٔ «افزودن»، ارائه‌دهنده را انتخاب کنید و کلیدهایش را بچسبانید." />}>
        {loading ? [] : rows.map((r) => (
          <tr key={r.id}>
            <td className="font-semibold">{r.name}</td>
            <td>
              <Badge tone="accent">{presetLabel(r.preset)}</Badge>
              {r.unreadable && <Badge tone="danger">ناخوانا</Badge>}
            </td>
            <td><Badge tone={r.isActive ? 'success' : 'default'} dot>{r.isActive ? 'فعال' : 'غیرفعال'}</Badge></td>
            <td className="num text-muted">{r.updatedAtISO ? toJalali(r.updatedAtISO) : '—'}</td>
            <td>
              <div className="flex gap-1 flex-wrap">
                <Button size="sm" variant="soft" icon="check" disabled={testingId === r.id}
                  onClick={() => void runTest(r)}>
                  {testingId === r.id ? <T>در حال آزمون…</T> : <T>آزمون</T>}
                </Button>
                <Button size="sm" variant="ghost" icon="edit" onClick={() => openEdit(r)}><T>ویرایش</T></Button>
                <Button size="sm" variant="ghost" icon="trash" aria-label="حذف" onClick={() => void remove(r)} />
              </div>
            </td>
          </tr>
        ))}
      </Table>

      {kind === 'sms' && (
        <div className="grid gap-2 mt-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
          <Field label="شمارهٔ گیرندهٔ پیامک آزمون"
            hint="پیامک واقعاً به همین شماره فرستاده می‌شود.">
            <Input ltr inputMode="numeric" value={testPhone} placeholder="09120000000" data-testid="sms-test-phone"
              onChange={(e) => setTestPhone(e.target.value)} />
          </Field>
          <Field label="نوع آزمون" hint="«کد تأیید» همان مسیری است که ثبت‌نام و فراموشی رمز از آن می‌روند">
            <div className="flex gap-1">
              <Button type="button" size="sm" variant={testKind === 'otp' ? 'primary' : 'ghost'} onClick={() => setTestKind('otp')}><T>کد تأیید (الگو)</T></Button>
              <Button type="button" size="sm" variant={testKind === 'text' ? 'primary' : 'ghost'} onClick={() => setTestKind('text')}><T>پیامک متنی</T></Button>
            </div>
          </Field>
        </div>
      )}

      {outcome && (
        <Note tone={outcome.result.success ? 'success' : 'danger'}>
          <span data-testid="gateway-test-outcome">
            {outcome.result.success
              ? (outcome.result.sentCode
                ? `کد آزمونی ${toFaDigits(outcome.result.sentCode)} با الگو فرستاده شد؛ پیامک رسیده را با همین کد مقایسه کنید.`
                : 'آزمون موفق بود؛ سرویس پاسخ درست داد.')
              : 'آزمون ناموفق بود.'}
            {!outcome.result.success && outcome.result.reason ? ` ${outcome.result.reason}` : ''}
            {outcome.result.detail ? ` پاسخ سرویس: ${outcome.result.detail}` : ''}
          </span>
        </Note>
      )}

      {/* ── فرم افزودن/ویرایش ── */}
      <Modal open={open} onClose={() => setOpen(false)}
        title={editingId ? `ویرایش ${form.name || title}` : title} wide
        footer={<>
          <Button variant="ghost" onClick={() => setOpen(false)}><T>انصراف</T></Button>
          <Button variant="primary" icon="save" disabled={saving} onClick={() => void submit()}>
            {saving ? <T>در حال ذخیره…</T> : <T>ذخیره</T>}
          </Button>
        </>}>
        <div className="grid gap-2">
          <Field label="ارائه‌دهنده" hint="یکی را انتخاب کنید تا فقط همان چند فیلد لازم را ببینید">
            <Select value={form.preset}
              onChange={(e) => setForm((f) => ({ ...f, preset: e.target.value, fields: {} }))}>
              {presets.map((p) => <option key={p.key} value={p.key}>{p.label}</option>)}
              <option value={catalog.custom}>{'تنظیمات دستی (JSON)'}</option>
            </Select>
          </Field>

          <Field label="نام دلخواه" hint="برای تشخیص در فهرست — خالی بگذارید تا نام ارائه‌دهنده بنشیند">
            <Input value={form.name} placeholder={presetLabel(form.preset)}
              onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))} />
          </Field>

          {preset?.note && <Note tone="info">{preset.note}</Note>}

          {preset?.fields.map((f) => (
            <Field key={f.key} label={f.label + (f.required ? '' : ' (اختیاری)')} hint={f.hint}>
              {/* کلید/رمز هنگام تایپ دیده نشود (اسکرین‌شات، اشتراک صفحه) و مرورگر ذخیره‌اش نکند */}
              <Input ltr value={form.fields[f.key] ?? ''} placeholder={f.placeholder} data-field={f.key}
                type={f.secret ? 'password' : 'text'} autoComplete={f.secret ? 'new-password' : 'off'}
                onChange={(e) => setField(f.key, e.target.value)} />
            </Field>
          ))}

          {form.preset === catalog.custom && (
            <Field label="بلوک تنظیمات (JSON)"
              hint="مسیر پیشرفته — فقط اگر ارائه‌دهندهٔ شما در فهرست بالا نیست.">
              <Textarea rows={10} value={rawJson} onChange={(e) => setRawJson(e.target.value)}
                placeholder='{"init": {...}, "verify": {...}}' style={{ direction: 'ltr' }} />
            </Field>
          )}

          <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
            <div className="glass-sm p-2">
              <Switch checked={form.isActive} label="فعال"
                onChange={(v) => setForm((f) => ({ ...f, isActive: v }))} />
              <div className="text-xs text-muted mt-1">
                <T>سامانه همیشه از آخرین موردِ فعال استفاده می‌کند.</T>
              </div>
            </div>
          </div>

          {editingId && (
            <Note tone="info">
              <T>کلیدهای محرمانه نمایش داده نمی‌شوند. اگر دست نزنید، همان مقدار قبلی می‌ماند.</T>
            </Note>
          )}
        </div>
      </Modal>
    </Card>
  );
}
