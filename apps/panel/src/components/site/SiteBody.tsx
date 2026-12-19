'use client';
/* بدنهٔ سایت معرفی.

   چرا کلاینتی و نه سرور: محتوا باید با تغییر زبان *همان‌جا* عوض شود.
   وقتی این بخش روی سرور رندر می‌شد، متن فارسی در HTML پخته می‌شد و
   زدنِ EN فقط هدر و فوتر را عوض می‌کرد — نیمهٔ کار.

   محتوای ترجمه‌شده از `useSiteLang()` می‌آید که `SiteChrome` می‌دهد؛
   `content` ورودی فقط پشتیبان است تا اگر روزی بدون پوسته رندر شد،
   صفحه خالی نماند.

   هیچ رشته‌ای اینجا هاردکد نیست — همه از `SiteContent` می‌آید که
   سوپرادمین در «مدیریت سایت» ویرایشش می‌کند. */
import Link from 'next/link';
import { Icon } from '@/components/ui/Icon';
import { fmt, toFaDigits } from '@/lib/format';
import type { SiteContent } from '@/lib/site-content';
import { useSiteLang } from './SiteChrome';
import { VerdictCalculator } from './VerdictCalculator';
import { FeatureCarousel } from './FeatureCarousel';
import { LiveStats } from './LiveStats';
import { CurrencyTicker } from './CurrencyTicker';
import { PlanCarousel } from './PlanCarousel';
import { MediaSection } from './MediaSection';

export interface PublicPlan {
  id: string;
  name: string;
  /** به میلیون ریال — همان واحدی که در کل رابط کاربری استفاده می‌شود */
  price?: number;
  /** قیمت پیش از تخفیف، اگر تخفیفی هست */
  oldPrice?: number;
  /** عدد خام ریالی، برای وقتی محاسبهٔ دقیق لازم است */
  priceRial?: number;
  durationDays?: number;
  maxProposals?: number;
  maxUsers?: number;
  freeProposals?: number;
  description?: string | null;
  features?: { key: string; label: string }[];
  isPopular?: boolean;
}

