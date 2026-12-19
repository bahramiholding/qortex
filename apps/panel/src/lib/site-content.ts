/* محتوای سایت معرفی — هیچ متنی هاردکد نیست (تصمیم ۳.۱۰).
   در دمو از localStorage می‌آمد؛ اینجا از API با ISR خوانده می‌شود و اگر
   API نبود، به همان کلید localStorage و سپس پیش‌فرض برمی‌گردد. */

export interface SiteLink { label: string; href: string }
export interface SiteItem { title: string; body: string; icon?: string; image?: string }
/* version/requiresReaccept فقط برای slug = terms معنا دارند و مرجع نسخهٔ قوانینِ ثبت‌نام و پذیرش دوباره‌اند
   (سرور: apps/api/app/services/terms_source.py). version خالی = اثرانگشت محتوا، یعنی هر تغییر متن نسخهٔ تازه است. */
export interface LegalPage {
  slug: 'terms' | 'privacy' | 'policy'; title: string; updatedAt?: string; sections: { title: string; body: string }[];
  version?: string; requiresReaccept?: boolean;
}
export interface FooterColumn { title: string; links: SiteLink[] }
/* نشان اعتماد و مجوز — مراجع ایرانی هر سه شکل را می‌دهند، پس هر سه
   پشتیبانی می‌شود. نشانِ بدون تصویر حذف نمی‌شود؛ جای‌نگهدار می‌گیرد تا
   مدیر ببیند کجا خالی مانده. */
export interface TrustBadge { name: string; img?: string; link?: string; code?: string }
export interface SiteStat { key: 'users' | 'licenses' | 'proposals' | 'orgs'; label: string; enabled: boolean }

/* ترجمهٔ انگلیسی محتوا.
   سایت دوزبانه است ولی تا امروز فقط *رابط* ترجمه می‌شد: با زدن EN،
   دکمه‌ها انگلیسی می‌شدند و متن‌ها فارسی می‌ماندند. محتوا در دیتابیس
   یک‌زبانه است، پس ترجمه هم باید همان‌جا نوشته شود — نه در کد.
   هر کلید نبود، فارسی سر جایش می‌ماند (بهتر از جای خالی). */
export interface SiteI18n {
  [path: string]: string;
}

export interface SiteContent {
  brand: {
    name: string; tagline: string; logo?: string; logoDark?: string;
    favicon?: string; logoHeight?: number;
    /** نام‌نوشت فوتر — اگر خالی باشد، نشانِ برنددار کد استفاده می‌شود */
    wordmark?: string; wordmarkHeight?: number;
  };
  hero: { eyebrow: string; title: string; body: string; primaryCta: SiteLink; secondaryCta: SiteLink; stats: { value: string; label: string }[] };
  /* navLabel: عنوان کوتاه برای نوار بالای صفحه.
     عنوانِ خودِ بخش می‌تواند بلند و توضیحی باشد، ولی همان متن در هدر
     نوار را پر می‌کند و بقیهٔ آیتم‌ها را بیرون می‌اندازد. */
  chapters: { title: string; sub: string; navLabel?: string; items: SiteItem[] };
  features: { title: string; sub: string; navLabel?: string; items: SiteItem[] };
  products: { title: string; sub: string; navLabel?: string; items: SiteItem[] };
  services: { title: string; sub: string; navLabel?: string; items: SiteItem[] };
  /* کاتالوگ، فیلم محصول و لیست پخشِ آموزش‌ها.

     دمو این بخش را داشت (`#catalog` در `demo/dist/qortex-website.html`)
     و سایت نداشت — یعنی طبق قانون ۳ پروژه، یک باگ بود نه یک تصمیم.
     فیلتر دسته و جست‌وجو هم از همان‌جا می‌آید: با ده ویدیو، فهرست خام
     غیرقابل‌استفاده می‌شود. */
  catalog: {
    title: string; sub: string; navLabel?: string;
    /** فیلم اصلی معرفی محصول */
    videoTitle?: string; videoNote?: string; videoUrl?: string;
    /** لیست پخش. `cat` کلید دسته است و برچسبش در `catLabels` می‌آید. */
    videos?: { title: string; duration?: string; url?: string; cat?: string }[];
    /** برچسب فارسی هر دسته — کلید نبود، خودِ کلید نشان داده می‌شود */
    catLabels?: Record<string, string>;
    /** مستندات دانلودی. `label` نام فایل است — عمداً `name` نیست،
        چون پیمایشگر ترجمه کلید `name` را رد می‌کند (برای «brand.name»)
        و آن‌وقت نام سندها در حالت انگلیسی فارسی می‌ماند. */
    files: { label: string; href: string }[];
  };
  about: { title: string; body: string; navLabel?: string };
  contact: {
    title: string; navLabel?: string; email: string; phone: string; address: string;
    /** تلفن همراه، جدا از تلفن ثابت */
    mobile?: string;
  };
  theme: {
    accent: string; accent2: string;
    /** پس‌زمینهٔ فضایی — ستاره و سحابی به‌جای گرادیان ساده */
    space?: boolean;
  };

