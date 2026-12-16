'use client';
/* ویرایشگر جدول — ردیف‌های پویا با همان ستون‌هایی که در اکسل هستند.
   روی موبایل به کارت تبدیل می‌شود، چون جدول ۵ ستونی در ۳۶۰px خواندنی نیست. */
import { T } from '@/components/ui/T';
import { Button, Empty, Icon, Input, Select } from '@/components/ui';
import { HelpTip } from '@/components/ui/HelpTip';
import type { WizTable } from '@/lib/generated/wizard-schema';
import { blankRow, readCell, writeCell } from '@/lib/wizard/draft';
import { useState } from 'react';
import { toFaDigits, sanitizeNumInput, groupNumInput } from '@/lib/format';
import { NUMERIC_NOTICE, TEXT_NOTICE, numericDropped, textLooksNumeric } from '@/lib/wizard/input-guard';

const MONEY = /(ریال|مبلغ|هزینه|قیمت|حقوق|ارزش)/;

export function TableEditor({ table, rows, onChange }: {
  table: WizTable; rows: any[]; onChange: (rows: any[]) => void;
}) {
  const list = Array.isArray(rows) ? rows : [];
  const cols = table.cols;
  /* کلید سلولی که همین حالا حرفِ بی‌جا گرفت — «rowIndex:colKey».
     یک مقدار برای کل جدول کافی است چون کاربر در یک لحظه در یک سلول
     تایپ می‌کند، و با تایپ بعدی خودش پاک می‌شود. */
  const [droppedAt, setDroppedAt] = useState('');

  const set = (i: number, f: string, v: any) => onChange(list.map((r, idx) => (idx === i ? writeCell(r, f, v) : r)));
  const add = () => onChange([...list, blankRow(table)]);
  const del = (i: number) => onChange(list.filter((_, idx) => idx !== i));

  const cell = (r: any, i: number, c: (typeof cols)[number]) => {
    /* isArray و نه فقط length: اگر اسکیما به‌اشتباه رشته بدهد، `length`
       صادق می‌شود و `.map` وجود ندارد → کل مرحله سفید می‌شد. یک‌بار روی
       ستون «سهم متغیر» در جدول انرژی دقیقاً همین اتفاق افتاد. */
    if (Array.isArray(c.opts) && c.opts.length) {
      // گزینه یا رشته است یا جفت مقدار/برچسب — همان قرارداد FieldRenderer
      const pairs = c.opts.map((o) => (typeof o === 'string' ? { value: o, label: o } : o));
      return (
        <Select value={readCell(r, c.key) ?? ''} onChange={(e) => set(i, c.key, e.target.value)} style={{ padding: '6px 8px' }}>
          {pairs.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
        </Select>
      );
    }
    if (c.type === 'number' || c.type === 'percent') {
      const money = MONEY.test(c.label);
      const cellId = `${i}:${c.key}`;
      const dropped = droppedAt === cellId;
      /* همان تلهٔ FieldRenderer: parseNum اعشارِ ناتمام را می‌خورد، پس
         «۱۲.» فوراً «۱۲» می‌شد و نقطه هرگز تایپ نمی‌شد. رشتهٔ خام
         ذخیره می‌شود؛ موتور مالی number | string می‌پذیرد. */
      const cell = readCell(r, c.key);
      return (
        <>
          <Input dir="ltr" className="num" inputMode="decimal" style={{ padding: '6px 8px' }}
            aria-invalid={dropped || undefined} title={dropped ? NUMERIC_NOTICE : undefined}
            value={money ? groupNumInput(String(cell ?? '')) : (cell ?? '')}
            onChange={(e) => {
              setDroppedAt(numericDropped(e.target.value) ? cellId : '');
              set(i, c.key, sanitizeNumInput(e.target.value));
            }} />
          {dropped && (
            <span className="text-xs" style={{ color: 'rgb(var(--danger))', display: 'block' }} role="alert">
              {NUMERIC_NOTICE}
            </span>
          )}
        </>
      );
    }
    /* ستون متنی که فقط رقم گرفته — مسدود نمی‌شود، فقط نشان داده می‌شود */
    const textVal = readCell(r, c.key) ?? '';
    const suspicious = textLooksNumeric(textVal);
    return (
      <Input value={textVal} onChange={(e) => set(i, c.key, e.target.value)} style={{ padding: '6px 8px' }}
        aria-invalid={suspicious || undefined} title={suspicious ? TEXT_NOTICE : undefined} />
    );
  };

  return (
    <div className="glass-sm p-2 col-span-full">
      <div className="flex items-center justify-between gap-2 mb-2 flex-wrap">
        <div className="min-w-0">
          <div className="font-bold text-sm inline-flex items-center gap-1">
            <span>{table.title}</span>
            {table.hint && <HelpTip text={table.hint} size={14} />}
          </div>
        </div>
        <Button size="sm" variant="soft" icon="plus" onClick={add}><T>افزودن ردیف</T></Button>
      </div>

      {!list.length ? (
        <Empty icon="list" title="هنوز ردیفی ندارید" hint={`تا ${toFaDigits(table.rows)} ردیف می‌توانید اضافه کنید.`}
          action={<Button size="sm" variant="primary" icon="plus" onClick={add}><T>افزودن اولین ردیف</T></Button>} />
      ) : (
        <>
          {/* دسکتاپ */}
          <div className="table-scroll hidden md:block">
            <table>
              {/* توضیح ستون در حباب می‌نشیند نه زیر سرستون: در جدول
                  ۱۲ ستونی، یک خط متن زیر هر عنوان، سرِ جدول را سه برابر
                  می‌کند و خواندن خودِ داده را سخت‌تر. */}
              <thead><tr>{cols.map((c) => (
                <th key={c.key}>
                  <span className="inline-flex items-center gap-1">
                    <span>{c.label}</span>
                    {c.hint && <HelpTip text={c.hint} />}
                  </span>
                </th>
              ))}<th style={{ width: 44 }} /></tr></thead>
              <tbody>
                {list.map((r, i) => (
                  <tr key={i}>
                    {cols.map((c) => <td key={c.key} style={{ padding: 6, minWidth: 120 }}>{cell(r, i, c)}</td>)}
                    <td style={{ padding: 6 }}>
                      <Button size="sm" variant="danger" onClick={() => del(i)} aria-label="حذف ردیف"><Icon name="trash" size={14} /></Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {/* موبایل */}
          <div className="grid gap-2 md:hidden">
            {list.map((r, i) => (
              <div key={i} className="glass p-2 grid gap-2">
                <div className="flex items-center justify-between">
                  <span className="badge badge-accent num">ردیف {toFaDigits(i + 1)}</span>
                  <Button size="sm" variant="danger" onClick={() => del(i)}><Icon name="trash" size={14} /></Button>
                </div>
                {cols.map((c) => (
                  <label key={c.key} className="field">
                    <span className="text-xs text-muted inline-flex items-center gap-1">
                      <span>{c.label}</span>
                      {c.hint && <HelpTip text={c.hint} size={12} />}
                    </span>
                    {cell(r, i, c)}
                  </label>
                ))}
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