export function SiteBody({ content, plans }: { content: SiteContent; plans: PublicPlan[] }) {
  const ctx = useSiteLang();
  const c = ctx?.c ?? content;
  const lang = ctx?.lang ?? 'fa';
  const isFa = lang === 'fa';
  /* عدد در متن فارسی با ارقام فارسی و در انگلیسی با لاتین — نه اینکه
     در حالت EN هم «۱٬۲۰۰» بنویسیم. */
  const n = (v: number | string) => (isFa ? toFaDigits(String(v)) : String(v));
  const money = (v: number) => (isFa ? toFaDigits(fmt(v)) : fmt(v, 'en'));
  const tx = (fa: string, en: string) => (isFa ? fa : en);

  return (
    <>
      {/* ── قهرمان + ماشین‌حساب ── */}
      <section className="site-sec" id="top">
        <div className="grid gap-4 items-center" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(320px, 100%), 1fr))' }}>
          <div className="animate-in">
            <span className="badge badge-accent mb-2">{c.hero.eyebrow}</span>
            <h1 className="font-extrabold mb-2" style={{ fontSize: 'clamp(25px, 3.6vw, 40px)', lineHeight: 1.35 }}>{c.hero.title}</h1>
            <p className="text-muted mb-3 leading-relaxed" style={{ maxWidth: '50ch' }}>{c.hero.body}</p>
            <div className="flex gap-2 flex-wrap">
              <Link href={c.hero.primaryCta.href} className="btn btn-primary">{c.hero.primaryCta.label}</Link>
              <a href={c.hero.secondaryCta.href} className="btn">{c.hero.secondaryCta.label}</a>
            </div>
            {c.statsSection.enabled && <div className="mt-3"><LiveStats section={c.statsSection} /></div>}
          </div>
          <VerdictCalculator scenarios={c.calculator.scenarios}
            labels={{ title: c.calculator.title, sub: c.calculator.sub, viable: c.calculator.viable, notViable: c.calculator.notViable }}
            lang={lang} />
        </div>
      </section>

      {/* ── ویژگی‌ها ── */}
      <section className="site-sec" id="features">
        <SecHead title={c.features.title} sub={c.features.sub} />
        <FeatureCarousel items={c.features.items} />
      </section>

      {/* ── فصل‌ها و محصولات ── */}
      <section className="site-sec" id="chapters">
        <div className="grid gap-4" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(300px, 100%), 1fr))' }}>
          <div>
            <SecHead title={c.chapters.title} sub={c.chapters.sub} />
            <ol className="grid gap-2">
              {c.chapters.items.map((it, i) => (
                <li key={it.title} className="glass site-card p-2 flex gap-2">
                  <span className="badge badge-accent num shrink-0" style={{ height: 22 }}>{n(i + 1)}</span>
                  <div className="min-w-0">
                    <div className="font-bold text-sm">{it.title}</div>
                    <p className="text-xs text-muted">{it.body}</p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
          <div id="products">
            <SecHead title={c.products.title} sub={c.products.sub} />
            <div className="grid gap-2">
              {c.products.items.map((it) => (
                <div key={it.title} className="glass site-card p-2 flex gap-2">
                  {it.icon && <span className="text-accent shrink-0 mt-[2px]"><Icon name={it.icon} size={17} /></span>}
                  <div className="min-w-0">
                    <div className="font-bold text-sm">{it.title}</div>
                    <p className="text-xs text-muted">{it.body}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* ── پلن‌ها: زنده از پنل ── */}
      <section className="site-sec" id="plans">
        <SecHead title={c.plansSection.title} sub={c.plansSection.sub} />
        {plans.length === 0 ? (
          <div className="glass p-3 text-sm text-muted text-center">
            {tx('هنوز پلنی برای فروش تعریف نشده است.', 'No plans are on sale yet.')}
          </div>
        ) : (
          <PlanCarousel plans={plans} c={c} isFa={isFa} money={money} n={n} tx={tx} />
        )}
        {c.plansSection.authNote && (
          <p className="text-xs text-muted text-center mt-3 flex items-center gap-1 justify-center">
            <Icon name="lock" size={13} />{c.plansSection.authNote}
          </p>
        )}
      </section>

      {/* ── خدمات + ارز ── */}
      <section className="site-sec" id="services">
        <div className="grid gap-4" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(300px, 100%), 1fr))' }}>
          <div>
            <SecHead title={c.services.title} sub={c.services.sub} />
            <div className="grid gap-2">
              {c.services.items.map((it) => (
                <div key={it.title} className="glass site-card p-2 flex gap-2">
                  {it.icon && <span className="text-accent shrink-0 mt-[2px]"><Icon name={it.icon} size={17} /></span>}
                  <div className="min-w-0">
                    <div className="font-bold text-sm">{it.title}</div>
                    <p className="text-xs text-muted">{it.body}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
          {c.currencySection.enabled && (
            <div>
              <SecHead title={c.currencySection.title} sub={c.currencySection.sub} />
              <CurrencyTicker codes={c.currencySection.codes} />
            </div>
          )}
        </div>
      </section>

      {/* ── ویدیو، لیست پخش و مستندات ──
          دمو این بخش را داشت و سایت نداشت؛ جایش بعد از «خدمات» است،
          همان‌جایی که در دمو بود (بین services و about). */}
      <section className="site-sec" id="media">
        <SecHead title={c.catalog.title} sub={c.catalog.sub} />
        <MediaSection c={c} n={n} tx={tx} />
      </section>

      {/* ── دربارهٔ ما + تماس ── */}
      <section className="site-sec" id="about">
        <div className="glass site-card p-3 grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(280px, 100%), 1fr))' }}>
          <div>
            <h2 className="text-lg font-extrabold mb-1">{c.about.title}</h2>
            <p className="text-sm text-muted leading-relaxed">{c.about.body}</p>
          </div>
          <div id="contact">
            <h2 className="text-lg font-extrabold mb-2">{c.contact.title}</h2>
            <div className="grid gap-1">
              {c.contact.email && (
                <a className="glass-sm p-2 flex items-center gap-2 text-sm" href={`mailto:${c.contact.email}`}>
                  <Icon name="mail" size={15} /><span className="en">{c.contact.email}</span>
                </a>
              )}
              {c.contact.phone && (
                <a className="glass-sm p-2 flex items-center gap-2 text-sm" href={`tel:${c.contact.phone}`}>
                  <Icon name="phone" size={15} />
                  <span className="num">{n(c.contact.phone)}</span>
                  <span className="text-xs text-muted">{tx('تلفن ثابت', 'Landline')}</span>
                </a>
              )}
              {c.contact.mobile && (
                <a className="glass-sm p-2 flex items-center gap-2 text-sm" href={`tel:${c.contact.mobile}`}>
                  <Icon name="phone" size={15} />
                  <span className="num">{n(c.contact.mobile)}</span>
                  <span className="text-xs text-muted">{tx('تلفن همراه', 'Mobile')}</span>
                </a>
              )}
              {c.contact.address && (
                <div className="glass-sm p-2 flex items-center gap-2 text-sm">
                  <Icon name="building" size={15} /><span>{c.contact.address}</span>
                </div>
              )}
            </div>
          </div>
        </div>
      </section>
    </>
  );
}

function SecHead({ title, sub }: { title: string; sub?: string }) {
  return (
    <div className="mb-3">
      <h2 className="text-xl font-extrabold">{title}</h2>
      {sub && <p className="text-sm text-muted">{sub}</p>}
    </div>
  );
}
