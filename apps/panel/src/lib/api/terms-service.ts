'use client';
/* پذیرش «قوانین و مقررات» روی سرور (حالت api).

   پیش از این، پذیرش دوبارهٔ نسخهٔ تازه فقط در localStorage ثبت می‌شد: روی دستگاه دیگر یا پس از
   پاک‌شدن مرورگر دوباره «امضا نشده» دیده می‌شد و هیچ سندی روی سرور نبود که کاربر کدام نسخه را
   کِی پذیرفته. حالا سرور مرجع است (apps/api/app/routers/user_management.py › /me/terms-acceptances،
   با IP، مرورگر و لاگ ممیزی «terms.accepted») و فهرست محلی فقط آینهٔ آن است. */
import { useEffect } from 'react';
import { DATA_MODE } from '@/lib/api/client';
import { siteApi, userMgmtApi, type ServerTerms } from '@/lib/api/endpoints';
import { DEFAULT_SITE } from '@/lib/site-content';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { mergeAcceptances } from '@/lib/selectors';

export const termsIsLive = DATA_MODE === 'api';

let loadedFor: string | null = null;

/** یک بار در هر نشست، پذیرش‌های سرور را می‌خواند (پوسته و صفحهٔ قوانین صدایش می‌زنند). */
export function useServerTermsAcceptances(): void {
  const session = useAppStore((s) => s.session);
  const commit = useAppStore((s) => s.commit);
  const scope = useLocalScope();
  const sid = session?.userId ?? '';
  const role = session?.role ?? '';
  useEffect(() => {
    if (!termsIsLive || !sid || role === 'super_admin' || loadedFor === sid) return;
    loadedFor = sid;
    void userMgmtApi.termsAcceptances()
      .then((rows) => commit((d) => { d.termsAcceptances = mergeAcceptances(d.termsAcceptances, scope.userId, rows ?? []); }))
      .catch(() => { loadedFor = null; });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sid, role]);
}

/** پذیرش روی سرور ثبت می‌شود؛ در حالت mock کاری نمی‌کند. خطا به صفحه برمی‌گردد. */
export async function acceptTermsOnServer(version: string, termsId?: string | null): Promise<void> {
  if (!termsIsLive) return;
  await userMgmtApi.acceptTerms({ version, terms_id: termsId ?? null });
}

export function resetTermsSync(): void { loadedFor = null; }

/* ── نسخهٔ جاری قوانین از CMS سرور ─────────────────────────────
   پیش از این db.terms از seed فرانت می‌آمد («2.0» با متنی متفاوت از /legal/terms)؛ ثبت‌نام همان نسخهٔ seed
   را می‌فرستاد و صفحهٔ «قوانین» متن seed را نشان می‌داد. حالا در حالت api، db.terms آینهٔ تک‌سندیِ
   /site/terms/current است و همهٔ انتخاب‌گرهای موجود (currentTerms، hasAcceptedCurrentTerms) همان را می‌خوانند. */
let termsPromise: Promise<ServerTerms | null> | null = null;

export function serverTermsToDoc(t: ServerTerms) {
  const fallback = DEFAULT_SITE.legal.find((p) => p.slug === 'terms');
  return {
    id: `cms:${t.version}`,
    version: t.version,
    title: t.title ?? fallback?.title ?? 'قوانین و مقررات',
    sections: (t.sections ?? fallback?.sections ?? []).map((x) => ({ title: x.title, body: x.body })),
    isCurrent: true,
    requiresReaccept: Boolean(t.requires_reaccept),
    publishedAtISO: t.updated_at ?? undefined,
    source: t.source,
  };
}

/** نسخهٔ جاری را یک بار در هر بارگذاری صفحه از سرور می‌گیرد (حالت mock: null). */
export function fetchCurrentTerms(force = false): Promise<ServerTerms | null> {
  if (!termsIsLive) return Promise.resolve(null);
  if (!termsPromise || force) {
    // پاسخی که نسخه ندارد (سرور قدیمی یا خطای میانی) «بی‌نسخه» است — نه «نسخهٔ undefined» روی صفحه (v8.3.2)
    termsPromise = siteApi.currentTerms()
      .then((t) => (t && typeof (t as ServerTerms).version === 'string' && (t as ServerTerms).version ? t : null))
      .catch(() => { termsPromise = null; return null; });
  }
  return termsPromise;
}

/** db.terms را با نسخهٔ سرور جایگزین می‌کند؛ نسخه (یا null تا رسیدن پاسخ) را برمی‌گرداند. */
export function useServerTerms(): void {
  const commit = useAppStore((s) => s.commit);
  useEffect(() => {
    if (!termsIsLive) return;
    let alive = true;
    void fetchCurrentTerms().then((t) => {
      if (!alive || !t) return;
      commit((d) => { d.terms = [serverTermsToDoc(t)]; });
    });
    return () => { alive = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
}
