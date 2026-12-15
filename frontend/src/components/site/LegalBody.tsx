'use client';
/* بدنهٔ صفحات قانونی — قوانین، حریم خصوصی، خط‌مشی.

   کلاینتی است به همان دلیل `SiteBody`: متن باید با تغییر زبان همان‌جا
   عوض شود. صفحهٔ سرور فقط محتوا و اسلاگ را می‌دهد.

   هیچ متنی اینجا هاردکد نیست جز چند برچسب ناوبری که دوزبانه نوشته
   شده‌اند — آن‌ها بخشی از محتوای قابل‌ویرایش نیستند. */
import Link from 'next/link';
import { toJalaliLong } from '@/lib/format';
import type { SiteContent } from '@/lib/site-content';
import { useSiteLang } from './SiteChrome';

export function LegalBody({ content, slug }: { content: SiteContent; slug: string }) {
  const ctx = useSiteLang();
  const c = ctx?.c ?? content;
  const isFa = (ctx?.lang ?? 'fa') === 'fa';
  const page = c.legal.find((p) => p.slug === slug);

  if (!page) {
    return (
      <section className="site-sec" style={{ maxWidth: 820 }}>
        <div className="glass p-4 text-center text-sm text-muted">
          {isFa ? 'این صفحه پیدا نشد.' : 'This page was not found.'}
        </div>
      </section>
    );
  }

  return (
    <section className="site-sec" style={{ maxWidth: 820 }}>
      <nav className="text-xs text-muted mb-2">
        <Link href="/" className="hover:text-accent">{isFa ? 'خانه' : 'Home'}</Link>
        {' › '}<span>{page.title}</span>
      </nav>
      <h1 className="text-2xl font-extrabold mb-1">{page.title}</h1>
      {page.updatedAt && (
        <p className="text-xs text-muted mb-3">
          {isFa ? 'آخرین بازنگری: ' : 'Last revised: '}
          {isFa
            ? toJalaliLong(page.updatedAt)
            : new Date(page.updatedAt).toLocaleDateString('en-GB', { year: 'numeric', month: 'long', day: 'numeric' })}
        </p>
      )}

      <div className="glass site-card p-3 grid gap-3">
        {page.sections.map((s, i) => (
          <section key={i}>
            <h2 className="font-bold mb-1">{s.title}</h2>
            <p className="text-sm text-muted leading-relaxed whitespace-pre-wrap">{s.body}</p>
          </section>
        ))}
      </div>

      <div className="flex gap-2 mt-3 flex-wrap">
        {c.legal.filter((p) => p.slug !== slug).map((p) => (
          <Link key={p.slug} href={`/legal/${p.slug}`} className="btn btn-sm">{p.title}</Link>
        ))}
      </div>
    </section>
  );
}
