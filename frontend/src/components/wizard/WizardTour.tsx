'use client';
/* تور راهنمای ویزارد — «این آیکون چه کار می‌کند؟»

   چرا لازم شد: نوار ابزار ویزارد شش دکمهٔ آیکونی دارد و نوار مراحل
   ۲۱ دکمه با سه رنگ متفاوت. هیچ‌کدام جایی توضیح داده نشده بودند، پس
   کاربر یا امتحانشان می‌کرد یا اصلاً نمی‌دید که هستند. مالک گزارش داد
   معنی آیکون‌ها و مراحل معلوم نیست.

   چرا مودالِ توضیحی و نه تورِ نقطه‌به‌نقطه روی خودِ عناصر: تور شناور
   باید موقعیت عنصر را حساب کند، و نوار مراحل افقی اسکرول می‌خورد و
   در موبایل جای دکمه‌ها عوض می‌شود — یعنی حباب روی جای خالی می‌نشیند.
   این نسخه همیشه درست است و با صفحه‌کلید هم کار می‌کند.

   یک بار خودکار باز می‌شود (اولین ورود به ویزارد) و بعد فقط با دکمهٔ
   «راهنما». تصمیمِ «دیدم» در localStorage می‌ماند؛ اگر مرورگر اجازه
   ندهد، تور فقط دستی باز می‌شود — نه اینکه هر بار بپرد جلوی کاربر. */
import { useEffect, useState } from 'react';
import { Button, Icon, Modal, Note } from '@/components/ui';
import { T } from '@/components/ui/T';
import { useT } from '@/lib/i18n';
import { toFaDigits } from '@/lib/format';

const SEEN_KEY = 'qortex_wizard_tour_v1';

/** دکمه‌های نوار ابزار — همان ترتیب و همان آیکونی که در سربرگ هست */
const TOOLBAR: { icon: string; title: string; body: string }[] = [
  { icon: 'save', title: 'ذخیرهٔ موقت',
    body: 'همین حالا پیش‌نویس را ذخیره می‌کند. ذخیرهٔ خودکار هم هر لحظه کار می‌کند، ولی این دکمه بازخورد فوری می‌دهد تا مطمئن شوید چیزی از دست نرفته.' },
  { icon: 'list', title: 'مراحل',
    body: 'فهرست کامل ۲۱ مرحله با میزان تکمیل هرکدام. برای پریدن به یک مرحلهٔ دور، سریع‌ترین راه همین است.' },
  { icon: 'upload', title: 'ورود از فایل',
    body: 'داده‌های یک فایل CSV یا اکسل را روی همین پیش‌نویس می‌نشاند. ستون‌ها باید همان ستون‌های خروجی خودِ سامانه باشند.' },
  { icon: 'download', title: 'خروجی',
    body: 'پیش‌نویس فعلی را به‌صورت فایل می‌گیرد — برای پر کردن آفلاین یا بایگانی.' },
];

/** رنگ‌های نوار مراحل */
const STEP_COLORS: { tone: string; title: string; body: string }[] = [
  { tone: 'accent', title: 'مرحلهٔ فعلی',
    body: 'دکمهٔ طلایی همان مرحله‌ای است که الان بازش کرده‌اید.' },
  { tone: 'success', title: 'مرحلهٔ کامل',
    body: 'حاشیهٔ سبز و تیک یعنی همهٔ فیلدهای آن مرحله پر شده‌اند.' },
  { tone: 'default', title: 'مرحلهٔ ناتمام',
    body: 'دکمهٔ ساده یعنی هنوز جای خالی دارد. لازم نیست ترتیبی پر کنید — هر وقت خواستید برگردید.' },
];

