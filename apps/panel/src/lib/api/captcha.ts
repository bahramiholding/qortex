/** پاسخ درستِ GET /auth/captcha: توکن و سؤالی که رقم دارد (مثل «۷ + ۳ = ؟»).
    v8.3.4: پیش‌تر هر پاسخ ۲۰۰ پذیرفته می‌شد. اگر به‌جای API صفحهٔ HTML یا بدنهٔ دیگری می‌رسید
    (مسیریابی نادرست پروکسی، کش، سرویس در حال بالا آمدن)، جعبهٔ سؤال بی‌صدا «—» می‌ماند و هیچ پیامی دیده نمی‌شد. */
export interface CaptchaPayload { token: string; question: string; image?: string | null }

/** v8.4.2: سرور سؤال را به‌صورت تصویر PNG (data URI) می‌فرستد و متنِ سؤال خالی است (ربات متن را بی‌هزینه می‌خواند).
    اگر سرور تصویر نسازد، مثل قبل متنِ سؤال با رقم می‌آید. هر دو شکل پذیرفته است؛ هیچ نشانیِ بیرونی پذیرفته نیست. */
export function isCaptchaPayload(r: unknown): r is CaptchaPayload {
  if (!r || typeof r !== 'object') return false;
  const { token, question, image } = r as { token?: unknown; question?: unknown; image?: unknown };
  if (typeof token !== 'string' || token.length === 0) return false;
  if (typeof image === 'string' && /^data:image\/png;base64,[A-Za-z0-9+/=]{100,}$/.test(image)) return true;
  return typeof question === 'string' && /[0-9۰-۹٠-٩]/.test(question);
}
