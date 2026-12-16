/* سقف حجم و فرمت مجاز آپلود — قرینهٔ `apps/api/app/core/upload_limits.py`.

   ══ چرا دو جا ══

   سرور مرجع است و تنها لایهٔ امنیتی؛ این نسخه فقط کاربر را منتظر
   آپلودی که قطعاً رد می‌شود نمی‌گذارد. ولی دو پیاده‌سازی یعنی امکان
   واگرایی بی‌صدا — پس `tests/upload-limits.test.mjs` فایل پایتون را
   می‌خواند و عددها را مقایسه می‌کند. اگر یکی عوض شود و دیگری نه، تست
   قرمز می‌شود.

   ══ سیاست ══

     عکس پروفایل   ۵۰۰ کیلوبایت   فقط PNG و JPEG
     پیوست تیکت    ۱ مگابایت      حداکثر ۵ فایل   PDF، CSV، PNG، JPEG
     پیوست طرح     ۱ مگابایت      حداکثر ۵ فایل   PDF، CSV، PNG، JPEG

   فرمت‌های ماکرودار و اجرایی (xlsx، docx، pptx، zip، svg) عمداً حذف
   شده‌اند. `svg` مخصوصاً خطرناک است چون عملاً سند HTML است و
   `<script>` می‌پذیرد.

   ⚠️ پسوند هم سنجیده می‌شود، نه فقط MIME. مرورگر `content-type` را از
   روی پسوند حدس می‌زند و قابل دستکاری است؛ فایل `evil.exe` با
   content-type جعلیِ `application/pdf` باید رد شود — و می‌شود. */

export const KB = 1024;
export const MB = 1024 * 1024;

export interface UploadProfile {
  key: string;
  label: string;
  maxBytes: number;
  maxFiles: number;
  /** MIME → پسوند */
  types: Record<string, string>;
}

const DOC_TYPES: Record<string, string> = {
  'application/pdf': '.pdf',
  'text/csv': '.csv',
  'application/csv': '.csv',
  'image/png': '.png',
  'image/jpeg': '.jpg',
};

const IMAGE_TYPES: Record<string, string> = {
  'image/png': '.png',
  'image/jpeg': '.jpg',
};

/** MIMEهایی که مرورگر برای csv می‌فرستد ولی نامِ فرمت دیگری‌اند —
    فقط با پسوند `.csv` پذیرفته می‌شوند. */
const AMBIGUOUS_CSV_MIMES = new Set([
  'application/vnd.ms-excel', 'application/octet-stream', 'text/plain', '',
]);

export const UPLOAD_PROFILES: Record<string, UploadProfile> = {
  avatar: { key: 'avatar', label: 'عکس پروفایل', maxBytes: 500 * KB, maxFiles: 1, types: IMAGE_TYPES },
  ticket: { key: 'ticket', label: 'پیوست تیکت', maxBytes: 1 * MB, maxFiles: 5, types: DOC_TYPES },
  proposal: { key: 'proposal', label: 'پیوست طرح تجاری', maxBytes: 1 * MB, maxFiles: 5, types: DOC_TYPES },
};

/** سیاستِ خواسته‌شده. کلید ناشناخته به سخت‌گیرانه‌ترین می‌افتد — باز
    گذاشتنِ پیش‌فرض یعنی هر مسیر تازه‌ای بی‌صدا بدون سقف بماند. */
export const uploadProfile = (key: string): UploadProfile =>
  UPLOAD_PROFILES[key] ?? UPLOAD_PROFILES.avatar;

export const extensionsOf = (p: UploadProfile): string[] =>
  [...new Set(Object.values(p.types))].sort();

/** رشتهٔ `accept` برای `<input type="file">` — هم MIME و هم پسوند، چون
    بعضی سیستم‌عامل‌ها فقط یکی را می‌فهمند. */
export const acceptOf = (p: UploadProfile): string =>
  [...Object.keys(p.types).filter(Boolean), ...extensionsOf(p)].join(',');

export function humanSize(bytesValue: number): string {
  if (bytesValue >= MB) return `${Math.round(bytesValue / MB)} مگابایت`;
  return `${Math.round(bytesValue / KB)} کیلوبایت`;
}

export const extensionOf = (filename: string): string => {
  const name = (filename ?? '').trim().toLowerCase();
  const dot = name.lastIndexOf('.');
  return dot > 0 ? name.slice(dot) : '';
};

/** پسوند نهایی، یا null اگر ترکیب MIME و نام فایل مجاز نباشد. */
export function resolveExtension(mime: string, filename: string, p: UploadProfile): string | null {
  const m = (mime ?? '').trim().toLowerCase();
  const ext = extensionOf(filename);
  if (!extensionsOf(p).includes(ext)) return null;
  if (p.types[m]) return p.types[m] === ext ? ext : null;
  if (AMBIGUOUS_CSV_MIMES.has(m) && ext === '.csv') return '.csv';
  return null;
}

/** خطای فارسی، یا رشتهٔ خالی اگر فایل قابل قبول است. */
export function validateUpload(
  file: { name: string; size: number; type: string },
  kind = 'ticket',
  alreadyPicked = 0,
): string {
  const p = uploadProfile(kind);

  if (alreadyPicked >= p.maxFiles) {
    return `حداکثر ${p.maxFiles} فایل می‌توانید بفرستید.`;
  }
  if (file.size === 0) return 'فایل خالی است.';
  if (file.size > p.maxBytes) {
    return `حجم «${file.name}» از حد مجاز بیشتر است. سقف ${p.label}: ${humanSize(p.maxBytes)}.`;
  }
  if (resolveExtension(file.type, file.name, p) === null) {
    return `فرمت «${file.name}» مجاز نیست. فقط ${extensionsOf(p).join('، ')} پذیرفته می‌شود.`;
  }
  return '';
}

/** متن راهنمای زیر دکمهٔ آپلود — یک‌جا تا همه‌جا یکی بماند. */
export const uploadHint = (kind: string): string => {
  const p = uploadProfile(kind);
  const fmts = extensionsOf(p).join('، ');
  return p.maxFiles > 1
    ? `تا ${p.maxFiles} فایل، هرکدام حداکثر ${humanSize(p.maxBytes)} — ${fmts}`
    : `حداکثر ${humanSize(p.maxBytes)} — ${fmts}`;
};
