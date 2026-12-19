'use client';
/* مدیریت محتوای سایت — هر متنی که در سایت دیده می‌شود، از اینجا می‌آید.
   قانون: اگر رشته‌ای در سایت هست و اینجا ویرایش‌پذیر نیست، آن یک باگ است. */
import { T } from '@/components/ui/T';
import { useEffect, useMemo, useState } from 'react';
import { Badge, Button, Card, Empty, Field, Icon, Input, Note, SectionTitle, Switch, Table, Tabs, Textarea } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { toFaDigits } from '@/lib/format';
import { DEFAULT_SITE, DEFAULT_EN, mergeSite, SITE_STORAGE_KEY, unwrapSite, type SiteContent } from '@/lib/site-content';
import { collectTranslatableKeys } from '@/lib/site-i18n';
import { useAppStore } from '@/lib/store/app-store';
import { DATA_MODE, api } from '@/lib/api/client';
import { siteApi } from '@/lib/api/endpoints';

type Tab = 'brand' | 'hero' | 'sections' | 'plans' | 'media' | 'legal' | 'footer' | 'design' | 'seo' | 'i18n';

export default function SiteAdminPage() {
  const toast = useAppStore((s) => s.toast);
  const [c, setC] = useState<SiteContent>(DEFAULT_SITE);
  const [loaded, setLoaded] = useState(false);
  const [tab, setTab] = useState<Tab>('brand');
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);

  /* منبع حقیقت سرور است، نه مرورگر.

     تا امروز این صفحه فقط در localStorage می‌نوشت — یعنی سوپرادمین
     محتوا را عوض می‌کرد، «ذخیره شد» می‌دید، و سایت هیچ تغییری نمی‌کرد
     چون سایت از API می‌خواند. حالا اگر API در دسترس باشد همان‌جا
     نوشته و خوانده می‌شود؛ localStorage فقط پشتیبانِ حالت بدون سرور
     می‌ماند تا دمو هم کار کند. */
  const useApi = DATA_MODE === 'api';

  useEffect(() => {
    let alive = true;
    void (async () => {
      if (useApi) {
        try {
          const remote = unwrapSite(await siteApi.content());   // پاسخ { content, version } است
          if (alive && remote && Object.keys(remote).length) {
            setC(mergeSite(remote));
            setLoaded(true);
            return;
          }
        } catch { /* سرور نبود — به نسخهٔ محلی می‌افتیم */ }
      }
      try { const raw = localStorage.getItem(SITE_STORAGE_KEY); if (raw && alive) setC(mergeSite(JSON.parse(raw))); }
      catch { /* محتوای خراب = پیش‌فرض */ }
      if (alive) setLoaded(true);
    })();
    return () => { alive = false; };
  }, [useApi]);

  const up = (patch: Partial<SiteContent>) => { setC((prev) => ({ ...prev, ...patch })); setDirty(true); };

  const save = async () => {
    /* همیشه یک نسخهٔ محلی هم نگه می‌داریم: اگر سرور موقتاً قطع باشد،
       کارِ نیم‌ساعتهٔ مدیر نباید با یک رفرش از بین برود. */
    try { localStorage.setItem(SITE_STORAGE_KEY, JSON.stringify(c)); } catch { /* سقف حافظه */ }
    if (!useApi) {
      setDirty(false);
      toast('محتوای سایت ذخیره شد (حالت محلی).', 'success');
      return;
    }
    setSaving(true);
    try {
      await siteApi.updateContent({ content: c });   // سرور SiteContentIn { content } می‌خواهد
      /* کش سایت را همین‌جا باطل کن، وگرنه تغییر تا پنج دقیقه دیده
         نمی‌شود و مدیر فکر می‌کند ذخیره نشده. شکستِ این تماس ذخیره را
         باطل نمی‌کند — فقط یعنی سایت کمی دیرتر تازه می‌شود. */
      try { await fetch('/api/revalidate-site', { method: 'POST' }); } catch { /* کش خودش منقضی می‌شود */ }
      setDirty(false);
      toast('محتوای سایت ذخیره و روی سایت اعمال شد.', 'success');
    } catch (e) {
      toast(e instanceof Error ? e.message : 'ذخیره روی سرور انجام نشد — نسخهٔ محلی نگه داشته شد.', 'error');
    } finally {
      setSaving(false);
    }
  };

  /* برگشت به نسخهٔ قبلی (SITE-CMS-01) — سرور یک قدم قبل را نگه می‌دارد؛ دوباره زدنش برمی‌گرداند. */
  const [rolling, setRolling] = useState(false);
  const rollback = async () => {
    if (!window.confirm('محتوای سایت به نسخهٔ ذخیره‌شدهٔ قبلی برگردد؟ تغییرات ذخیره‌نشدهٔ این صفحه هم کنار گذاشته می‌شوند.')) return;
    setRolling(true);
    try {
      const r: any = await api.post('/site/content/rollback');
      const content = r?.content ?? {};
      setC(mergeSite(content as Partial<SiteContent>));
      try { localStorage.setItem(SITE_STORAGE_KEY, JSON.stringify(mergeSite(content))); } catch { /* سقف حافظه */ }
      try { await fetch('/api/revalidate-site', { method: 'POST' }); } catch { /* کش خودش منقضی می‌شود */ }
      setDirty(false);
      toast('محتوای سایت به نسخهٔ قبلی برگشت.', 'success');
    } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
    finally { setRolling(false); }
  };

  /* آپلود فایل → data URL. برای دمو کافی است؛ در عملیاتی باید به
     endpoint آپلود برود چون base64 حجیم است و سقف localStorage را می‌زند. */
  const readFile = (file: File, cb: (dataUrl: string) => void) => {
    if (file.size > 700 * 1024) { toast('حجم فایل زیاد است (سقف ۷۰۰KB در حالت دمو).', 'error'); return; }
    const r = new FileReader();
    r.onload = () => cb(String(r.result));
    r.readAsDataURL(file);
  };

  if (!loaded) return <Card><div className="skeleton" style={{ height: 220 }} /></Card>;

  return (
    <div className="grid gap-3">
      <PageHeader icon="globe" title="مدیریت سایت معرفی" sub="هیچ متنی در کد هاردکد نیست"
        action={<div className="flex gap-1 flex-wrap">
          {dirty && <Badge tone="warning" dot><T>ذخیره نشده</T></Badge>}
          <a href="/" target="_blank" rel="noreferrer"><Button variant="soft" icon="external" size="sm"><T>دیدن سایت</T></Button></a>
          {useApi && <Button variant="soft" icon="restore" size="sm" loading={rolling} onClick={() => void rollback()}><T>بازگشت به نسخهٔ قبل</T></Button>}
          <Button variant="primary" icon="save" size="sm" loading={saving} onClick={() => void save()}><T>ذخیره</T></Button>
        </div>} />

      {useApi
        ? <Note tone="info"><T>محتوا روی سرور ذخیره می‌شود و سایت حداکثر تا یک دقیقه بعد آن را نشان می‌دهد.</T></Note>
        : <Note tone="warning"><T>حالت نمایشی: محتوا فقط در همین مرورگر ذخیره می‌شود.</T></Note>}

      <Tabs active={tab} onChange={(k) => setTab(k as Tab)} tabs={[
        { key: 'brand', label: 'برند و لوگو', icon: 'sparkles' },
        { key: 'hero', label: 'قهرمان و ماشین‌حساب', icon: 'gauge' },
        { key: 'sections', label: 'بخش‌ها', icon: 'layers' },
        { key: 'plans', label: 'پلن، آمار، ارز', icon: 'currency' },
        { key: 'media', label: 'ویدیو و کاتالوگ', icon: 'play' },
        { key: 'legal', label: 'صفحات قانونی', icon: 'file' },
        { key: 'footer', label: 'فوتر', icon: 'list' },
        { key: 'design', label: 'فونت و رنگ', icon: 'palette' },
        { key: 'seo', label: 'سئو', icon: 'search' },
        { key: 'i18n', label: 'ترجمهٔ انگلیسی', icon: 'globe' },
      ]} />

      {tab === 'brand' && (
        <Card>
          <SectionTitle icon="sparkles" title="برند" />
          <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
            <Field label="نام برند"><Input value={c.brand.name} onChange={(e) => up({ brand: { ...c.brand, name: e.target.value } })} /></Field>
            <Field label="شعار"><Input value={c.brand.tagline} onChange={(e) => up({ brand: { ...c.brand, tagline: e.target.value } })} /></Field>
            <Field label="ارتفاع لوگوی هدر (px)"><Input ltr inputMode="numeric" value={c.brand.logoHeight ?? 30}
              onChange={(e) => up({ brand: { ...c.brand, logoHeight: Number(e.target.value) || 30 } })} /></Field>
            <Field label="ارتفاع نام‌نوشت فوتر (px)"><Input ltr inputMode="numeric" value={c.brand.wordmarkHeight ?? 34}
              onChange={(e) => up({ brand: { ...c.brand, wordmarkHeight: Number(e.target.value) || 34 } })} /></Field>
          </div>

          <SectionTitle icon="upload" title="لوگوها" sub="PNG یا SVG — تا وقتی چیزی آپلود نشده، نشانِ ساخته‌شدهٔ برند استفاده می‌شود، نه آیکون عمومی" />
          <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
            {([['logo', 'لوگوی هدر'], ['wordmark', 'نام‌نوشت فوتر'], ['logoDark', 'لوگوی تم تیره'], ['favicon', 'فاوآیکون']] as const).map(([key, label]) => (
              <div key={key} className="glass-sm p-2 grid gap-2">
                <span className="text-sm font-semibold">{label}</span>
                {c.brand[key]
                  // eslint-disable-next-line @next/next/no-img-element
                  ? <img src={c.brand[key]} alt={label} style={{ height: 40, width: 'auto', objectFit: 'contain' }} />
                  : <div className="text-xs text-muted"><T>تصویری انتخاب نشده</T></div>}
                <div className="flex gap-1">
                  <label className="btn btn-soft btn-sm">
                    <Icon name="upload" size={13} /><span><T>انتخاب</T></span>
                    <input type="file" accept="image/*" hidden onChange={(e) => {
                      const f = e.target.files?.[0]; if (f) readFile(f, (d) => up({ brand: { ...c.brand, [key]: d } }));
                      e.target.value = '';
                    }} />
                  </label>
                  {c.brand[key] && <Button size="sm" variant="danger" onClick={() => up({ brand: { ...c.brand, [key]: '' } })}><Icon name="trash" size={13} /></Button>}
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {tab === 'hero' && (
        <div className="grid gap-3">
          <Card>
            <SectionTitle icon="sparkles" title="بخش قهرمان" />
            <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
              <Field label="برچسب بالای عنوان"><Input value={c.hero.eyebrow} onChange={(e) => up({ hero: { ...c.hero, eyebrow: e.target.value } })} /></Field>
              <Field label="عنوان اصلی"><Input value={c.hero.title} onChange={(e) => up({ hero: { ...c.hero, title: e.target.value } })} /></Field>
              <Field label="متن معرفی" className="col-span-full"><Textarea rows={3} value={c.hero.body} onChange={(e) => up({ hero: { ...c.hero, body: e.target.value } })} /></Field>
              <Field label="دکمهٔ اصلی — متن"><Input value={c.hero.primaryCta.label} onChange={(e) => up({ hero: { ...c.hero, primaryCta: { ...c.hero.primaryCta, label: e.target.value } } })} /></Field>
              <Field label="دکمهٔ اصلی — مسیر"><Input ltr value={c.hero.primaryCta.href} onChange={(e) => up({ hero: { ...c.hero, primaryCta: { ...c.hero.primaryCta, href: e.target.value } } })} /></Field>
              <Field label="دکمهٔ دوم — متن"><Input value={c.hero.secondaryCta.label} onChange={(e) => up({ hero: { ...c.hero, secondaryCta: { ...c.hero.secondaryCta, label: e.target.value } } })} /></Field>
              <Field label="دکمهٔ دوم — مسیر"><Input ltr value={c.hero.secondaryCta.href} onChange={(e) => up({ hero: { ...c.hero, secondaryCta: { ...c.hero.secondaryCta, href: e.target.value } } })} /></Field>
            </div>
          </Card>

          <Card>
            <SectionTitle icon="gauge" title="ماشین‌حساب زنده" sub="سناریوهایی که بازدیدکننده می‌تواند امتحان کند" />
            <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
              <Field label="عنوان"><Input value={c.calculator.title} onChange={(e) => up({ calculator: { ...c.calculator, title: e.target.value } })} /></Field>
              <Field label="زیرعنوان"><Input value={c.calculator.sub} onChange={(e) => up({ calculator: { ...c.calculator, sub: e.target.value } })} /></Field>
              <Field label="برچسب توجیه‌پذیر"><Input value={c.calculator.viable} onChange={(e) => up({ calculator: { ...c.calculator, viable: e.target.value } })} /></Field>
              <Field label="برچسب توجیه‌ناپذیر"><Input value={c.calculator.notViable} onChange={(e) => up({ calculator: { ...c.calculator, notViable: e.target.value } })} /></Field>
            </div>
            <Table nowrapHead head={['نام سناریو', 'سرمایه (میلیارد ریال)', 'حاشیهٔ سود (٪)', '']}>
              {c.calculator.scenarios.map((sc, i) => (
                <tr key={i}>
                  <td><Input value={sc.label} style={{ padding: '6px 9px' }}
                    onChange={(e) => up({ calculator: { ...c.calculator, scenarios: c.calculator.scenarios.map((x, j) => (j === i ? { ...x, label: e.target.value } : x)) } })} /></td>
                  <td><Input ltr inputMode="numeric" value={sc.investBn} style={{ padding: '6px 9px', maxWidth: 110 }}
                    onChange={(e) => up({ calculator: { ...c.calculator, scenarios: c.calculator.scenarios.map((x, j) => (j === i ? { ...x, investBn: Number(e.target.value) || 0 } : x)) } })} /></td>
                  <td><Input ltr inputMode="numeric" value={sc.marginPct} style={{ padding: '6px 9px', maxWidth: 100 }}
                    onChange={(e) => up({ calculator: { ...c.calculator, scenarios: c.calculator.scenarios.map((x, j) => (j === i ? { ...x, marginPct: Number(e.target.value) || 0 } : x)) } })} /></td>
                  <td><Button size="sm" variant="danger" onClick={() => up({ calculator: { ...c.calculator, scenarios: c.calculator.scenarios.filter((_, j) => j !== i) } })}><Icon name="trash" size={13} /></Button></td>
                </tr>
              ))}
            </Table>
            <Button size="sm" variant="soft" icon="plus" className="mt-2"
              onClick={() => up({ calculator: { ...c.calculator, scenarios: [...c.calculator.scenarios, { label: 'سناریوی جدید', investBn: 30, marginPct: 25 }] } })}><T>افزودن سناریو</T></Button>
          </Card>
        </div>
      )}

      {tab === 'sections' && (
        <div className="grid gap-3">
          {(['chapters', 'features', 'products', 'services'] as const).map((key) => (
            <Card key={key}>
              <SectionTitle icon="layers" title={c[key].title}
                action={<Button size="sm" variant="soft" icon="plus"
                  onClick={() => up({ [key]: { ...c[key], items: [...c[key].items, { title: 'عنوان جدید', body: '', icon: 'sparkles' }] } } as any)}><T>افزودن مورد</T></Button>} />
              <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
                <Field label="عنوان بخش"><Input value={c[key].title} onChange={(e) => up({ [key]: { ...c[key], title: e.target.value } } as any)} /></Field>
                <Field label="زیرعنوان"><Input value={c[key].sub} onChange={(e) => up({ [key]: { ...c[key], sub: e.target.value } } as any)} /></Field>
                <Field label="عنوان کوتاه در نوار بالا" hint="عنوان بلند، نوار ناوبری را پر می‌کند و بقیهٔ آیتم‌ها را بیرون می‌اندازد">
                  <Input value={c[key].navLabel ?? ''} placeholder={c[key].title}
                    onChange={(e) => up({ [key]: { ...c[key], navLabel: e.target.value } } as any)} /></Field>
              </div>
              <div className="grid gap-2 mt-2">
                {c[key].items.map((it, i) => (
                  <div key={i} className="glass-sm p-2 grid gap-2">
                    <div className="flex gap-2 items-end flex-wrap">
                      <Field label={`عنوان ${i + 1}`} className="flex-1"><Input value={it.title}
                        onChange={(e) => up({ [key]: { ...c[key], items: c[key].items.map((x, j) => (j === i ? { ...x, title: e.target.value } : x)) } } as any)} /></Field>
                      <Field label="آیکون"><Input ltr value={it.icon ?? ''} style={{ maxWidth: 120 }}
                        onChange={(e) => up({ [key]: { ...c[key], items: c[key].items.map((x, j) => (j === i ? { ...x, icon: e.target.value } : x)) } } as any)} /></Field>
                      <Button variant="danger" onClick={() => up({ [key]: { ...c[key], items: c[key].items.filter((_, j) => j !== i) } } as any)}><Icon name="trash" size={14} /></Button>
                    </div>
                    <Field label="متن"><Textarea rows={2} value={it.body}
                      onChange={(e) => up({ [key]: { ...c[key], items: c[key].items.map((x, j) => (j === i ? { ...x, body: e.target.value } : x)) } } as any)} /></Field>
                  </div>
                ))}
              </div>
            </Card>
          ))}
          <Card>
            <SectionTitle icon="building" title="دربارهٔ ما و تماس" />
            <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
              <Field label="عنوان دربارهٔ ما"><Input value={c.about.title} onChange={(e) => up({ about: { ...c.about, title: e.target.value } })} /></Field>
              <Field label="عنوان تماس"><Input value={c.contact.title} onChange={(e) => up({ contact: { ...c.contact, title: e.target.value } })} /></Field>
              <Field label="متن دربارهٔ ما" className="col-span-full"><Textarea rows={3} value={c.about.body} onChange={(e) => up({ about: { ...c.about, body: e.target.value } })} /></Field>
              <Field label="ایمیل"><Input ltr value={c.contact.email} onChange={(e) => up({ contact: { ...c.contact, email: e.target.value } })} /></Field>
              <Field label="تلفن ثابت"><Input ltr value={c.contact.phone} onChange={(e) => up({ contact: { ...c.contact, phone: e.target.value } })} /></Field>
              <Field label="تلفن همراه"><Input ltr value={c.contact.mobile ?? ''} onChange={(e) => up({ contact: { ...c.contact, mobile: e.target.value } })} /></Field>
              <Field label="نشانی"><Input value={c.contact.address} onChange={(e) => up({ contact: { ...c.contact, address: e.target.value } })} /></Field>
              <Field label="عنوان کوتاه «دربارهٔ ما» در نوار"><Input value={c.about.navLabel ?? ''} placeholder={c.about.title}
                onChange={(e) => up({ about: { ...c.about, navLabel: e.target.value } })} /></Field>
              <Field label="عنوان کوتاه «تماس» در نوار"><Input value={c.contact.navLabel ?? ''} placeholder={c.contact.title}
                onChange={(e) => up({ contact: { ...c.contact, navLabel: e.target.value } })} /></Field>
            </div>
          </Card>
        </div>
      )}

      {tab === 'plans' && (
        <div className="grid gap-3">
          <Card>
            <SectionTitle icon="card" title="بخش پلن‌ها" />
            <Note tone="info">فهرست پلن‌ها از «مدیریت لایسنس ← پلن‌ها» خوانده می‌شود؛ اینجا فقط عنوان و متن بخش را تنظیم می‌کنید تا دو جا از هم عقب نمانند.</Note>
            <div className="grid gap-2 mt-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
              <Field label="عنوان"><Input value={c.plansSection.title} onChange={(e) => up({ plansSection: { ...c.plansSection, title: e.target.value } })} /></Field>
              <Field label="زیرعنوان"><Input value={c.plansSection.sub} onChange={(e) => up({ plansSection: { ...c.plansSection, sub: e.target.value } })} /></Field>
              <Field label="متن دکمه"><Input value={c.plansSection.ctaLabel} onChange={(e) => up({ plansSection: { ...c.plansSection, ctaLabel: e.target.value } })} /></Field>
              <Field label="عنوان کوتاه در نوار بالا"><Input value={c.plansSection.navLabel ?? ''} placeholder={c.plansSection.title}
                onChange={(e) => up({ plansSection: { ...c.plansSection, navLabel: e.target.value } })} /></Field>
              <Field label="یادداشت زیر دکمه‌ها" hint="خرید بدون حساب ممکن نیست؛ این جمله همان را می‌گوید" className="col-span-full">
                <Input value={c.plansSection.authNote ?? ''}
                  onChange={(e) => up({ plansSection: { ...c.plansSection, authNote: e.target.value } })} /></Field>
            </div>

            <SectionTitle icon="list" title="برچسب مشخصات پلن" sub="این‌ها روی هر کارت پلن دیده می‌شوند" />
            <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}>
              {([['proposals', 'سقف طرح'], ['users', 'سقف کاربر'], ['free', 'طرح رایگان'],
                 ['duration', 'مدت اعتبار'], ['popular', 'نشان پیشنهاد']] as const).map(([k, label]) => (
                <Field key={k} label={label}>
                  <Input value={c.plansSection.labels?.[k] ?? ''}
                    onChange={(e) => up({ plansSection: { ...c.plansSection,
                      labels: { ...(c.plansSection.labels ?? { proposals: '', users: '', free: '', duration: '', popular: '' }), [k]: e.target.value } } })} />
                </Field>
              ))}
            </div>
          </Card>

          <Card>
            <SectionTitle icon="trend" title="آمار زنده" sub="از سامانه خوانده می‌شود، دستی وارد نمی‌شود" />
            <Switch checked={c.statsSection.enabled} label="نمایش در سایت" onChange={(v) => up({ statsSection: { ...c.statsSection, enabled: v } })} />
            <div className="grid gap-2 mt-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
              <Field label="عنوان"><Input value={c.statsSection.title} onChange={(e) => up({ statsSection: { ...c.statsSection, title: e.target.value } })} /></Field>
              <Field label="زیرعنوان"><Input value={c.statsSection.sub} onChange={(e) => up({ statsSection: { ...c.statsSection, sub: e.target.value } })} /></Field>
            </div>
            <div className="grid gap-1 mt-2">
              {c.statsSection.items.map((it, i) => (
                <div key={it.key} className="glass-sm p-2 flex items-center gap-2">
                  <span className="badge en">{it.key}</span>
                  <Input value={it.label} style={{ padding: '6px 9px' }}
                    onChange={(e) => up({ statsSection: { ...c.statsSection, items: c.statsSection.items.map((x, j) => (j === i ? { ...x, label: e.target.value } : x)) } })} />
                  <Switch checked={it.enabled} onChange={(v) => up({ statsSection: { ...c.statsSection, items: c.statsSection.items.map((x, j) => (j === i ? { ...x, enabled: v } : x)) } })} />
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <SectionTitle icon="currency" title="نرخ ارز" sub="از سرویس آنلاین یا نرخ‌های داخلی سامانه" />
            <Switch checked={c.currencySection.enabled} label="نمایش در سایت" onChange={(v) => up({ currencySection: { ...c.currencySection, enabled: v } })} />
            <div className="grid gap-2 mt-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
              <Field label="عنوان"><Input value={c.currencySection.title} onChange={(e) => up({ currencySection: { ...c.currencySection, title: e.target.value } })} /></Field>
              <Field label="زیرعنوان"><Input value={c.currencySection.sub} onChange={(e) => up({ currencySection: { ...c.currencySection, sub: e.target.value } })} /></Field>
              <Field label="کدهای نمایشی" hint="با ویرگول جدا کنید — مثلاً USD,EUR,GOLD18">
                <Input ltr value={c.currencySection.codes.join(',')}
                  onChange={(e) => up({ currencySection: { ...c.currencySection, codes: e.target.value.split(',').map((x) => x.trim()).filter(Boolean) } })} />
              </Field>
            </div>
            <Note tone="info"><T>نرخ‌ها از بخش «نرخ ارز و طلا» پنل خوانده می‌شوند.</T></Note>
          </Card>
        </div>
      )}

      {/* ── ویدیو و کاتالوگ ──
          بدون این تب، بخش «ویدیو و آموزش» سایت رندر می‌شد ولی هیچ راهی
          برای گذاشتن نشانی ویدیو نبود — یعنی همان «رشته‌ای در سایت که
          اینجا ویرایش‌پذیر نیست»، که بالای این فایل باگ اعلام شده. */}
      {tab === 'media' && (
        <div className="grid gap-3">
          <Card>
            <SectionTitle icon="play" title="فیلم معرفی" />
            <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
              <Field label="عنوان بخش"><Input value={c.catalog.title}
                onChange={(e) => up({ catalog: { ...c.catalog, title: e.target.value } })} /></Field>
              <Field label="عنوان کوتاه در نوار بالا"><Input value={c.catalog.navLabel ?? ''} placeholder={c.catalog.title}
                onChange={(e) => up({ catalog: { ...c.catalog, navLabel: e.target.value } })} /></Field>
              <Field label="زیرعنوان بخش" className="col-span-full"><Textarea rows={2} value={c.catalog.sub}
                onChange={(e) => up({ catalog: { ...c.catalog, sub: e.target.value } })} /></Field>
              <Field label="عنوان فیلم"><Input value={c.catalog.videoTitle ?? ''}
                onChange={(e) => up({ catalog: { ...c.catalog, videoTitle: e.target.value } })} /></Field>
              <Field label="یادداشت زیر فیلم"><Input value={c.catalog.videoNote ?? ''}
                onChange={(e) => up({ catalog: { ...c.catalog, videoNote: e.target.value } })} /></Field>
              <Field label="نشانی ویدیو" className="col-span-full"
                hint="یوتیوب، آپارات یا فایل mp4 — نشانی صفحهٔ تماشا هم قبول است و خودش به نشانی جاسازی تبدیل می‌شود">
                <Input ltr value={c.catalog.videoUrl ?? ''}
                  onChange={(e) => up({ catalog: { ...c.catalog, videoUrl: e.target.value } })} /></Field>
            </div>
          </Card>

          <Card>
            <SectionTitle icon="list" title="لیست پخش آموزش‌ها"
              action={<Button size="sm" variant="soft" icon="plus"
                onClick={() => up({ catalog: { ...c.catalog, videos: [...(c.catalog.videos ?? []), { title: 'آموزش جدید', duration: '', url: '', cat: 'other' }] } })}>
                <T>افزودن ویدیو</T></Button>} />
            {(c.catalog.videos ?? []).length === 0
              ? <Empty icon="play" title="هنوز ویدیویی اضافه نشده" />
              : (
                <div className="grid gap-2">
                  {(c.catalog.videos ?? []).map((v, i) => {
                    const patch = (next: Partial<typeof v>) => up({
                      catalog: { ...c.catalog, videos: (c.catalog.videos ?? []).map((x, j) => (j === i ? { ...x, ...next } : x)) },
                    });
                    return (
                      <div key={i} className="glass-sm p-2 grid gap-2">
                        <div className="flex gap-2 items-end flex-wrap">
                          <Field label={`عنوان ${toFaDigits(i + 1)}`} className="flex-1">
                            <Input value={v.title} onChange={(e) => patch({ title: e.target.value })} /></Field>
                          <Field label="مدت" hint="مثل ۱۰:۲۴">
                            <Input ltr value={v.duration ?? ''} style={{ maxWidth: 110 }}
                              onChange={(e) => patch({ duration: e.target.value })} /></Field>
                          <Field label="دسته" hint="کلید دسته، نه برچسب">
                            <Input ltr value={v.cat ?? ''} style={{ maxWidth: 140 }}
                              onChange={(e) => patch({ cat: e.target.value })} /></Field>
                          <Button variant="danger"
                            onClick={() => up({ catalog: { ...c.catalog, videos: (c.catalog.videos ?? []).filter((_, j) => j !== i) } })}>
                            <Icon name="trash" size={14} /></Button>
                        </div>
                        <Field label="نشانی ویدیو" hint="خالی بماند، روی سایت «به‌زودی» نشان داده می‌شود">
                          <Input ltr value={v.url ?? ''} onChange={(e) => patch({ url: e.target.value })} /></Field>
                      </div>
                    );
                  })}
                </div>
              )}
            <div className="mt-2">
              <Note tone="info">
                <T>برچسب فارسی هر دسته در «برچسب دسته‌ها» پایین همین صفحه تعیین می‌شود. دستهٔ بی‌برچسب، با همان کلیدش نشان داده می‌شود.</T>
              </Note>
            </div>
          </Card>

          <Card>
            <SectionTitle icon="filter" title="برچسب دسته‌ها"
              action={<Button size="sm" variant="soft" icon="plus"
                onClick={() => {
                  const key = `cat${Object.keys(c.catalog.catLabels ?? {}).length + 1}`;
                  up({ catalog: { ...c.catalog, catLabels: { ...(c.catalog.catLabels ?? {}), [key]: 'دستهٔ جدید' } } });
                }}><T>افزودن دسته</T></Button>} />
            <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
              {Object.entries(c.catalog.catLabels ?? {}).map(([key, label]) => (
                <Field key={key} label={key}>
                  <div className="flex gap-1">
                    <Input value={label} onChange={(e) => up({ catalog: { ...c.catalog, catLabels: { ...(c.catalog.catLabels ?? {}), [key]: e.target.value } } })} />
                    {key !== 'all' && (
                      <Button variant="danger" onClick={() => {
                        const next = { ...(c.catalog.catLabels ?? {}) };
                        delete next[key];
                        up({ catalog: { ...c.catalog, catLabels: next } });
                      }}><Icon name="trash" size={14} /></Button>
                    )}
                  </div>
                </Field>
              ))}
            </div>
          </Card>

          <Card>
            <SectionTitle icon="download" title="مستندات و کاتالوگ"
              action={<Button size="sm" variant="soft" icon="plus"
                onClick={() => up({ catalog: { ...c.catalog, files: [...c.catalog.files, { label: 'سند جدید', href: '' }] } })}>
                <T>افزودن سند</T></Button>} />
            {c.catalog.files.length === 0
              ? <Empty icon="file" title="سندی اضافه نشده" />
              : (
                <div className="grid gap-2">
                  {c.catalog.files.map((f, i) => (
                    <div key={i} className="flex gap-2 items-end flex-wrap">
                      <Field label={`نام سند ${toFaDigits(i + 1)}`} className="flex-1"><Input value={f.label}
                        onChange={(e) => up({ catalog: { ...c.catalog, files: c.catalog.files.map((x, j) => (j === i ? { ...x, label: e.target.value } : x)) } })} /></Field>
                      <Field label="نشانی دانلود" className="flex-1"><Input ltr value={f.href}
                        onChange={(e) => up({ catalog: { ...c.catalog, files: c.catalog.files.map((x, j) => (j === i ? { ...x, href: e.target.value } : x)) } })} /></Field>
                      <Button variant="danger" onClick={() => up({ catalog: { ...c.catalog, files: c.catalog.files.filter((_, j) => j !== i) } })}>
                        <Icon name="trash" size={14} /></Button>
                    </div>
                  ))}
                </div>
              )}
          </Card>
        </div>
      )}

      {tab === 'legal' && (
        <div className="grid gap-3">
          {c.legal.map((page, pi) => (
            <Card key={page.slug}>
              <SectionTitle icon="file" title={page.title} sub={`/legal/${page.slug}`}
                action={<Button size="sm" variant="soft" icon="plus"
                  onClick={() => up({ legal: c.legal.map((p, j) => (j === pi ? { ...p, sections: [...p.sections, { title: 'بند جدید', body: '' }] } : p)) })}><T>افزودن بند</T></Button>} />
              <Field label="عنوان صفحه"><Input value={page.title}
                onChange={(e) => up({ legal: c.legal.map((p, j) => (j === pi ? { ...p, title: e.target.value } : p)) })} /></Field>
              {page.slug === 'terms' && (
                <div className="grid gap-2 mt-2" data-testid="terms-version-editor">
                  <div className="flex gap-2 items-end flex-wrap">
                    <Field label="شمارهٔ نسخهٔ قوانین" className="flex-1"><Input dir="ltr" value={page.version ?? ''} placeholder="خالی = خودکار از روی متن"
                      onChange={(e) => up({ legal: c.legal.map((p, j) => (j === pi ? { ...p, version: e.target.value.replace(/[^\w.\-]/g, '').slice(0, 40) } : p)) })} /></Field>
                    <Switch checked={page.requiresReaccept === true} label="کاربران قبلی دوباره بپذیرند"
                      onChange={(v) => up({ legal: c.legal.map((p, j) => (j === pi ? { ...p, requiresReaccept: v } : p)) })} />
                  </div>
                  <Note tone="info"><T>ثبت‌نام و پذیرش در کنسول همین نسخه را ثبت می‌کنند. شمارهٔ خالی یعنی هر تغییر متن نسخهٔ تازه است. برای تغییر اساسی، «دوباره بپذیرند» را روشن کنید.</T></Note>
                </div>
              )}
              <div className="grid gap-2 mt-2">
                {page.sections.map((sec, si) => (
                  <div key={si} className="glass-sm p-2 grid gap-2">
                    <div className="flex gap-2 items-end">
                      <Field label={`عنوان بند ${si + 1}`} className="flex-1"><Input value={sec.title}
                        onChange={(e) => up({ legal: c.legal.map((p, j) => (j === pi ? { ...p, sections: p.sections.map((x, k) => (k === si ? { ...x, title: e.target.value } : x)) } : p)) })} /></Field>
                      <Button variant="danger" onClick={() => up({ legal: c.legal.map((p, j) => (j === pi ? { ...p, sections: p.sections.filter((_, k) => k !== si) } : p)) })}><Icon name="trash" size={14} /></Button>
                    </div>
                    <Textarea rows={3} value={sec.body}
                      onChange={(e) => up({ legal: c.legal.map((p, j) => (j === pi ? { ...p, sections: p.sections.map((x, k) => (k === si ? { ...x, body: e.target.value } : x)) } : p)) })} />
                  </div>
                ))}
              </div>
            </Card>
          ))}
        </div>
      )}

      {tab === 'footer' && (
        <div className="grid gap-3">
          <Card>
            <SectionTitle icon="list" title="فوتر" />
            <div className="grid gap-2">
              <Field label="متن معرفی کوتاه"><Textarea rows={2} value={c.footer.about} onChange={(e) => up({ footer: { ...c.footer, about: e.target.value } })} /></Field>
              <Field label="متن حق نشر" hint="سال به‌صورت خودکار قبلش می‌آید">
                <Input value={c.footer.copyright} onChange={(e) => up({ footer: { ...c.footer, copyright: e.target.value } })} />
              </Field>
              <Switch checked={c.footer.showLegalLinks}
                label="تکرار لینک صفحات قانونی زیر نوار حق نشر"
                onChange={(v) => up({ footer: { ...c.footer, showLegalLinks: v } })} />
              <p className="text-xs text-muted">
                <T>معمولاً لازم نیست: ستون «قانونی» در همین فوتر همان لینک‌ها را دارد و تکرارشان فقط شلوغی است.</T>
              </p>
            </div>
          </Card>

          <Card>
            <SectionTitle icon="link" title="ستون‌های فوتر"
              action={<Button size="sm" variant="soft" icon="plus"
                onClick={() => up({ footer: { ...c.footer, columns: [...c.footer.columns, { title: 'ستون جدید', links: [] }] } })}><T>ستون جدید</T></Button>} />
            <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))' }}>
              {c.footer.columns.map((col, ci) => (
                <div key={ci} className="glass-sm p-2 grid gap-2">
                  <div className="flex gap-1 items-end">
                    <Field label="عنوان ستون" className="flex-1"><Input value={col.title}
                      onChange={(e) => up({ footer: { ...c.footer, columns: c.footer.columns.map((x, j) => (j === ci ? { ...x, title: e.target.value } : x)) } })} /></Field>
                    <Button variant="danger" size="sm" onClick={() => up({ footer: { ...c.footer, columns: c.footer.columns.filter((_, j) => j !== ci) } })}><Icon name="trash" size={13} /></Button>
                  </div>
                  {col.links.map((l, li) => (
                    <div key={li} className="flex gap-1">
                      <Input value={l.label} style={{ padding: '6px 9px' }} placeholder="متن"
                        onChange={(e) => up({ footer: { ...c.footer, columns: c.footer.columns.map((x, j) => (j === ci ? { ...x, links: x.links.map((y, k) => (k === li ? { ...y, label: e.target.value } : y)) } : x)) } })} />
                      <Input ltr value={l.href} style={{ padding: '6px 9px' }} placeholder="/path"
                        onChange={(e) => up({ footer: { ...c.footer, columns: c.footer.columns.map((x, j) => (j === ci ? { ...x, links: x.links.map((y, k) => (k === li ? { ...y, href: e.target.value } : y)) } : x)) } })} />
                      <Button size="sm" variant="danger" onClick={() => up({ footer: { ...c.footer, columns: c.footer.columns.map((x, j) => (j === ci ? { ...x, links: x.links.filter((_, k) => k !== li) } : x)) } })}><Icon name="x" size={12} /></Button>
                    </div>
                  ))}
                  <Button size="sm" variant="ghost" icon="plus"
                    onClick={() => up({ footer: { ...c.footer, columns: c.footer.columns.map((x, j) => (j === ci ? { ...x, links: [...x.links, { label: 'لینک', href: '#' }] } : x)) } })}><T>افزودن لینک</T></Button>
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <SectionTitle icon="link" title="شبکه‌های اجتماعی"
              action={<Button size="sm" variant="soft" icon="plus"
                onClick={() => up({ footer: { ...c.footer, social: [...c.footer.social, { label: 'شبکه', href: 'https://' }] } })}><T>افزودن</T></Button>} />
            <div className="grid gap-1">
              {c.footer.social.map((s, i) => (
                <div key={i} className="flex gap-1">
                  <Input value={s.label} style={{ padding: '6px 9px' }}
                    onChange={(e) => up({ footer: { ...c.footer, social: c.footer.social.map((x, j) => (j === i ? { ...x, label: e.target.value } : x)) } })} />
                  <Input ltr value={s.href} style={{ padding: '6px 9px' }}
                    onChange={(e) => up({ footer: { ...c.footer, social: c.footer.social.map((x, j) => (j === i ? { ...x, href: e.target.value } : x)) } })} />
                  <Button size="sm" variant="danger" onClick={() => up({ footer: { ...c.footer, social: c.footer.social.filter((_, j) => j !== i) } })}><Icon name="x" size={12} /></Button>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}

      {tab === 'design' && (
        <Card>
          <SectionTitle icon="palette" title="فونت و رنگ سایت" />
          <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))' }}>
            <Field label="نام فونت"><Input ltr value={c.typography.fontFamily}
              onChange={(e) => up({ typography: { ...c.typography, fontFamily: e.target.value } })} /></Field>
            <Field label="مقیاس فونت" hint="۱ = پیش‌فرض">
              <Input ltr inputMode="decimal" value={c.typography.baseScale}
                onChange={(e) => up({ typography: { ...c.typography, baseScale: Number(e.target.value) || 1 } })} />
            </Field>
            <Field label="رنگ تأکیدی">
              <input type="color" value={`#${c.theme.accent}`} style={{ width: 46, height: 36, border: 'none', background: 'none', cursor: 'pointer' }}
                onChange={(e) => up({ theme: { ...c.theme, accent: e.target.value.slice(1) } })} />
            </Field>
            <Field label="رنگ تأکیدی دوم">
              <input type="color" value={`#${c.theme.accent2}`} style={{ width: 46, height: 36, border: 'none', background: 'none', cursor: 'pointer' }}
                onChange={(e) => up({ theme: { ...c.theme, accent2: e.target.value.slice(1) } })} />
            </Field>
          </div>

          <SectionTitle icon="upload" title="آپلود فونت" sub="woff2 توصیه می‌شود — سبک‌ترین و پرپوشش‌ترین" />
          <div className="glass-sm p-2 grid gap-2">
            {c.typography.fontUrl
              ? <div className="text-sm" style={{ fontFamily: c.typography.fontFamily }}><T>نمونهٔ متن با فونت بارگذاری‌شده — آ ب پ ت ۱۲۳</T></div>
              : <div className="text-xs text-muted"><T>فونتی آپلود نشده؛ Vazirmatn پیش‌فرض استفاده می‌شود.</T></div>}
            <div className="flex gap-1">
              <label className="btn btn-soft btn-sm">
                <Icon name="upload" size={13} /><span><T>انتخاب فایل فونت</T></span>
                <input type="file" accept=".woff2,.woff,.ttf,.otf" hidden onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) readFile(f, (d) => up({ typography: { ...c.typography, fontUrl: d, fontFamily: f.name.replace(/\.[^.]+$/, '') } }));
                  e.target.value = '';
                }} />
              </label>
              {c.typography.fontUrl && <Button size="sm" variant="danger" onClick={() => up({ typography: { ...c.typography, fontUrl: '' } })}><T>حذف فونت</T></Button>}
            </div>
          </div>
        </Card>
      )}

      {tab === 'seo' && (
        <Card>
          <SectionTitle icon="search" title="سئو" sub="عنوان و توضیحات صفحه در نتایج جست‌وجو" />
          <div className="grid gap-2">
            <Field label="عنوان صفحه"><Input value={c.seo.title} onChange={(e) => up({ seo: { ...c.seo, title: e.target.value } })} /></Field>
            <Field label="توضیحات" hint="۱۲۰ تا ۱۶۰ کاراکتر بهترین نتیجه را می‌دهد">
              <Textarea rows={2} value={c.seo.description} onChange={(e) => up({ seo: { ...c.seo, description: e.target.value } })} />
            </Field>
            <Field label="کلیدواژه‌ها"><Input value={c.seo.keywords} onChange={(e) => up({ seo: { ...c.seo, keywords: e.target.value } })} /></Field>
          </div>
        </Card>
      )}

      {tab === 'i18n' && <TranslationTab c={c} up={up} />}
    </div>
  );
}

/* ══════════ ترجمهٔ انگلیسی ══════════
   فهرست کلیدها از خودِ محتوا ساخته می‌شود، نه از یک لیست دستی. یعنی
   هر بخشی که فردا به سایت اضافه شود، همان روز اینجا قابل ترجمه است و
   کسی یادش نمی‌رود.

   ترجمه‌نشده‌ها بالا می‌آیند: کاری که مانده باید دیده شود، نه اینکه
   لای صد ردیفِ تمام‌شده گم شود. */
function TranslationTab({ c, up }: { c: SiteContent; up: (patch: Partial<SiteContent>) => void }) {
  const [onlyMissing, setOnlyMissing] = useState(false);
  const [q, setQ] = useState('');

  const en = c.i18n?.en ?? {};
  const keys = useMemo(() => collectTranslatableKeys(c), [c]);

  const setEn = (key: string, value: string) =>
    up({ i18n: { en: { ...en, [key]: value } } });

  const filtered = keys
    .filter((k) => (onlyMissing ? !en[k.key]?.trim() : true))
    .filter((k) => {
      if (!q.trim()) return true;
      const needle = q.trim().toLowerCase();
      return k.key.toLowerCase().includes(needle)
        || k.fa.toLowerCase().includes(needle)
        || (en[k.key] ?? '').toLowerCase().includes(needle);
    })
    .sort((a, b) => Number(Boolean(en[a.key])) - Number(Boolean(en[b.key])));

  const done = keys.filter((k) => en[k.key]?.trim()).length;

  return (
    <div className="grid gap-3">
      <Card>
        <SectionTitle icon="globe" title="ترجمهٔ انگلیسی سایت"
          sub="با زدن دکمهٔ EN در سایت، همین متن‌ها نشان داده می‌شوند"
          action={<Badge tone={done === keys.length ? 'success' : 'warning'}>
            {toFaDigits(done)} از {toFaDigits(keys.length)}
          </Badge>} />

        <Note tone="info">
          <T>هر کلید که خالی بماند، متن فارسی سر جایش می‌ماند — جای خالی روی سایت از فارسی بدتر است.</T>
        </Note>

        <div className="flex gap-2 flex-wrap items-end mt-2">
          <Field label="جست‌وجو" className="flex-1" >
            <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="بخشی از کلید یا متن" />
          </Field>
          <Switch checked={onlyMissing} label="فقط ترجمه‌نشده‌ها" id="only-missing"
            onChange={setOnlyMissing} />
          <Button size="sm" variant="soft" icon="restore"
            onClick={() => up({ i18n: { en: { ...DEFAULT_EN, ...en } } })}>
            <T>پرکردن خالی‌ها با ترجمهٔ پیش‌فرض</T>
          </Button>
        </div>
      </Card>

      <Card>
        <Table nowrapHead head={['کلید', 'فارسی', 'English']}
          empty={<Empty icon="check" title="چیزی برای ترجمه نمانده" />}>
          {filtered.map((k) => (
            <tr key={k.key}>
              <td className="en text-xs text-muted" style={{ maxWidth: 220 }}>{k.key}</td>
              <td className="text-sm" style={{ maxWidth: 320 }}>{k.fa}</td>
              <td style={{ minWidth: 260 }}>
                <Input ltr value={en[k.key] ?? ''} placeholder="English text"
                  aria-invalid={!en[k.key]?.trim() || undefined}
                  style={{ padding: '6px 9px' }}
                  onChange={(e) => setEn(k.key, e.target.value)} />
              </td>
            </tr>
          ))}
        </Table>
      </Card>
    </div>
  );
}
