'use client';
/* قوانین و مقررات — سند جاری، با ثبت پذیرش کاربر.

   این صفحه خالی رندر می‌شد: دنبال active.sections[] می‌گشت در حالی که
   دادهٔ واقعی یک رشتهٔ body دارد (بندها با خط خالی جدا شده‌اند). چون
   sections تعریف‌نشده بود، حلقه روی آرایهٔ خالی می‌چرخید و کارت بدون
   هیچ متنی بالا می‌آمد — نه پیام خطا، نه محتوا. برای همین «صفحه خالی».
   ضمناً پرچم نسخهٔ جاری در داده isCurrent است نه isActive. */
import { useMemo, useState } from 'react';
import { T } from '@/components/ui/T';
import { Badge, Button, Card, Note } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useLocalScope, useToast } from '@/lib/store/app-store';
import { currentTerms, hasAcceptedCurrentTerms } from '@/lib/selectors';
import { toJalali } from '@/lib/format';
import { acceptTermsOnServer, fetchCurrentTerms, serverTermsToDoc, useServerTerms, useServerTermsAcceptances } from '@/lib/api/terms-service';

/** بدنهٔ متنی را به بندهای عنوان‌دار می‌شکند.
    قالب داده: «۱. عنوان\nمتن…» و بندها با خط خالی جدا شده‌اند. */
function splitSections(body: string): { title: string; text: string }[] {
  return body
    .split(/\n\s*\n/)
    .map((block) => block.trim())
    .filter(Boolean)
    .map((block) => {
      const nl = block.indexOf('\n');
      // بلوک تک‌خطی عنوان ندارد — همه‌اش متن است
      if (nl === -1) return { title: '', text: block };
      return { title: block.slice(0, nl).trim(), text: block.slice(nl + 1).trim() };
    });
}

export default function TermsPage() {
  const db = useAppStore((s) => s.db);
  const session = useAppStore((s) => s.session);
  const scope = useLocalScope();   // شناسهٔ محلی، نه شناسهٔ سرور — app-store.ts › useLocalScope
  const commit = useAppStore((s) => s.commit);
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  useServerTermsAcceptances();
  useServerTerms();

  const doc = currentTerms(db.terms);
  const sections = useMemo(
    // sections[] اگر روزی در داده آمد پشتیبانی می‌شود؛ وگرنه از body ساخته می‌شود
    () => (doc as any)?.sections ?? splitSections((doc as any)?.body ?? ''),
    [doc],
  );

  const signed = hasAcceptedCurrentTerms(db.terms, db.termsAcceptances, session?.userId ?? null);
  const needsSign = Boolean(doc?.requiresReaccept) && !signed && session?.role !== 'super_admin';

  const accept = async () => {
    if (!doc || !session) return;
    /* حالت api: اول روی سرور (مرجع)، بعد آینهٔ محلی — اگر سرور نپذیرفت، «امضا شده» نشان داده نمی‌شود */
    setBusy(true);
    try {
      await acceptTermsOnServer(String(doc.version ?? ''), doc.id ?? null);
    } catch (e) {
      toast(e instanceof Error ? e.message : 'ثبت پذیرش روی سرور ناموفق بود.', 'error');
      // 409 = سوپرادمین در این فاصله متن را عوض کرده؛ متن تازه را نشان بده تا کاربر همان را بخواند
      if ((e as { status?: number })?.status === 409) {
        const t = await fetchCurrentTerms(true);
        if (t) commit((d) => { d.terms = [serverTermsToDoc(t)]; });
      }
      return;
    } finally { setBusy(false); }
    commit((d) => {
      const list = d.termsAcceptances ?? [];
      if (list.some((a: any) => a.userId === scope.userId && a.version === doc.version)) return;
      d.termsAcceptances = [...list, {
        userId: scope.userId,
        termsId: doc.id,
        version: doc.version,
        atISO: new Date().toISOString().slice(0, 10),
      }];
    });
    toast('قوانین و مقررات پذیرفته شد.', 'success');
  };

  if (!doc) {
    return (
      <div className="grid gap-3">
        <PageHeader icon="file" title="قوانین و مقررات" />
        <Card><Note tone="info"><T>هنوز نسخه‌ای منتشر نشده است.</T></Note></Card>
      </div>
    );
  }

  return (
    <div className="grid gap-3">
      <PageHeader icon="file" title="قوانین و مقررات"
        sub={`نسخهٔ ${doc.version} — ${toJalali((doc as any).publishedAtISO ?? new Date())}`} />

      {needsSign && (
        <Note tone="warning">
          <T>این نسخه نیازمند پذیرش دوباره است. لطفاً متن را بخوانید و در پایان تأیید کنید.</T>
        </Note>
      )}

      <Card>
        <div className="flex gap-1 mb-3 items-center flex-wrap">
          <Badge tone="accent"><T>نسخهٔ فعال</T></Badge>
          {signed
            ? <Badge tone="success"><T>امضا شده</T></Badge>
            : doc.requiresReaccept && <Badge tone="danger"><T>امضا نشده</T></Badge>}
        </div>

        {/* متن قوانین محتوای حقوقیِ منتشرشده از پنل است، نه متن رابط: در رابط انگلیسی هم همان‌طور که نوشته شده
            نمایش داده می‌شود (ترجمهٔ تکه‌تکهٔ سند حقوقی گمراه‌کننده است) — v8.3.2 */}
        {(doc as any).title && <h1 className="font-bold text-lg mb-3" data-i18n-skip dir="auto">{(doc as any).title}</h1>}

        <article className="grid gap-3" data-i18n-skip dir="auto">
          {sections.map((s: any, i: number) => (
            <section key={i}>
              {(s.title ?? s.heading) && (
                <h2 className="font-bold text-md mb-1">{s.title ?? s.heading}</h2>
              )}
              <p className="text-sm leading-relaxed whitespace-pre-wrap">{s.text ?? s.body}</p>
            </section>
          ))}
        </article>

        {needsSign && (
          <div className="mt-3 pt-3" style={{ borderTop: '1px solid rgb(var(--line))' }}>
            <Button icon="check" loading={busy} onClick={() => void accept()} data-testid="terms-accept">
              <T>خوانده‌ام و می‌پذیرم</T>
            </Button>
          </div>
        )}
      </Card>
    </div>
  );
}
