/* نشانی API برای کدِ سمت سرورِ Next (صفحهٔ سایت، مسیرهای /api/public/*).

   ⚠️ v1.4.2: در استقرار، NEXT_PUBLIC_API_BASE نسبی است («/api/v1») چون مرورگر از پشت Caddy می‌زند.
   fetch سمت سرور با نشانی نسبی خطا می‌دهد، پس سایت همیشه به دادهٔ نمونه برمی‌گشت: پلن‌ها، محتوای ویرایش‌شده در
   پنل و آمار زنده هرگز روی سایت واقعی دیده نمی‌شدند. داخل شبکهٔ Docker نشانی مستقیم هسته INTERNAL_API_BASE است
   (infra/compose/docker-compose.prod.yml: http://api:8000/api/v1). */
export function serverApiBase(): string | null {
  const internal = process.env.INTERNAL_API_BASE?.replace(/\/$/, '');
  if (internal) return internal;
  const pub = process.env.NEXT_PUBLIC_API_BASE?.replace(/\/$/, '');
  return pub && /^https?:\/\//.test(pub) ? pub : null;
}

export const serverIsLive = () => process.env.NEXT_PUBLIC_DATA_MODE === 'api';
