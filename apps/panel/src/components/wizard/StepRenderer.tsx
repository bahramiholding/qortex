'use client';
/* رندر یک مرحلهٔ کامل از روی بلوک‌های اسکیما (field | section | note | table). */
import { Note } from '@/components/ui';
import type { WizBlock, WizStep } from '@/lib/generated/wizard-schema';
import { FieldRenderer } from './FieldRenderer';
import { TableEditor } from './TableEditor';
import { getPath, setPath, type Draft } from '@/lib/wizard/draft';

export function StepRenderer({ step, draft, onChange, errors }: {
  step: WizStep; draft: Draft; onChange: (d: Draft) => void; errors?: Record<string, string>;
}) {
  /* بلوکِ مشروط فقط وقتی دیده می‌شود که فیلدِ نام‌برده مقدار مورد نظر
     را داشته باشد. مرحلهٔ «بوم» بدون این، هر دو بوم را همزمان نشان
     می‌داد و از کاربر برای هر دو داده می‌خواست — در حالی که توضیح
     خودِ مرحله می‌گوید فقط یکی باید پر شود. */
  const visible = (b: WizBlock) => {
    const cond = (b as { showIf?: { key: string; equals: string } }).showIf;
    if (!cond) return true;
    return getPath(draft, cond.key) === cond.equals;
  };

  return (
    <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))' }}>
      {step.blocks.filter(visible).map((b, i) => {
        if (b.kind === 'section') {
          return (
            <h3 key={i} className="col-span-full font-bold text-md mt-2 pb-1"
              style={{ borderBottom: '1px solid rgb(var(--line))', color: 'rgb(var(--accent-2))' }}>{b.title}</h3>
          );
        }
        if (b.kind === 'note') return <div key={i} className="col-span-full"><Note tone="info">{b.text}</Note></div>;
        if (b.kind === 'table') {
          return (
            <TableEditor key={i} table={b} rows={getPath(draft, b.path) ?? []}
              onChange={(rows) => onChange(setPath(draft, b.path, rows))} />
          );
        }
        return (
          <FieldRenderer key={b.key} field={b} value={getPath(draft, b.key)} error={errors?.[b.key]}
            onChange={(v) => onChange(setPath(draft, b.key, v))} />
        );
      })}
    </div>
  );
}