  /* ── بخش‌هایی که در نسخهٔ قبل هاردکد بودند ── */
  calculator: { title: string; sub: string; viable: string; notViable: string; scenarios: { label: string; investBn: number; marginPct: number }[] };
  plansSection: {
    title: string; sub: string; navLabel?: string; ctaLabel: string; showLive: boolean;
    /** متن زیر دکمهٔ خرید — که خرید نیاز به حساب دارد */
    authNote?: string;
    /** برچسب‌های ستون‌های مشخصات پلن */
    labels?: { proposals: string; users: string; free: string; duration: string; popular: string };
  };
  statsSection: { title: string; sub: string; enabled: boolean; items: SiteStat[] };
  currencySection: { title: string; sub: string; enabled: boolean; codes: string[] };
  footer: {
    about: string;
    columns: FooterColumn[];
    copyright: string;
    social: SiteLink[];
    showLegalLinks: boolean;
    badges: TrustBadge[];
    badgesNote: string;
  };
  legal: LegalPage[];
  typography: {
    /** نام فونت — باید با @font-face بارگذاری‌شده بخواند */
    fontFamily: string;
    /** URL فونت آپلودی (woff2/ttf). خالی = فونت پیش‌فرض */
    fontUrl?: string;
    baseScale: number;
  };
  seo: { title: string; description: string; keywords: string };
  /** ترجمهٔ انگلیسی — کلید همان مسیر نقطه‌ای محتواست، مثل «hero.title» */
  i18n?: { en: SiteI18n };
}

/* ── ترجمهٔ پیش‌فرض انگلیسی ─────────────────────────────
   کلید = مسیر نقطه‌ای همان رشته در SiteContent. آرایه‌ها با اندیس:
   «features.items.0.title». مدیر می‌تواند هرکدام را در پنل عوض کند.

   چرا پیش‌فرض دارد و خالی نیست: تا امروز زدنِ EN فقط رابط را انگلیسی
   می‌کرد و همهٔ متن‌های سایت فارسی می‌ماند — یعنی حالت انگلیسی عملاً
   نصفه بود. */
