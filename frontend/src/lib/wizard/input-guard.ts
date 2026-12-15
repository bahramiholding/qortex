/* نگهبان ورودی — «فیلد عددی فقط عدد، فیلد متنی فقط متن».

   وضعیت قبلی نیمه‌کاره بود: فیلد عددی حرف‌ها را *بی‌صدا* حذف می‌کرد.
   کاربر «۱۲۳ کیلو» می‌نوشت و «۱۲۳» می‌ماند، بدون اینکه بفهمد چه شد و
   کجا رفت. حذف بی‌صدا از رد کردنِ صریح بدتر است، چون کاربر فکر می‌کند
   چیزی که نوشته همان است که ذخیره شده.

   و فیلد متنی هیچ محافظی نداشت: «نام محصول» را می‌شد «۱۲۳۴۵» گذاشت و
   هیچ‌کس چیزی نمی‌گفت — بعداً در گزارش نهایی محصولی با نام عددی
   می‌نشست که معلوم نبود اسم است یا کد.

   چرا هشدار و نه مسدودکردن در فیلد متنی: محصولی که واقعاً «۵۰۵» نام
   دارد وجود دارد. مسدودکردن دادهٔ درست را غیرممکن می‌کند؛ هشدار فقط
   می‌گوید «مطمئنی؟». برعکسش در فیلد عددی، حرف هیچ معنای درستی ندارد
   و باید پاک شود — ولی با توضیح.
*/
import { sanitizeNumInput, toEnDigits } from '@/lib/format';

/** چیزهایی که در فیلد عددی معنا دارند و نباید «حذف‌شده» شمرده شوند */
const NUMERIC_NOISE = /[,٬\s٫]/g;

/**
 * آیا هنگام پاک‌سازی، چیزی *معنادار* از ورودی حذف شد؟
 * جداکنندهٔ هزارگان و فاصله حذف‌شدنی‌اند ولی «حذف معنادار» نیستند.
 */
export function numericDropped(raw: string): boolean {
  const before = toEnDigits(String(raw ?? '')).replace(NUMERIC_NOISE, '');
  const after = sanitizeNumInput(raw);
  return before !== after;
}

export const NUMERIC_NOTICE = 'فقط عدد پذیرفته می‌شود — حرف‌ها حذف شدند.';

/** فیلد متنی که فقط رقم دارد؛ رشتهٔ خالی مشکوک نیست */
export function textLooksNumeric(value: unknown): boolean {
  const s = toEnDigits(String(value ?? '')).trim();
  if (!s) return false;
  return /^[\d.,\-\s]+$/.test(s);
}

export const TEXT_NOTICE = 'این فیلد متنی است — اگر عدد است، مطمئن شوید جای درستی وارد کرده‌اید.';

/**
 * پیام راهنمای لحظه‌ای یک ورودی، یا رشتهٔ خالی.
 *
 * `isNumeric` از روی نوع فیلد در اسکیما می‌آید، نه از روی حدس زدنِ
 * محتوا — تا رفتار فرم و ستون اکسل یکی بماند.
 */
export function inputNotice(isNumeric: boolean, raw: unknown, lastTyped?: string): string {
  if (isNumeric) return lastTyped != null && numericDropped(lastTyped) ? NUMERIC_NOTICE : '';
  return textLooksNumeric(raw) ? TEXT_NOTICE : '';
}