export function WizardTour({ open, onClose }: { open: boolean; onClose: () => void }) {
  const t = useT();
  return (
    <Modal open={open} onClose={onClose} title="راهنمای ویزارد" wide
      footer={<Button variant="primary" icon="check" onClick={onClose}><T>متوجه شدم</T></Button>}>
      <div className="grid gap-3">
        <Note tone="info">
          <T>این طرح در ۲۱ مرحله ساخته می‌شود. لازم نیست یک‌جا تمامش کنید — هر تغییر خودکار ذخیره می‌شود و دفعهٔ بعد از همان‌جا ادامه می‌دهید.</T>
        </Note>

        <section>
          <h4 className="font-bold text-sm mb-2">
            <T>دکمه‌های بالای صفحه</T>
          </h4>
          <ul className="grid gap-2" style={{ listStyle: 'none', padding: 0, margin: 0 }}>
            {TOOLBAR.map((item) => (
              <li key={item.icon} className="glass-sm p-2 flex gap-2">
                <span className="grid place-items-center shrink-0"
                  style={{ width: 30, height: 30, borderRadius: 8, background: 'rgb(var(--accent) / .14)', color: 'rgb(var(--accent-2))' }}>
                  <Icon name={item.icon} size={16} />
                </span>
                <div className="min-w-0">
                  <div className="font-semibold text-sm">{t(item.title)}</div>
                  <p className="text-xs text-muted">{t(item.body)}</p>
                </div>
              </li>
            ))}
          </ul>
        </section>

        <section>
          <h4 className="font-bold text-sm mb-2"><T>نوار مراحل</T></h4>
          <ul className="grid gap-2" style={{ listStyle: 'none', padding: 0, margin: 0 }}>
            {STEP_COLORS.map((s) => (
              <li key={s.tone} className="glass-sm p-2 flex gap-2 items-start">
                <span className="btn btn-sm shrink-0" style={
                  s.tone === 'accent' ? { background: 'rgb(var(--accent))', color: '#101010', borderColor: 'transparent' }
                    : s.tone === 'success' ? { borderColor: 'rgb(var(--success) / .4)', color: 'rgb(var(--success))' }
                      : undefined
                }>
                  <Icon name={s.tone === 'success' ? 'check' : 'file'} size={13} />
                  <span className="num">{toFaDigits(s.tone === 'accent' ? 3 : s.tone === 'success' ? 2 : 4)}</span>
                </span>
                <div className="min-w-0">
                  <div className="font-semibold text-sm">{t(s.title)}</div>
                  <p className="text-xs text-muted">{t(s.body)}</p>
                </div>
              </li>
            ))}
          </ul>
        </section>

        <section>
          <h4 className="font-bold text-sm mb-2"><T>نشانه‌های کنار فیلدها</T></h4>
          <ul className="grid gap-2" style={{ listStyle: 'none', padding: 0, margin: 0 }}>
            <li className="glass-sm p-2 flex gap-2 items-start">
              <span className="text-muted shrink-0" style={{ marginBlockStart: 2 }}><Icon name="info" size={16} /></span>
              <div className="min-w-0">
                <div className="font-semibold text-sm"><T>راهنمای عنوان</T></div>
                <p className="text-xs text-muted">
                  <T>هرجا کنار یک عنوان این نشان بود، یعنی توضیحی دارد — مثلاً اینکه «واحد» چه چیزی است یا مبلغ را به ریال بنویسید یا به میلیون ریال. با موس یا کلیک بازش کنید.</T>
                </p>
              </div>
            </li>
            <li className="glass-sm p-2 flex gap-2 items-start">
              <span className="shrink-0" style={{ color: 'rgb(var(--danger))', marginBlockStart: 2 }}><Icon name="alert" size={16} /></span>
              <div className="min-w-0">
                <div className="font-semibold text-sm"><T>خطا و هشدار</T></div>
                <p className="text-xs text-muted">
                  <T>خطای قرمز جلوی ثبت نهایی را می‌گیرد؛ هشدار نارنجی فقط کیفیت طرح را پایین می‌آورد. هر دو در مرحلهٔ آخر با دکمهٔ «رفتن به مرحله» فهرست می‌شوند.</T>
                </p>
              </div>
            </li>
          </ul>
        </section>

        <section>
          <h4 className="font-bold text-sm mb-2"><T>واحد اعداد</T></h4>
          <Note tone="warning">
            <T>مبلغ‌ها را به «ریال» وارد کنید و حقوق را «ماهانه برای یک نفر». گزارش نهایی خودش همه را به میلیون ریال تبدیل می‌کند. این پرتکرارترین اشتباه است.</T>
          </Note>
        </section>
      </div>
    </Modal>
  );
}

/** آیا تور باید خودکار باز شود؟ فقط اولین بار. */
export function useFirstVisitTour(ready: boolean): [boolean, (v: boolean) => void] {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!ready) return;
    try {
      if (!window.localStorage.getItem(SEEN_KEY)) setOpen(true);
    } catch {
      /* حالت خصوصی مرورگر — تور خودکار باز نمی‌شود، ولی دکمهٔ راهنما
         همچنان کار می‌کند. بهتر از این است که هر بار بپرد جلوی کاربر. */
    }
  }, [ready]);

  const close = (v: boolean) => {
    setOpen(v);
    if (!v) {
      try { window.localStorage.setItem(SEEN_KEY, '1'); } catch { /* بی‌اهمیت */ }
    }
  };

  return [open, close];
}
