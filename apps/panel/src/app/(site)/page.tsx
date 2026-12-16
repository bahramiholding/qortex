import { fetchSiteContent } from '@/lib/site-content';
import { serverApiBase, serverIsLive } from '@/lib/server-api';
import { SEED } from '@/lib/generated/seed';
import { SiteChrome } from '@/components/site/SiteChrome';
import { SiteBody, type PublicPlan } from '@/components/site/SiteBody';

/* بازخوانی کوتاه‌تر از قبل: مالک انتظار دارد تغییر پلن یا محتوا در
   پنل، «همان‌جا» روی سایت دیده شود. شصت ثانیه سقفِ تأخیر است، نه
   پنج دقیقه. */
export const revalidate = 60;

/* پلن‌ها از همان جایی می‌آیند که سوپرادمین تعریفشان کرده — نه فهرست
   جداگانه در محتوای سایت. یعنی تغییر پلن در پنل، فوراً در سایت دیده
   می‌شود و دو جا از هم عقب نمی‌مانند. */
async function loadPlans(): Promise<PublicPlan[]> {
  const base = serverApiBase();
  if (base && serverIsLive()) {
    try {
      const res = await fetch(`${base}/public/plans`, { next: { revalidate: 60, tags: ['site-plans'] } });
      if (res.ok) return await res.json();
    } catch { /* افت به پلن‌های محلی */ }
  }
  /* افتِ آفلاین: پلن‌های دادهٔ اولیه، با همان شکلی که API می‌دهد تا
     کارت پلن یک شکل بیشتر نشناسد. */
  /* ⚠️ نام فیلدها همان نام بک‌اند است — `priceRial`، `subjectType`،
     `freeProposalCount`. قبلاً `price`/`buyableBy`/`freeProposals`
     خوانده می‌شد که در دادهٔ اولیه وجود ندارند، پس افتِ آفلاین قیمتِ
     همهٔ پلن‌ها را صفر نشان می‌داد — همان اشتباهی که در پنل لایسنس هم
     بود (تلهٔ ۳۶ در STATUS.md). */
  return (SEED.licensePlans ?? [])
    .filter((p: Record<string, unknown>) => p.subjectType !== 'user')
    .map((p: Record<string, unknown>) => ({
      id: String(p.id),
      name: String(p.name ?? ''),
      price: Number(p.priceRial ?? 0),
      durationDays: Number(p.durationDays ?? 0) || undefined,
      maxProposals: Number(p.maxProposals ?? 0),
      maxUsers: Number(p.maxUsers ?? 0),
      freeProposals: Number(p.freeProposalCount ?? 0) || undefined,
      description: (p.description as string) ?? null,
      features: [],
      isPopular: Boolean(p.isPopular),
    }));
}

export default async function SitePage() {
  const content = await fetchSiteContent();
  const plans = await loadPlans();

  return (
    <SiteChrome content={content}>
      <SiteBody content={content} plans={plans} />
    </SiteChrome>
  );
}
