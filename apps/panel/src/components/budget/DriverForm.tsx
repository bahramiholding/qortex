'use client';
/* فرم محرک — «فرم هر محرک فقط ورودی‌های همان روش را می‌خواهد» (بخش ۱۳، گام ۳).
   مبالغ در فرم به واحد نمایش کاربرند (پیش‌فرض میلیون ریال) و پیش از ارسال ریال می‌شوند (meta.formToParams). */
import { Button, Field, Icon, Input, Select } from '@/components/ui';
import { T } from '@/components/ui/T';
import { Opt } from '@/components/ui/T';
import { METHODS, type DField, unitLabel } from '@/lib/budget/meta';

function FieldInput({ f, value, onChange }: { f: DField; value: any; onChange: (v: string) => void }) {
  if (f.kind === 'select') {
    return (
      <Select value={value ?? ''} onChange={(e) => onChange(e.target.value)}>
        <Opt value="">—</Opt>
        {f.options?.map((o) => <Opt key={o.value} value={o.value}>{o.label}</Opt>)}
      </Select>
    );
  }
  const numeric = f.kind !== 'text';
  return (
    <Input value={value ?? ''} ltr={numeric} inputMode={numeric ? 'decimal' : undefined}
      placeholder={f.kind === 'rate' ? '0.20' : f.kind === 'money' ? unitLabel() : undefined}
      onChange={(e) => onChange(numeric ? e.target.value.replace(/[^\d.,٬۰-۹-]/g, '').replace(/[۰-۹]/g, (d) => String('۰۱۲۳۴۵۶۷۸۹'.indexOf(d))) : e.target.value)} />
  );
}

export function DriverForm({ method, form, onChange, disabled }: {
  method: string; form: Record<string, any>; onChange: (f: Record<string, any>) => void; disabled?: boolean;
}) {
  const spec = METHODS[method];
  if (!spec) return null;
  const set = (k: string, v: any) => onChange({ ...form, [k]: v });
  return (
    <fieldset disabled={disabled} className="grid gap-3">
      <p className="text-xs text-muted"><T>{spec.hint}</T></p>
      {spec.fields.length > 0 && (
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))' }}>
          {spec.fields.map((f) => (
            <Field key={f.key} label={f.label} hint={f.kind === 'money' ? unitLabel() : f.kind === 'rate' ? 'کسر اعشاری؛ ۲۰٪ = 0.20' : undefined}>
              <FieldInput f={f} value={form[f.key]} onChange={(v) => set(f.key, v)} />
            </Field>
          ))}
        </div>
      )}
      {(spec.lists ?? []).map((l) => {
        const rows: any[] = form[l.key] ?? [];
        return (
          <div key={l.key} className="grid gap-2">
            <div className="flex items-center justify-between gap-2">
              <span className="text-sm font-semibold"><T>{l.label}</T></span>
              <Button size="sm" variant="soft" icon="plus" type="button" onClick={() => set(l.key, [...rows, {}])}>{l.addLabel}</Button>
            </div>
            {rows.length === 0 && <div className="text-xs text-muted"><T>هنوز ردیفی اضافه نشده است.</T></div>}
            {rows.map((row, i) => (
              <div key={i} className="driver-row">
                {l.item.map((f) => (
                  <Field key={f.key} label={f.label}>
                    <FieldInput f={f} value={row[f.key]} onChange={(v) => {
                      const next = rows.slice(); next[i] = { ...row, [f.key]: v }; set(l.key, next);
                    }} />
                  </Field>
                ))}
                <Button size="sm" variant="ghost" type="button" aria-label="حذف ردیف" onClick={() => set(l.key, rows.filter((_, j) => j !== i))}>
                  <Icon name="trash" size={14} />
                </Button>
              </div>
            ))}
          </div>
        );
      })}
    </fieldset>
  );
}
