'use client';
/* رندر یک فیلد از اسکیما. هیچ فرمی دستی نوشته نمی‌شود — نوع فیلد و
   گزینه‌هایش از qortex_schema.py می‌آید، پس فرم و اکسل هرگز از هم جدا
   نمی‌افتند. */
import { useState } from 'react';
import { useT } from '@/lib/i18n';
import { DatePicker } from '@/components/ui/DatePicker';
import { Field, Input, Select, Switch, Textarea } from '@/components/ui';
import type { WizField } from '@/lib/generated/wizard-schema';
import { toFaDigits, sanitizeNumInput, groupNumInput } from '@/lib/format';
import { NUMERIC_NOTICE, TEXT_NOTICE, numericDropped, textLooksNumeric } from '@/lib/wizard/input-guard';

export interface FieldProps {
  field: WizField;
  value: any;
  onChange: (v: any) => void;
  error?: string;
  compact?: boolean;
}

/** فیلدهای پولی: ورودی با جداکنندهٔ هزارگان، ذخیرهٔ عدد خام */
const MONEY_HINT = /(ریال|مبلغ|هزینه|قیمت|سرمایه|حقوق|درآمد|اجاره|ارزش)/;

export function FieldRenderer({ field, value, onChange, error, compact }: FieldProps) {
  const t = useT();
  const { type, label, hint, opts, key } = field;
  /* «چیزی حذف شد» یک رویداد است نه یک وضعیت: فقط تا تایپ بعدی
     می‌ماند، وگرنه پیام روی فیلدِ حالا درست هم باقی می‌ماند. */
  const [dropped, setDropped] = useState(false);

  const onNumber = (raw: string) => {
    setDropped(numericDropped(raw));
    onChange(sanitizeNumInput(raw));
  };

  if (opts?.length) {
    /* گزینه یا رشتهٔ ساده است (مقدار = برچسب) یا جفت مقدار/برچسب.
       شکل دوم لازم بود چون مقدارهای ذخیره‌شده انگلیسی‌اند («lean»،
       «individual»، «aggregate») و کاربر فارسی نباید آن‌ها را ببیند —
       ولی مقدارِ ذخیره‌شده باید همان انگلیسی بماند تا موتور مالی و
       اکسل نشکنند. */
    const pairs = opts.map((o) =>
      typeof o === 'string' ? { value: o, label: o } : o);
    return (
      <Field label={label} hint={hint} error={error}>
        <Select value={value ?? ''} onChange={(e) => onChange(e.target.value)}>
          <option value="">{t('— انتخاب کنید —')}</option>
          {pairs.map((o) => <option key={o.value} value={o.value}>{t(o.label)}</option>)}
        </Select>
      </Field>
    );
  }

  switch (type) {
    case 'area':
      return (
        <Field label={label} hint={hint ?? (value ? `${toFaDigits(String(value).trim().split(/\s+/).filter(Boolean).length)} کلمه` : undefined)} error={error} className="col-span-full">
          <Textarea value={value ?? ''} onChange={(e) => onChange(e.target.value)} rows={compact ? 3 : 4} />
        </Field>
      );

    case 'bool':
      return (
        <Field hint={hint} error={error}>
          <div className="glass-sm p-2 flex items-center justify-between gap-2">
            <span className="text-sm">{label}</span>
            <Switch checked={!!value} onChange={onChange} id={key} />
          </div>
        </Field>
      );

    case 'date':
      /* تقویم بومی مرورگر همیشه میلادی است و زبانش از سیستم می‌آید نه از
         برنامه؛ کاربر فارسی تقویم شمسی می‌خواهد. مقدار ذخیره‌شده ISO
         میلادی می‌ماند تا بک‌اند و اکسل نشکنند. */
      return (
        <Field label={label} hint={hint} error={error}>
          <DatePicker value={value ?? ''} onChange={onChange} ariaLabel={label} />
        </Field>
      );

    case 'percent':
      /* رشته ذخیره می‌شود نه number: با parseNum، تایپِ «۱۲.» بلافاصله
         به ۱۲ تبدیل می‌شد و نقطه پاک می‌شد — یعنی اعشار غیرممکن بود.
         موتور مالی خودش number | string می‌پذیرد. */
      return (
        <Field label={label} hint={dropped ? undefined : (hint ?? 'به درصد — مثلاً ۲۵ یا ۱۲.۵')}
          error={error || (dropped ? NUMERIC_NOTICE : undefined)}>
          <div className="flex items-center gap-1">
            <Input inputMode="decimal" value={value ?? ''} aria-invalid={dropped || undefined}
              onChange={(e) => onNumber(e.target.value)} ltr />
            <span className="text-muted text-sm">٪</span>
          </div>
        </Field>
      );

    case 'number': {
      const money = MONEY_HINT.test(label);
      /* مبلغ با جداکنندهٔ هزارگان نشان داده می‌شود ولی مقدارِ ذخیره‌شده
         رشتهٔ خام است — تا هم اعشار ناتمام نپرد هم موتور بتواند بخواند. */
      return (
        <Field label={label} hint={dropped ? undefined : hint}
          error={error || (dropped ? NUMERIC_NOTICE : undefined)}>
          <Input inputMode="decimal" dir="ltr" className="num" aria-invalid={dropped || undefined}
            value={money ? groupNumInput(String(value ?? '')) : (value ?? '')}
            onChange={(e) => onNumber(e.target.value)} />
        </Field>
      );
    }

    default: {
      /* فیلد متنی که فقط رقم دارد مسدود نمی‌شود — محصولی که واقعاً
         «۵۰۵» نام دارد وجود دارد. فقط پرسیده می‌شود «مطمئنی؟». */
      const numericText = textLooksNumeric(value);
      return (
        <Field label={label} hint={numericText ? TEXT_NOTICE : hint} error={error}>
          <Input value={value ?? ''} onChange={(e) => onChange(e.target.value)} />
        </Field>
      );
    }
  }
}