export const DEFAULT_EN: SiteI18n = {
  'brand.tagline': 'Business plans and annual budgets, without the guesswork',

  'hero.eyebrow': 'Qortex Plus — business plans and annual budget',
  'hero.title': 'From scattered assumptions to a defensible plan',
  'hero.body': 'A 21-step wizard, an NPV/IRR/BEP engine and automatic validation, so every figure holds up when you put the plan in front of an investor or a bank.',
  'hero.primaryCta.label': 'Sign in',
  'hero.secondaryCta.label': 'See what it does',

  'chapters.title': 'How a plan comes together',
  'chapters.sub': 'Each chapter is one business decision',
  'chapters.navLabel': 'Journey',
  'chapters.items.0.title': 'Discovery and business model',
  'chapters.items.0.body': 'You start with the essentials and the business model canvas, so the logic is clear before any number appears.',
  'chapters.items.1.title': 'Technical, market and risk',
  'chapters.items.1.body': 'Technical study, capacity, competitors, SWOT and the BCG matrix, exactly what a reviewer looks for.',
  'chapters.items.2.title': 'Financials and output',
  'chapters.items.2.body': 'Fixed and working capital, a five-year statement, sensitivity analysis and an Excel export with no formulas to fix.',

  'features.title': 'What Qortex gives you',
  'features.sub': 'Tools people actually use',
  'features.navLabel': 'Features',
  'features.items.0.title': 'A calculation engine you can audit',
  'features.items.0.body': 'NPV, IRR, break-even, payback and return on investment, from a real split of fixed and variable cost rather than a guessed ratio.',
  'features.items.1.title': 'Validation before submission',
  'features.items.1.body': 'Configurable rules stop an incomplete plan and say exactly which step needs fixing.',
  'features.items.2.title': 'Approval workflow',
  'features.items.2.body': 'You design the review path: who approves, at which stage, with a single or multiple signatures.',
  'features.items.3.title': 'Precise access control',
  'features.items.3.body': 'Access is granted per user, not per role, so three project managers can each have a different level.',
  'features.items.4.title': 'Standard Excel output',
  'features.items.4.body': 'A 22-sheet right-to-left workbook with dropdowns and a guide sheet, matching the wizard structure.',
  'features.items.5.title': 'Real multi-tenancy',
  'features.items.5.body': 'Each organisation on its own subdomain, with independent branding and isolation at the browser boundary.',
  'features.items.6.title': 'Annual budget: sources and uses',
  'features.items.6.body': 'Revenue and cost drivers, a proposed service-charge rate, approval, monthly monitoring with alerts, year-end closing and multi-year comparison — and capex projects straight from a business plan.',

  'products.title': 'Editions',
  'products.sub': 'Sized to your organisation',
  'products.navLabel': 'Editions',
  'products.items.0.title': 'Cloud',
  'products.items.0.body': 'The fastest start, with no servers to maintain and updates applied for you.',
  'products.items.1.title': 'Dedicated subdomain',
  'products.items.1.body': 'Your address and your branding, on our infrastructure.',
  'products.items.2.title': 'On-premise',
  'products.items.2.body': 'For organisations whose data has to stay inside their own network.',

  'services.title': 'Services',
  'services.sub': 'Support alongside the tool',
  'services.navLabel': 'Services',
  'services.items.0.title': 'Team training',
  'services.items.0.body': 'A workshop on using the wizard and reading the financial output.',
  'services.items.1.title': 'Custom templates',
  'services.items.1.body': 'Sheets and validation rules adapted to your internal standard.',
  'services.items.2.title': 'Support',
  'services.items.2.body': 'Ticketing with a committed response time and a clear escalation path.',

  'about.title': 'About us',
  'about.navLabel': 'About',
  'about.body': 'We built Qortex for the moment you have to defend the numbers in your plan. Our focus is transparency: every indicator comes from data you entered, and you can trace it back.',

  'contact.title': 'Contact',
  'contact.navLabel': 'Contact',

  'calculator.title': 'The verdict on a plan, in three seconds',
  'calculator.sub': 'Pick a sample and see what the engine says',
  'calculator.viable': 'Viable',
  'calculator.notViable': 'Not viable',
  'calculator.scenarios.0.label': 'Small workshop',
  'calculator.scenarios.1.label': 'Mid-size unit',
  'calculator.scenarios.2.label': 'Industrial complex',

  'plansSection.title': 'Plans and subscriptions',
  'plansSection.sub': 'The same plans defined in the panel, updated here the moment they change',
  'plansSection.navLabel': 'Plans',
  'plansSection.ctaLabel': 'Subscribe',
  'plansSection.authNote': 'You need to sign in or create an account to subscribe.',
  'plansSection.labels.proposals': 'Plan limit',
  'plansSection.labels.users': 'User limit',
  'plansSection.labels.free': 'Free plans',
  'plansSection.labels.duration': 'Valid for',
  'plansSection.labels.popular': 'Most popular',

  'statsSection.title': 'Qortex at a glance',
  'statsSection.sub': 'Live figures from the platform',
  'statsSection.items.0.label': 'organisations',
  'statsSection.items.1.label': 'users',
  'statsSection.items.2.label': 'active licences',
  'statsSection.items.3.label': 'plans written',

  'currencySection.title': 'Currency and gold rates',
  'currencySection.sub': 'Updated automatically',

  'hero.stats.0.value': '21',
  'hero.stats.1.value': '22',
  'hero.stats.2.value': '5',
  'hero.stats.0.label': 'structured steps',
  'hero.stats.1.label': 'standard Excel sheets',
  'hero.stats.2.label': 'key financial metrics',

  'catalog.title': 'Catalogue, product film and tutorials',
  'catalog.sub': 'See the product before you decide — the product film, video tutorials and documentation',
  'catalog.navLabel': 'Video & tutorials',
  'catalog.videoTitle': 'Qortex product film',
  'catalog.videoNote': 'Set the video URL from the site management panel',
  'catalog.catLabels.all': 'All',
  'catalog.catLabels.start': 'Getting started',
  'catalog.catLabels.wizard': 'Wizard',
  'catalog.catLabels.finance': 'Finance & Excel',
  'catalog.catLabels.admin': 'Administration',
  'catalog.catLabels.other': 'Other',
  'catalog.videos.0.title': 'Build your first proposal in 10 minutes',
  'catalog.videos.1.title': 'Filling the financial assumptions',
  'catalog.videos.2.title': 'Uploading the Excel template',
  'catalog.videos.3.title': 'Building a review pipeline',
  'catalog.videos.4.title': 'Reading the economic indicators',
  'catalog.videos.5.title': 'Comparing several proposals side by side',
  /* مدت‌ها در انگلیسی همان‌اند — ولی کلیدشان لازم است، وگرنه آزمون
     «همهٔ متن‌های پیش‌فرض ترجمه دارند» درست می‌گوید که جا مانده‌اند. */
  'catalog.videos.0.duration': '10:24',
  'catalog.videos.1.duration': '07:12',
  'catalog.videos.2.duration': '05:40',
  'catalog.videos.3.duration': '08:55',
  'catalog.videos.4.duration': '12:03',
  'catalog.videos.5.duration': '06:31',
  'catalog.files.0.label': 'Full product catalogue — PDF',
  'catalog.files.1.label': 'Enterprise edition guide — PDF',
  'catalog.files.2.label': 'Sample feasibility study — PDF',
  'catalog.files.3.label': '22-sheet Excel template — XLSX',

  'legal.0.title': 'Terms of service',
  'legal.1.title': 'Privacy',
  'legal.2.title': 'Acceptable use',

  'seo.title': 'Qortex — feasibility and business planning platform',
  'seo.description': 'A 21-step wizard, an NPV/IRR/BEP engine and a standard Excel export.',

  'legal.0.sections.0.title': 'Acceptance of terms',
  'legal.0.sections.0.body': 'By creating an account or using the platform you accept these terms. If you disagree with any part of them, please do not use the platform.',
  'legal.0.sections.1.title': 'Your account',
  'legal.0.sections.1.body': 'Keeping your password confidential and everything done through your account are your own responsibility. Tell us immediately if you notice unauthorised access.',
  'legal.0.sections.2.title': 'Licences and quotas',
  'legal.0.sections.2.body': 'Each licence carries a set limit of plans, users and features. Consumed quota is not refundable, except where the fault is a technical failure on our side.',
  'legal.0.sections.3.title': 'Limitation of liability',
  'legal.0.sections.3.body': 'The output of the calculation engine is a decision-support tool, not investment advice. Business decisions taken on the basis of that output remain the user\u2019s responsibility.',

  'legal.1.sections.0.title': 'What we collect',
  'legal.1.sections.0.body': 'Account details (name, email, mobile), the content of the plans you enter, and the technical data needed for security, such as sign-in times.',
  'legal.1.sections.1.title': 'The content of your plans',
  'legal.1.sections.1.body': 'The content of your plans belongs to you. We do not use it to train models and we do not share it with third parties. Engineering access is limited to resolving issues you have reported, and is recorded in the audit log.',
  'legal.1.sections.2.title': 'Retention and deletion',
  'legal.1.sections.2.body': 'A deleted plan first goes to the trash and is permanently removed after the retention period your organisation has set. To delete an account entirely, send us a request.',
  'legal.1.sections.3.title': 'Cookies',
  'legal.1.sections.3.body': 'Only the cookies required to keep your session are used. We have no advertising cookies.',

  'legal.2.sections.0.title': 'Permitted use',
  'legal.2.sections.0.body': 'The platform is for writing feasibility and business plans. Using it for unlawful activity, unsolicited bulk messaging, or attempts to reach another organisation\u2019s data is prohibited.',
  'legal.2.sections.1.title': 'Service level',
  'legal.2.sections.1.body': 'We aim to keep the platform reliably available. Planned maintenance windows are announced in advance.',
  'legal.2.sections.2.title': 'Backups',
  'legal.2.sections.2.body': 'We take regular backups, but keeping a local copy of business-critical data remains your organisation\u2019s responsibility.',

  'footer.about': 'Qortex is a tool for writing and validating feasibility and business plans, built around transparent calculation.',
  'footer.copyright': 'All rights to this website belong to Qortex.',
  'footer.badgesNote': 'Verify each badge by clicking it and checking on the issuing authority own site.',
  'footer.columns.0.title': 'Product',
  'footer.columns.0.links.0.label': 'Features',
  'footer.columns.0.links.1.label': 'Plans',
  'footer.columns.0.links.2.label': 'Sign in',
  'footer.columns.1.title': 'Support',
  'footer.columns.1.links.0.label': 'Contact us',
  'footer.columns.1.links.1.label': 'Help',
  'footer.columns.2.title': 'Legal',
  'footer.columns.2.links.0.label': 'Terms of service',
  'footer.columns.2.links.1.label': 'Privacy',
  'footer.columns.2.links.2.label': 'Acceptable use',
};

