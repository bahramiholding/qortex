import { notFound } from 'next/navigation';
import type { Metadata } from 'next';
import { fetchSiteContent } from '@/lib/site-content';
import { SiteChrome } from '@/components/site/SiteChrome';
import { LegalBody } from '@/components/site/LegalBody';

export const revalidate = 600;

export async function generateStaticParams() {
  return [{ slug: 'terms' }, { slug: 'privacy' }, { slug: 'policy' }];
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  const c = await fetchSiteContent();
  const page = c.legal.find((p) => p.slug === slug);
  return { title: page?.title ?? 'قوانین' };
}

/* بدنه در کامپوننت کلاینتی است تا با تغییر زبان، *متن* هم عوض شود.
   وقتی همه‌چیز روی سرور رندر می‌شد، زدنِ EN فقط هدر و فوتر را انگلیسی
   می‌کرد و خودِ مفاد قانونی فارسی می‌ماند. */
export default async function LegalPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const c = await fetchSiteContent();
  if (!c.legal.some((p) => p.slug === slug)) notFound();

  return (
    <SiteChrome content={c}>
      <LegalBody content={c} slug={slug} />
    </SiteChrome>
  );
}
