/* آمار زندهٔ سایت — تعداد سازمان، کاربر، لایسنس فعال و طرح.
   در حالت api از بک‌اند می‌آید؛ در حالت mock از دادهٔ اولیه، تا سایت
   بدون سرور هم عدد واقعی نشان بدهد نه صفر. */
import { NextResponse } from 'next/server';
import { SEED } from '@/lib/generated/seed';
import { isLicenseActive } from '@/lib/selectors';
import { serverApiBase, serverIsLive } from '@/lib/server-api';

export const revalidate = 120;

export async function GET() {
  const base = serverApiBase();
  if (serverIsLive()) {
    if (!base) return NextResponse.json({ source: 'unavailable' }, { status: 503 });
    try {
      /* مهلت لازم است: بدون آن، اگر بک‌اند کند یا نیمه‌باز باشد این
         route تا ابد منتظر می‌ماند و صفحهٔ سایت هم با آن معلق می‌شود.
         افت به دادهٔ محلی همیشه بهتر از صفحهٔ معطل است. */
      const res = await fetch(`${base}/public/stats`, {
        next: { revalidate: 120 },
        signal: AbortSignal.timeout(4000),
      });
      if (res.ok) return NextResponse.json(await res.json());
    } catch { /* بک‌اند در دسترس نیست */ }
    /* سایت واقعی: عدد نمونه (seed) هرگز به‌جای آمار واقعی نشان داده نشود — LiveStats جای خالی می‌گذارد */
    return NextResponse.json({ source: 'unavailable' }, { status: 503 });
  }
  return NextResponse.json({
    orgs: SEED.orgs.length,
    users: SEED.users.length,
    licenses: SEED.licenses.filter(isLicenseActive).length,
    proposals: SEED.proposals.length,
    source: 'seed',
  });
}
