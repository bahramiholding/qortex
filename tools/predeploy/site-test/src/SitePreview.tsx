/* سایت معرفی و پنل «مدیریت سایت» با کد واقعی apps/panel/src — برای آزمون سرتاسری در مرورگر.
   صفحه‌های سرورِ Next (app/(site)/page.tsx و legal/[slug]/page.tsx) همین‌جا await و رندر می‌شوند؛
   پس fetchSiteContent، loadPlans و همهٔ کامپوننت‌های سایت همان کد تولیدند و به بک‌اند آزمایشی وصل‌اند. */
import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import SitePage from '@/app/(site)/page';
import LegalPage from '@/app/(site)/legal/[slug]/page';
import { generateMetadata } from '@/app/(site)/layout';
import SiteAdminPage from '@/app/(console)/app/site/page';
import { I18nProvider } from '@/lib/i18n';
import { Toaster } from '@/components/shell/Toaster';
import { useAppStore } from '@/lib/store/app-store';

const route = location.hash.replace(/^#/, '') || '/';

function Async({ load }: { load: () => Promise<React.ReactNode> }) {
  const [el, setEl] = useState<React.ReactNode>(null);
  const [err, setErr] = useState('');
  useEffect(() => { load().then(setEl).catch((e) => setErr(String(e?.stack ?? e))); }, [load]);
  if (err) return <pre data-testid="render-error">{err}</pre>;
  return <>{el}</>;
}

function Admin() {
  const hydrate = useAppStore((s) => s.hydrate);
  const setSession = useAppStore((s) => s.setSession);
  const [ok, setOk] = useState(false);
  useEffect(() => {
    hydrate();
    setSession({ userId: 'sa-1', role: 'super_admin', orgId: null, name: 'سوپرادمین', email: 'owner@qortex.ir', expiresAtMs: Date.now() + 3600e3, token: 't' } as any);
    setOk(true);
  }, [hydrate, setSession]);
  if (!ok) return null;
  return (
    <I18nProvider lang="fa">
      <main className="p-4" style={{ maxWidth: 1180, margin: '0 auto' }}><SiteAdminPage /></main>
      <Toaster />
    </I18nProvider>
  );
}

async function home() {
  const meta = await generateMetadata();
  document.title = String(meta.title ?? '');
  (window as any).__meta = meta;
  return await SitePage();
}
async function legal(slug: string) {
  return await LegalPage({ params: Promise.resolve({ slug }) });
}

const loaders: Record<string, () => Promise<React.ReactNode>> = {
  '/': home,
  '/legal/terms': () => legal('terms'),
  '/legal/privacy': () => legal('privacy'),
};

function App() {
  if (route.startsWith('/admin')) return <Admin />;
  const load = loaders[route] ?? home;
  return <Async load={load} />;
}

createRoot(document.getElementById('root')!).render(<App />);