export const SITE_STORAGE_KEY = 'qortex_site_v1';

export const DEFAULT_SITE: SiteContent = {
  /* لوگوی واقعی برند در `public/icons/` است و پیش‌فرض همان است — نه
     نشانِ کدنویسی‌شده. آن نشان فقط وقتی می‌آید که مدیر لوگو را عمداً
     پاک کرده باشد، تا سایت هرگز بی‌لوگو نماند. */
  brand: {
    name: 'Qortex Plus', tagline: 'طرح تجاری و بودجهٔ سالانه، بدون حدس‌وگمان',
    logo: '/icons/logo-h96.png', logoHeight: 34,
    wordmark: '/icons/logo-full.png', wordmarkHeight: 42,
    favicon: '/icons/icon-192.png',
  },
  hero: {
    eyebrow: 'کورتکس پلاس — طرح تجاری و بودجهٔ سالانه',
    title: 'از فرضیات پراکنده تا یک طرح قابل دفاع',
    body: 'ویزارد ۲۱ مرحله‌ای، موتور محاسباتی NPV/IRR/BEP و اعتبارسنجی خودکار — تا وقتی طرح را جلوی سرمایه‌گذار یا بانک می‌گذارید، هر عدد پشتوانه داشته باشد.',
    primaryCta: { label: 'ورود به سامانه', href: '/login' },
    secondaryCta: { label: 'مشاهدهٔ امکانات', href: '#features' },
    stats: [
      { value: '۲۱', label: 'مرحلهٔ ساختاریافته' },
      { value: '۲۲', label: 'شیت اکسل استاندارد' },
      { value: '۵', label: 'شاخص مالی کلیدی' },
    ],
  },
  chapters: {
    title: 'مسیر تدوین طرح', sub: 'هر فصل، یک تصمیم کسب‌وکاری', navLabel: 'مسیر',
    items: [
      { title: 'شناخت و مدل کسب‌وکار', body: 'از مشخصات کلی و بوم مدل کسب‌وکار شروع می‌کنید تا پیش از عدد، منطق طرح روشن باشد.', icon: 'building2' },
      { title: 'فنی، بازار و ریسک', body: 'مطالعهٔ فنی، ظرفیت، رقبا، SWOT و ماتریس BCG — همان چیزی که ارزیاب دنبالش می‌گردد.', icon: 'trend' },
      { title: 'مالی و خروجی', body: 'سرمایهٔ ثابت و در گردش، صورت مالی پنج‌ساله، تحلیل حساسیت و خروجی اکسل بدون فرمول.', icon: 'currency' },
    ],
  },
  features: {
    /* عنوان قبلی «چه چیزی Qortex را متفاوت می‌کند» بود؛ در نوار بالای
       صفحه آن‌قدر پهن می‌شد که بقیهٔ آیتم‌ها جا نمی‌شدند. */
    title: 'ویژگی‌های Qortex', sub: 'ابزارهایی که واقعاً استفاده می‌شوند', navLabel: 'ویژگی‌ها',
    items: [
      { title: 'موتور محاسباتی شفاف', body: 'NPV، IRR، نقطهٔ سربه‌سر، دورهٔ برگشت و نرخ بازدهی — با تفکیک واقعی هزینهٔ ثابت و متغیر، نه ضریب حدسی.', icon: 'gauge' },
      { title: 'اعتبارسنجی پیش از ارسال', body: 'قوانین قابل تنظیم جلوی ثبت طرح ناقص را می‌گیرند و دقیقاً می‌گویند کدام مرحله باید اصلاح شود.', icon: 'check' },
      { title: 'گردش‌کار تأیید', body: 'مسیر بررسی را خودتان می‌سازید: چه کسی، در چه مرحله‌ای، با تأیید تکی یا چندامضایی.', icon: 'workflow' },
      { title: 'دسترسی دقیق', body: 'دسترسی روی کاربر اعطا می‌شود نه نقش — سه مدیر پروژه می‌توانند سه سطح دسترسی متفاوت داشته باشند.', icon: 'lock' },
      { title: 'خروجی اکسل استاندارد', body: 'قالب ۲۲ شیتی راست‌چین با فهرست کشویی و شیت راهنما، هم‌راستا با ساختار ویزارد.', icon: 'file' },
      { title: 'چنداجاره‌ای واقعی', body: 'هر سازمان روی ساب‌دامنهٔ خودش، با برندینگ مستقل و ایزولاسیون در مرز مرورگر.', icon: 'building' },
      { title: 'بودجهٔ سالانهٔ منابع و مصارف', body: 'محرک‌های درآمد و هزینه، نرخ پیشنهادی حق شارژ، تصویب، پایش ماهانه با هشدار، تفریغ و مقایسهٔ چندساله — و پروژهٔ عمرانی مستقیم از طرح تجاری.', icon: 'wallet' },
    ],
  },
  products: {
    title: 'محصولات', sub: 'متناسب با اندازهٔ سازمان', navLabel: 'محصولات',
    items: [
      { title: 'نسخهٔ ابری', body: 'سریع‌ترین شروع؛ بدون نگهداری سرور، با به‌روزرسانی خودکار.', icon: 'globe' },
      { title: 'ساب‌دامنهٔ اختصاصی', body: 'نشانی و برندینگ خودتان، روی زیرساخت ما.', icon: 'link' },
      { title: 'استقرار داخلی', body: 'برای سازمان‌هایی که داده باید داخل شبکهٔ خودشان بماند.', icon: 'shield' },
    ],
  },
  services: {
    title: 'خدمات', sub: 'کنار ابزار، همراهی', navLabel: 'خدمات',
    items: [
      { title: 'آموزش تیم', body: 'کارگاه کار با ویزارد و تفسیر خروجی مالی.', icon: 'users' },
      { title: 'قالب اختصاصی', body: 'تطبیق شیت‌ها و قوانین اعتبارسنجی با استاندارد داخلی سازمان شما.', icon: 'layers' },
      { title: 'پشتیبانی', body: 'تیکت با تعهد زمان پاسخ و مسیر ارجاع مشخص.', icon: 'message' },
    ],
  },
  /* محتوای پیش‌فرض کاتالوگ — همان فهرستی که دمو داشت.
     `url` خالی یعنی «به‌زودی»: کارت دیده می‌شود ولی پخش نمی‌شود، تا
     مدیر بداند کجا باید نشانی ویدیو بگذارد. */
  catalog: {
    title: 'کاتالوگ، فیلم محصول و آموزش‌ها',
    sub: 'پیش از تصمیم، محصول را ببینید — فیلم معرفی، آموزش‌های ویدیویی و مستندات',
    navLabel: 'ویدیو و آموزش',
    videoTitle: 'فیلم معرفی کورتکس',
    videoNote: 'نشانی ویدیو را از پنل «مدیریت سایت» وارد کنید',
    videoUrl: '',
    catLabels: {
      all: 'همه', start: 'شروع کار', wizard: 'ویزارد',
      finance: 'مالی و اکسل', admin: 'مدیریت', other: 'سایر',
    },
    videos: [
      { title: 'ساخت اولین طرح در ۱۰ دقیقه', duration: '10:24', url: '', cat: 'start' },
      { title: 'پر کردن فرضیات مالی', duration: '07:12', url: '', cat: 'wizard' },
      { title: 'بارگذاری قالب اکسل', duration: '05:40', url: '', cat: 'finance' },
      { title: 'ساخت خط نظارت و تأیید', duration: '08:55', url: '', cat: 'admin' },
      { title: 'خواندن شاخص‌های اقتصادی', duration: '12:03', url: '', cat: 'other' },
      { title: 'مقایسهٔ چند طرح کنار هم', duration: '06:31', url: '', cat: 'start' },
    ],
    files: [
      { label: 'کاتالوگ کامل محصول — PDF', href: '' },
      { label: 'راهنمای نسخهٔ سازمانی — PDF', href: '' },
      { label: 'نمونه طرح توجیهی — PDF', href: '' },
      { label: 'قالب اکسل ۲۲ شیتی — XLSX', href: '' },
    ],
  },
  about: {
    title: 'دربارهٔ ما',
    body: 'Qortex را برای همان لحظه‌ای ساختیم که باید از عددهای طرح دفاع کنید. تمرکز ما روی شفافیت محاسبه است: هر شاخص از داده‌ای می‌آید که خودتان وارد کرده‌اید و می‌توانید ردش را بگیرید.',
    navLabel: 'دربارهٔ ما',
  },
  contact: { title: 'تماس', navLabel: 'تماس', email: 'info@qortex.ir', phone: '', mobile: '', address: '' },
  /* رنگ برند از خودِ لوگو می‌آید: آبیِ عمیق تا فیروزه‌ای.
     پیش‌تر طلایی بود و کنار لوگوی آبی ناهماهنگ می‌شد — دکمه‌ها،
     ستاره‌ها و سحابی همه طلایی بودند و نشان برند آبی. */
  theme: { accent: '1E6BFF', accent2: '22C8FF', space: true },

  calculator: {
    title: 'حکم اقتصادی طرح، در سه ثانیه',
    sub: 'یک نمونه را انتخاب کنید و ببینید موتور محاسباتی چه می‌گوید',
    viable: 'توجیه‌پذیر',
    notViable: 'توجیه‌ناپذیر',
    scenarios: [
      { label: 'کارگاه کوچک', investBn: 18, marginPct: 22 },
      { label: 'واحد متوسط', investBn: 45, marginPct: 34 },
      { label: 'مجتمع صنعتی', investBn: 110, marginPct: 29 },
    ],
  },
  plansSection: {
    title: 'پلن‌ها و اشتراک', sub: 'همان پلن‌هایی که در پنل تعریف شده‌اند — با هر تغییر، همین‌جا به‌روز می‌شود',
    navLabel: 'پلن‌ها', ctaLabel: 'خرید اشتراک', showLive: true,
    authNote: 'برای خرید باید وارد حساب شوید یا ثبت‌نام کنید.',
    labels: { proposals: 'سقف طرح', users: 'سقف کاربر', free: 'طرح رایگان', duration: 'مدت اعتبار', popular: 'پیشنهاد ویژه' },
  },
  statsSection: {
    title: 'Qortex در یک نگاه', sub: 'ارقام زنده از سامانه', enabled: true,
    items: [
      { key: 'orgs', label: 'سازمان', enabled: true },
      { key: 'users', label: 'کاربر', enabled: true },
      { key: 'licenses', label: 'لایسنس فعال', enabled: true },
      { key: 'proposals', label: 'طرح تدوین‌شده', enabled: true },
    ],
  },
  currencySection: { title: 'نرخ ارز و طلا', sub: 'به‌روزرسانی خودکار', enabled: true, codes: ['USD', 'EUR', 'AED', 'GOLD18', 'SEKE'] },
  footer: {
    about: 'Qortex ابزار تدوین و اعتبارسنجی طرح توجیهی و تجاری است — با تمرکز بر شفافیت محاسبه.',
    columns: [
      { title: 'محصول', links: [{ label: 'امکانات', href: '#features' }, { label: 'پلن‌ها', href: '#plans' }, { label: 'ورود', href: '/login' }] },
      { title: 'پشتیبانی', links: [{ label: 'تماس با ما', href: '#contact' }, { label: 'راهنما', href: '#faq' }] },
      { title: 'قانونی', links: [{ label: 'قوانین و مقررات', href: '/legal/terms' }, { label: 'حریم خصوصی', href: '/legal/privacy' }, { label: 'خط‌مشی', href: '/legal/policy' }] },
    ],
    copyright: 'کلیهٔ حقوق مادی و معنوی این وب‌سایت متعلق به Qortex است.',
    social: [],
    /* پیش‌فرض خاموش: ستون «قانونی» در همین فوتر همان سه لینک را دارد و
       تکرارشان زیر نشان‌ها، فقط شلوغی بود. */
    showLegalLinks: false,
    badges: [
      { name: 'نماد اعتماد الکترونیکی', img: '', link: '', code: '' },
      { name: 'مجوز ساماندهی', img: '', link: '', code: '' },
      { name: 'پروانهٔ کسب‌وکار', img: '', link: '', code: '' },
    ],
    badgesNote: 'اعتبار هر نشان را با کلیک روی آن، در سایت مرجع صادرکننده بررسی کنید.',
  },
  legal: [
    {
      slug: 'terms', title: 'قوانین و مقررات',
      sections: [
        { title: 'پذیرش شرایط', body: 'با ایجاد حساب کاربری یا استفاده از سامانه، شما این شرایط را می‌پذیرید. اگر با بخشی از آن موافق نیستید، از سامانه استفاده نکنید.' },
        { title: 'حساب کاربری', body: 'مسئولیت حفظ محرمانگی رمز عبور و همهٔ فعالیت‌های انجام‌شده با حساب شما، بر عهدهٔ خودتان است. در صورت مشاهدهٔ دسترسی غیرمجاز، فوراً اطلاع دهید.' },
        { title: 'لایسنس و سهمیه', body: 'هر لایسنس سقف مشخصی از طرح، کاربر و ویژگی دارد. سهمیهٔ مصرف‌شده بازگشت‌پذیر نیست، مگر در موارد نقص فنی از سمت ما.' },
        { title: 'محدودیت مسئولیت', body: 'خروجی محاسباتی سامانه ابزار کمکی تصمیم‌گیری است، نه مشاورهٔ سرمایه‌گذاری. مسئولیت تصمیم‌های تجاری بر پایهٔ این خروجی‌ها با کاربر است.' },
      ],
    },
    {
      slug: 'privacy', title: 'حریم خصوصی',
      sections: [
        { title: 'چه داده‌ای جمع می‌کنیم', body: 'اطلاعات حساب (نام، ایمیل، موبایل)، محتوای طرح‌هایی که وارد می‌کنید، و داده‌های فنی لازم برای امنیت مانند زمان ورود.' },
        { title: 'محتوای طرح‌های شما', body: 'محتوای طرح‌ها متعلق به شماست. ما از آن برای آموزش مدل یا اشتراک با اشخاص ثالث استفاده نمی‌کنیم. دسترسی تیم فنی فقط در حد رفع اشکالِ گزارش‌شده و با ثبت در لاگ حسابرسی است.' },
        { title: 'نگهداری و حذف', body: 'با حذف طرح، ابتدا به سطل‌زباله می‌رود و پس از دورهٔ نگهداری تعیین‌شدهٔ سازمان، حذف قطعی می‌شود. برای حذف کامل حساب، درخواست بدهید.' },
        { title: 'کوکی', body: 'فقط کوکی‌های ضروری برای نگه‌داشتن نشست استفاده می‌شود. کوکی تبلیغاتی نداریم.' },
      ],
    },
    {
      slug: 'policy', title: 'خط‌مشی استفاده',
      sections: [
        { title: 'استفادهٔ مجاز', body: 'سامانه برای تدوین طرح توجیهی و تجاری است. استفاده برای فعالیت‌های غیرقانونی، ارسال انبوه ناخواسته یا تلاش برای دسترسی به دادهٔ سازمان‌های دیگر ممنوع است.' },
        { title: 'سطح خدمت', body: 'هدف ما در دسترس بودن پایدار سامانه است. زمان‌بندی به‌روزرسانی‌های برنامه‌ریزی‌شده از قبل اطلاع‌رسانی می‌شود.' },
        { title: 'پشتیبان‌گیری', body: 'پشتیبان‌گیری منظم انجام می‌شود، ولی مسئولیت نگهداری نسخهٔ محلی از داده‌های حیاتی همچنان با سازمان شماست.' },
      ],
    },
  ],
  typography: { fontFamily: 'Vazirmatn', fontUrl: '', baseScale: 1 },
  i18n: { en: DEFAULT_EN },
  seo: {
    title: 'کورتکس پلاس — طرح تجاری و بودجهٔ سالانه',
    description: 'ویزارد ۲۱ مرحله‌ای، موتور محاسباتی NPV/IRR/BEP و خروجی اکسل استاندارد.',
    keywords: 'طرح توجیهی، طرح تجاری، امکان‌سنجی، NPV، IRR، بودجهٔ سالانه، منابع و مصارف، تفریغ بودجه',
  },
};

