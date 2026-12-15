'use client';
/* تنظیمات امنیتی سازمان — v8.3.10 (backend: routers/user_management.py › /orgs/{id}/security-settings)

   دو کلید برای مدیر همان سازمان:
     • ورود دومرحله‌ای برای مدیران این سازمان الزامی باشد — مدیرِ بی ۲FA مثل مدیر پلتفرم به «پروفایل ← امنیت»
       برده می‌شود تا روشنش کند. سرور روشن کردنش را از حسابی که خودش ۲FA ندارد نمی‌پذیرد.
     • تحلیل هوش مصنوعی بیرونی — خاموش یعنی دادهٔ طرح‌های این سازمان به سرویس بیرونی نمی‌رود و تحلیل با
       تحلیلگر داخلیِ قاعده‌محور انجام می‌شود (ممیزی QX-LLM-01).
   هر تغییر در لاگ ممیزی ثبت می‌شود. */
import { useEffect, useState } from 'react';
import { T } from '@/components/ui/T';
import { Card, Note, SectionTitle, Switch } from '@/components/ui';
import { api, ApiError } from '@/lib/api/client';
import { useAppStore } from '@/lib/store/app-store';

interface OrgSecurity { require_admin_2fa: boolean; external_ai_allowed: boolean }

export function OrgSecuritySettings({ orgId }: { orgId: string }) {
  const toast = useAppStore((s) => s.toast);
  const [cfg, setCfg] = useState<OrgSecurity | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let alive = true;
    setCfg(null);
    setError('');
    api.get<OrgSecurity>(`/user-mgmt/orgs/${orgId}/security-settings`)
      .then((c) => { if (alive) setCfg(c); })
      .catch((e) => { if (alive) setError(e instanceof ApiError ? e.message : 'تنظیمات امنیتی سازمان خوانده نشد.'); });
    return () => { alive = false; };
  }, [orgId]);

  const save = async (patch: Partial<OrgSecurity>) => {
    if (!cfg || busy) return;
    setBusy(true);
    try {
      const next = await api.put<OrgSecurity>(`/user-mgmt/orgs/${orgId}/security-settings`, { ...cfg, ...patch });
      setCfg(next);
      toast('تنظیمات امنیتی سازمان ذخیره شد.', 'success');
    } catch (e) {
      toast(e instanceof ApiError ? e.message : 'ذخیره نشد.', 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card>
      <SectionTitle icon="shield" title="امنیت سازمان" sub="هر تغییر در لاگ ممیزی ثبت می‌شود" />
      {error && <Note tone="warning">{error}</Note>}
      {cfg && (
        <div className="grid gap-2" data-testid="org-security">
          <div className="glass-sm p-2 flex items-center justify-between gap-2">
            <div>
              <div className="font-semibold text-sm"><T>ورود دومرحله‌ای برای مدیران این سازمان الزامی باشد</T></div>
              <div className="text-xs text-muted">
                <T>مدیرِ بی ورود دومرحله‌ای پیش از هر کار به «پروفایل ← امنیت» برده می‌شود تا آن را روشن کند.</T>
              </div>
            </div>
            <Switch id="org-require-2fa" ariaLabel="ورود دومرحله‌ای برای مدیران این سازمان الزامی باشد"
              checked={cfg.require_admin_2fa} onChange={(v) => void save({ require_admin_2fa: v })} />
          </div>
          <div className="glass-sm p-2 flex items-center justify-between gap-2">
            <div>
              <div className="font-semibold text-sm"><T>تحلیل با هوش مصنوعی بیرونی</T></div>
              <div className="text-xs text-muted">
                <T>خاموش: دادهٔ طرح‌های این سازمان به سرویس بیرونی فرستاده نمی‌شود و تحلیل با تحلیلگر داخلی انجام می‌شود.</T>
              </div>
            </div>
            <Switch id="org-external-ai" ariaLabel="تحلیل با هوش مصنوعی بیرونی"
              checked={cfg.external_ai_allowed} onChange={(v) => void save({ external_ai_allowed: v })} />
          </div>
        </div>
      )}
    </Card>
  );
}
