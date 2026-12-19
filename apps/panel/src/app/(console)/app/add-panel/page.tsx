'use client';
import { DATA_MODE } from '@/lib/api/client';
import { T } from '@/components/ui/T';
import { useState } from 'react';
import { Button, Card, Field, Input, Note, SectionTitle } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore } from '@/lib/store/app-store';

/* ثبت پنل self-hosted با heartbeat هنوز سمت سرور پیاده نشده؛ در حالت api به‌جای «ثبت شد»ِ ساختگی
   صریح گفته می‌شود. نسخهٔ محلی فقط برای دموست. */
export default function AddPanelPage() {
  if (DATA_MODE === 'api') {
    return (
      <div className="grid gap-3">
        <PageHeader icon="cpu" title="افزودن پنل با کد" sub="ثبت نسخهٔ self-hosted مشتری روی پلتفرم مرکزی" />
        <Note tone="warning">ثبت و پایش نسخه‌های نصب‌شده روی سرور مشتری (heartbeat) هنوز در سرور پیاده نشده است. تا آن زمان استقرارهای مشتری را از «لایسنس‌ها» مدیریت کنید.</Note>
      </div>
    );
  }
  return <AddPanelLocal />;
}

function AddPanelLocal() {
  const commit = useAppStore((s) => s.commit);
  const toast = useAppStore((s) => s.toast);
  const [code, setCode] = useState('');
  const [name, setName] = useState('');

  return (
    <div className="grid gap-3">
      <PageHeader icon="cpu" title="افزودن پنل با کد" sub="ثبت نسخهٔ self-hosted مشتری روی پلتفرم مرکزی" />
      <Note tone="info">نسخهٔ self-hosted با کد فعال‌سازی به پلتفرم معرفی می‌شود و از آن پس heartbeat می‌فرستد. نسخه‌های بی‌ارتباط با کرون تشخیص داده می‌شوند.</Note>
      <Card>
        <SectionTitle icon="key" title="کد فعال‌سازی" />
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))' }}>
          <Field label="نام استقرار"><Input value={name} onChange={(e) => setName(e.target.value)} placeholder="مثلاً پنل داخلی گروه الماس" /></Field>
          <Field label="کد فعال‌سازی"><Input value={code} onChange={(e) => setCode(e.target.value)} ltr placeholder="XXXX-XXXX-XXXX" /></Field>
        </div>
        <Button variant="primary" icon="check" className="mt-2" disabled={!code.trim() || !name.trim()} onClick={() => {
          commit((d) => {
            d.deploymentLicenses = [{ id: `dl${Date.now()}`, name: name.trim(), code: code.trim(), status: 'active', lastHeartbeatISO: new Date().toISOString() }, ...(d.deploymentLicenses ?? [])];
          });
          setCode(''); setName(''); toast('پنل ثبت شد.', 'success');
        }}><T>ثبت پنل</T></Button>
      </Card>
    </div>
  );
}