export function mergeSite(partial: Partial<SiteContent> | null | undefined): SiteContent {
  if (!partial) return DEFAULT_SITE;
  return {
    ...DEFAULT_SITE, ...partial,
    brand: { ...DEFAULT_SITE.brand, ...partial.brand },
    /* ترجمه‌ها ادغام می‌شوند نه جایگزین: اگر مدیر فقط چند کلید را
       ترجمه کرده، بقیه نباید ناپدید شوند. */
    i18n: { en: { ...DEFAULT_EN, ...(partial.i18n?.en ?? {}) } },
    hero: { ...DEFAULT_SITE.hero, ...partial.hero },
    chapters: { ...DEFAULT_SITE.chapters, ...partial.chapters },
    features: { ...DEFAULT_SITE.features, ...partial.features },
    products: { ...DEFAULT_SITE.products, ...partial.products },
    services: { ...DEFAULT_SITE.services, ...partial.services },
    catalog: { ...DEFAULT_SITE.catalog, ...partial.catalog },
    about: { ...DEFAULT_SITE.about, ...partial.about },
    contact: { ...DEFAULT_SITE.contact, ...partial.contact },
    theme: { ...DEFAULT_SITE.theme, ...partial.theme },
    calculator: { ...DEFAULT_SITE.calculator, ...partial.calculator },
    plansSection: { ...DEFAULT_SITE.plansSection, ...partial.plansSection },
    statsSection: { ...DEFAULT_SITE.statsSection, ...partial.statsSection },
    currencySection: { ...DEFAULT_SITE.currencySection, ...partial.currencySection },
    footer: { ...DEFAULT_SITE.footer, ...partial.footer },
    legal: partial.legal?.length ? partial.legal : DEFAULT_SITE.legal,
    typography: { ...DEFAULT_SITE.typography, ...partial.typography },
    seo: { ...DEFAULT_SITE.seo, ...partial.seo },
  };
}

