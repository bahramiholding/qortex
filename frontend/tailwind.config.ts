import type { Config } from 'tailwindcss';

/* توکن‌ها عمداً به‌صورت متغیر CSS تعریف شده‌اند (نه مقدار ثابت) چون
   کاربر می‌تواند رنگ/فونت را در «تنظیمات من» عوض کند و باید بدون
   ری‌بیلد اعمال شود. الگوی rgb(var(--x) / <alpha-value>) اجازهٔ
   استفاده از opacity توکار Tailwind را هم می‌دهد. */
const c = (v: string) => `rgb(var(${v}) / <alpha-value>)`;

export default {
  content: ['./src/**/*.{ts,tsx,mdx}'],
  /* کلاس‌هایی که با الگو ساخته می‌شوند (`badge-${tone}` در کیت UI) در متن منبع کامل نیستند و
     Tailwind آن‌ها را از @layer components حذف می‌کرد — رنگ همهٔ نشان‌ها خاکستری می‌شد. */
  safelist: [{ pattern: /^badge-(success|danger|warning|accent|dot)$/ }],
  darkMode: ['class', '[data-theme="dark"]'],
  theme: {
    extend: {
      colors: {
        navy: c('--navy'), 'navy-2': c('--navy-2'),
        gold: c('--gold'), 'gold-2': c('--gold-2'),
        accent: c('--accent'), 'accent-2': c('--accent-2'),
        primary: c('--primary'), 'primary-2': c('--primary-2'),
        success: c('--success'), danger: c('--danger'), warning: c('--warning'),
        'bg-0': c('--bg-0'), 'bg-1': c('--bg-1'),
        'text-0': c('--text-0'), 'text-1': c('--text-1'), 'text-2': c('--text-2'),
        line: c('--line'),
      },
      fontFamily: { sans: ['Vazirmatn', 'Tahoma', 'system-ui', 'sans-serif'] },
      fontSize: {
        xs: 'var(--fs-xs)', sm: 'var(--fs-sm)', base: 'var(--fs-body)',
        md: 'var(--fs-md)', lg: 'var(--fs-lg)', xl: 'var(--fs-xl)',
        '2xl': 'var(--fs-2xl)', num: 'var(--fs-num)', 'num-sm': 'var(--fs-num-sm)',
      },
      borderRadius: { sm: 'var(--radius-sm)', md: 'var(--radius-md)', lg: 'var(--radius-lg)' },
      spacing: { 1: 'var(--sp-1)', 2: 'var(--sp-2)', 3: 'var(--sp-3)', 4: 'var(--sp-4)', 5: 'var(--sp-5)', 6: 'var(--sp-6)', 8: 'var(--sp-8)' },
      keyframes: {
        in: { from: { opacity: '0', transform: 'translateY(8px)' }, to: { opacity: '1', transform: 'none' } },
      },
      /* v8.3.3: کلید «shimmer» حذف شد — هیچ‌جا animate-shimmer به‌کار نرفته بود و هم‌نامِ keyframes در globals.css بود؛
         اگر تولید شود (Tailwind 4 همیشه تولیدش می‌کند) اسکلت‌های «در حال بارگذاری» به‌جای درخشش، به‌پهلو سُر می‌خوردند. */
      animation: { in: 'in .28s cubic-bezier(.22,1,.36,1) both' },
    },
  },
  plugins: [],
} satisfies Config;
