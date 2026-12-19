import type { Metadata } from 'next';
import { fetchSiteContent } from '@/lib/site-content';

/* عنوان و توضیحات از پنل محتوا می‌آید — نه هاردکد در کد. */
export async function generateMetadata(): Promise<Metadata> {
  const c = await fetchSiteContent();
  return {
    title: c.seo.title,
    description: c.seo.description,
    keywords: c.seo.keywords,
    openGraph: { title: c.seo.title, description: c.seo.description, type: 'website', locale: 'fa_IR' },
  };
}

export default function SiteLayout({ children }: { children: React.ReactNode }) {
  return children;
}
