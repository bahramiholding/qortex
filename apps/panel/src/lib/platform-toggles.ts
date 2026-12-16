/* کلید سراسری پلتفرم — لایهٔ صفرم دسترسی.
   سه لایه روی هم می‌نشینند: پلتفرم → نقش → اعطا.
   سوپرادمین می‌تواند قابلیتی را در کل سامانه خاموش کند؛ آن‌وقت هیچ نقشی
   و هیچ اعطایی بازش نمی‌کند. کاربردش: قابلیت نیمه‌آماده، یا بستن موقت.

   قرارداد مقدار: false یعنی خاموش. کلیدِ نبوده یعنی روشن — تا افزودن
   قابلیت تازه نیازی به مهاجرت داده نداشته باشد. */

export interface PlatformToggles {
  features: Record<string, boolean>;
  wizardSteps: Record<string, boolean>;
}

export const EMPTY_TOGGLES: PlatformToggles = { features: {}, wizardSteps: {} };

/** مرحله‌ای که بدون آن طرح ثبت نمی‌شود و هرگز خاموش نمی‌شود */
export const ALWAYS_ON_STEPS = ['review'] as const;

export function isFeatureEnabled(toggles: PlatformToggles | undefined, key: string): boolean {
  return toggles?.features?.[key] !== false;
}

export function isStepEnabled(toggles: PlatformToggles | undefined, key: string): boolean {
  if ((ALWAYS_ON_STEPS as readonly string[]).includes(key)) return true;
  return toggles?.wizardSteps?.[key] !== false;
}

export function toggleFeature(t: PlatformToggles, key: string): PlatformToggles {
  return { ...t, features: { ...t.features, [key]: t.features[key] === false } };
}

export function toggleStep(t: PlatformToggles, key: string): PlatformToggles {
  if ((ALWAYS_ON_STEPS as readonly string[]).includes(key)) return t;
  return { ...t, wizardSteps: { ...t.wizardSteps, [key]: t.wizardSteps[key] === false } };
}

export function setAll(t: PlatformToggles, kind: 'features' | 'wizardSteps', keys: string[], on: boolean): PlatformToggles {
  const next = { ...t[kind] };
  for (const k of keys) {
    if (kind === 'wizardSteps' && (ALWAYS_ON_STEPS as readonly string[]).includes(k)) continue;
    next[k] = on;
  }
  return { ...t, [kind]: next };
}

export function countEnabled(toggles: PlatformToggles | undefined, keys: string[], kind: 'features' | 'wizardSteps'): number {
  const check = kind === 'features' ? isFeatureEnabled : isStepEnabled;
  return keys.filter((k) => check(toggles, k)).length;
}
