'use client';
/* کلید سراسری قابلیت‌ها — لایهٔ اول دسترسی (پلتفرم → نقش → اعطا).
   این صفحه در دمو بود (`#/toggles`) ولی در فرانت ساخته نشده بود؛ آیتم منو
   وجود داشت و به مسیر نبوده اشاره می‌کرد. تست یکپارچگی همین را گرفت.

   منطق در lib/platform-toggles.ts است نه اینجا — همان تابع‌ها را بک‌اند هم
   دارد و تست «کلید سراسری پلتفرم» تطابقشان را می‌سنجد. */
import { T } from '@/components/ui/T';
import { Button, Card, Icon, Note, SectionTitle, StatCard, Switch } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { useAppStore, useToast } from '@/lib/store/app-store';
import { ORG_FEATURES } from '@/lib/generated/features';
import { WIZ_STEPS } from '@/lib/generated/wizard-schema';
import {
  ALWAYS_ON_STEPS, EMPTY_TOGGLES, countEnabled, isFeatureEnabled, isStepEnabled,
  setAll, toggleFeature, toggleStep, type PlatformToggles,
} from '@/lib/platform-toggles';
import { fmt, toFaDigits } from '@/lib/format';
import { useEffect } from 'react';
import { api, ApiError, DATA_MODE } from '@/lib/api/client';

const FEATURE_KEYS = ORG_FEATURES.map((f) => f.key);
const STEP_KEYS = WIZ_STEPS.map((s) => s.key);

export default function TogglesPage() {
  const db = useAppStore((s) => s.db);
  const commit = useAppStore((s) => s.commit);
  const toast = useToast();

  const toggles: PlatformToggles = db.platformToggles ?? EMPTY_TOGGLES;
  const orgCount = (db.orgs ?? []).length;
  const onFeat = countEnabled(toggles, FEATURE_KEYS, 'features');
  const onStep = countEnabled(toggles, STEP_KEYS, 'wizardSteps');

  /* حالت api: کلیدها روی سرور ذخیره می‌شوند (GET/PUT /platform/toggles). قبلاً فقط در مرورگر سوپرادمین
     می‌نشست و سرور — که دسترسی به گزارش‌گیری و مراحل ویزارد را با همین کلیدها می‌سنجد — هرگز خبردار نمی‌شد. */
  useEffect(() => {
    if (DATA_MODE !== 'api') return;
    void api.get<PlatformToggles>('/platform/toggles').then((r) => {
      commit((d) => { d.platformToggles = { features: r.features ?? {}, wizardSteps: r.wizardSteps ?? {} } as PlatformToggles; });
    }).catch(() => toast('خواندن کلیدهای سراسری از سرور ناموفق بود.', 'error'));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const apply = (next: PlatformToggles) => {
    const prev = toggles;
    commit((d) => { d.platformToggles = next; });
    if (DATA_MODE === 'api') {
      void api.put('/platform/toggles', { features: next.features ?? {}, wizardSteps: next.wizardSteps ?? {} })
        .catch((e) => { commit((d) => { d.platformToggles = prev; }); toast((e as ApiError).message, 'error'); });
    }
  };

  const bulk = (kind: 'features' | 'wizardSteps', on: boolean) => {
    apply(setAll(toggles, kind, kind === 'features' ? FEATURE_KEYS : STEP_KEYS, on));
    toast(on ? 'همه روشن شد' : 'همه خاموش شد', 'success');
  };

  const Row = ({ label, icon, note, on, onToggle, locked }: {
    label: string; icon: string; note: string; on: boolean; onToggle: () => void; locked?: boolean;
  }) => (
    <div className="glass-sm p-2 flex items-center gap-2" style={{ opacity: on ? 1 : 0.62 }}>
      <span style={{ color: 'rgb(var(--accent))' }}><Icon name={icon} size={18} /></span>
      <span style={{ flex: 1, minWidth: 0 }}>
        <span className="font-semibold text-sm" style={{ display: 'block' }}>{label}</span>
        <span className="text-faint" style={{ fontSize: 11 }}>{note}</span>
      </span>
      {locked
        ? <span className="text-faint" style={{ fontSize: 11 }}><T>همیشه روشن</T></span>
        : <Switch checked={on} onChange={onToggle} ariaLabel={`${on ? 'خاموش کردن' : 'روشن کردن'} ${label}`} />}
    </div>
  );

  return (
    <div className="grid gap-3">
      <PageHeader icon="lock" title="کلید قابلیت‌ها" sub="خاموش‌کردن قابلیت در سطح کل سامانه" />

      <Card>
        <Note tone="warning">
          <b><T>این کلیدها روی کل سامانه اثر دارند</T></b>
          <div className="text-sm mt-1">
            <T>خاموش‌کردن یک قابلیت، آن را برای</T>{' '}
            <b>{toFaDigits(fmt(orgCount))} <T>سازمان</T></b>{' '}
            <T>و همهٔ نقش‌ها می‌بندد — حتی برای کسانی که دسترسی اعطاشده دارند. پنل سوپرادمین خودش مستثناست.</T>
          </div>
        </Note>
      </Card>

      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))' }}>
        <StatCard icon="lock" label="قابلیت روشن"
          value={`${toFaDigits(fmt(onFeat))} / ${toFaDigits(fmt(FEATURE_KEYS.length))}`} />
        <StatCard icon="content" label="مرحلهٔ ویزارد روشن"
          value={`${toFaDigits(fmt(onStep))} / ${toFaDigits(fmt(STEP_KEYS.length))}`} />
      </div>

      <Card>
        <SectionTitle icon="lock" title="قابلیت‌های سامانه" action={
          <div className="flex gap-1">
            <Button size="sm" variant="soft" onClick={() => bulk('features', true)}><T>روشن‌کردن همه</T></Button>
            <Button size="sm" onClick={() => bulk('features', false)}><T>خاموش‌کردن همه</T></Button>
          </div>
        } />
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(280px, 100%), 1fr))' }}>
          {ORG_FEATURES.map((f) => (
            <Row key={f.key} label={f.label} icon={f.icon}
              note={f.grantable ? 'قابل اعطا به نقش‌ها' : 'قابلیت پایه'}
              on={isFeatureEnabled(toggles, f.key)}
              onToggle={() => apply(toggleFeature(toggles, f.key))} />
          ))}
        </div>
      </Card>

      <Card>
        <SectionTitle icon="content" title="مراحل ویزارد طرح" action={
          <div className="flex gap-1">
            <Button size="sm" variant="soft" onClick={() => bulk('wizardSteps', true)}><T>روشن‌کردن همه</T></Button>
            <Button size="sm" onClick={() => bulk('wizardSteps', false)}><T>خاموش‌کردن همه</T></Button>
          </div>
        } />
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(280px, 100%), 1fr))' }}>
          {WIZ_STEPS.map((s) => {
            const locked = (ALWAYS_ON_STEPS as readonly string[]).includes(s.key);
            return (
              <Row key={s.key} label={s.label} icon={s.icon} locked={locked}
                note={locked ? 'بدون این مرحله طرح ثبت نمی‌شود' : s.title}
                on={isStepEnabled(toggles, s.key)}
                onToggle={() => apply(toggleStep(toggles, s.key))} />
            );
          })}
        </div>
      </Card>
    </div>
  );
}
