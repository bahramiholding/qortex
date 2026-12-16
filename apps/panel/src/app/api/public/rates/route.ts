/* نرخ ارز و طلا برای سایت.
   چرا از مسیر سرور و نه مستقیم از مرورگر: کلید API نباید در باندل
   کلاینت برود، و CORS اکثر ارائه‌دهنده‌های ایرانی بسته است.
   کش ۱۵ دقیقه‌ای، و در صورت خطا افت به آخرین مقدار محلی — سایت
   هیچ‌وقت با خطای ارز نمی‌شکند. */
import { NextResponse } from 'next/server';
import { SEED } from '@/lib/generated/seed';
import { serverApiBase, serverIsLive } from '@/lib/server-api';

export const revalidate = 900;

interface Rate { code: string; name: string; rialRate: number; change?: number | null; stale?: boolean }

function fallback(codes: string[]): Rate[] {
  /* SEED با `as const` تولید می‌شود، پس currencies یک تاپلِ readonly است و
     مستقیم به any[] تبدیل نمی‌شود. readonly any[] هم برای filter/map کافی است. */
  const list = (SEED.currencies ?? []) as readonly any[];
  return list.filter((c) => !codes.length || codes.includes(c.code))
    .map((c) => ({ code: c.code, name: c.name, rialRate: c.rialRate }));
}

export async function GET(req: Request) {
  const codes = (new URL(req.url).searchParams.get('codes') ?? '').split(',').filter(Boolean);
  const endpoint = process.env.CURRENCY_API_URL;
  const key = process.env.CURRENCY_API_KEY;

  if (!endpoint) {
    /* بدون سرویس بیرونی، همان نرخ‌های پنل (بک‌اند › /public/rates). پیش‌تر نرخ ثابت دادهٔ نمونه نشان داده
       می‌شد و نوار ارز سایت به پنل وصل نبود. */
    const base = serverApiBase();
    if (serverIsLive() && base) {
      try {
        const res = await fetch(`${base}/public/rates`, { next: { revalidate: 900 }, signal: AbortSignal.timeout(4000) });
        if (res.ok) {
          const raw = await res.json();
          const rates: Rate[] = Array.isArray(raw?.rates) ? raw.rates : [];
          const filtered = codes.length ? rates.filter((r) => codes.includes(r.code)) : rates;
          if (filtered.length) return NextResponse.json({ rates: filtered, source: 'panel', providerName: raw?.providerName ?? null, updatedAt: raw?.updatedAt ?? new Date().toISOString() });
        }
      } catch { /* بک‌اند در دسترس نیست → نرخ محلی */ }
    }
    return NextResponse.json({ rates: fallback(codes), source: 'local', updatedAt: new Date().toISOString() });
  }
  try {
    const res = await fetch(endpoint, {
      headers: key ? { Authorization: `Bearer ${key}` } : undefined,
      next: { revalidate: 900 },
      // سرویس نرخ بیرونی است؛ بدون مهلت، کندیِ آن صفحهٔ سایت را معلق می‌کند
      signal: AbortSignal.timeout(4000),
    });
    if (!res.ok) throw new Error(String(res.status));
    const raw = await res.json();
    /* شکل پاسخ بین ارائه‌دهنده‌ها فرق می‌کند؛ دو حالت رایج پوشش داده شده
       و بقیه با CURRENCY_API_MAP قابل تطبیق است. */
    const rates: Rate[] = Array.isArray(raw?.rates)
      ? raw.rates
      : Object.entries(raw ?? {}).map(([code, v]: [string, any]) => ({
          code, name: v?.name ?? code, rialRate: Number(v?.value ?? v?.price ?? v) || 0, change: v?.change,
        }));
    const filtered = codes.length ? rates.filter((r) => codes.includes(r.code)) : rates;
    return NextResponse.json({ rates: filtered.length ? filtered : fallback(codes), source: 'api', updatedAt: new Date().toISOString() });
  } catch {
    return NextResponse.json({ rates: fallback(codes), source: 'fallback', updatedAt: new Date().toISOString() });
  }
}