/** پاسخ GET /site/content پوشش‌دار است: { content, version, updated_at }. پیش‌تر کل پوشش به‌جای content به
    mergeSite داده می‌شد: سایت همیشه محتوای پیش‌فرض را نشان می‌داد، پنل هم محتوای ذخیره‌شده را نمی‌دید و هنگام
    ذخیره، همان محتوای قبلی سرور (کلید content درون پوشش) دوباره ذخیره می‌شد — یعنی هیچ تغییری اعمال نمی‌شد. */
export function unwrapSite(raw: unknown): Partial<SiteContent> | null {
  if (!raw || typeof raw !== 'object') return null;
  const r = raw as Record<string, unknown>;
  if (r.content && typeof r.content === 'object' && ('version' in r || 'updated_at' in r)) {
    return r.content as Partial<SiteContent>;
  }
  return r as Partial<SiteContent>;
}

/** سمت سرور: از API با ISR. اگر API نبود، پیش‌فرض — سایت هرگز خالی نمی‌ماند. */
export async function fetchSiteContent(): Promise<SiteContent> {
  const { serverApiBase } = await import('./server-api');
  const base = serverApiBase();
  if (!base || process.env.NEXT_PUBLIC_DATA_MODE === 'mock') return DEFAULT_SITE;
  try {
    /* برچسب لازم است تا ذخیره در پنل بتواند همین کش را فوراً باطل کند
       (`/api/revalidate-site`). بدون برچسب، سقفِ ۳۰۰ ثانیه بالاتر از
       `revalidate = 60` خودِ صفحه بود و تغییر محتوا تا پنج دقیقه
       دیده نمی‌شد. */
    const res = await fetch(`${base}/site/content`, {
      next: { revalidate: Number(process.env.SITE_CONTENT_REVALIDATE ?? 300), tags: ['site-content'] },
    });
    if (!res.ok) return DEFAULT_SITE;
    return mergeSite(unwrapSite(await res.json()));
  } catch {
    return DEFAULT_SITE;
  }
}
