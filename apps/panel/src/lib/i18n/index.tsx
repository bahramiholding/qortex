'use client';
// Restructure phase 5: moved to packages/i18n (shared by panel and landing); this path re-exports it unchanged (named: export * is not allowed in a client
// boundary).
export { LANGS, enCatalogReady, ensureEnCatalog, translate, GUEST_LANG_KEY, guestLang, setGuestLang, takeGuestPick, currentLang, I18nProvider, useI18n, useT, translationCoverage } from '../../../../../packages/i18n/src/index';
export type { Lang } from '../../../../../packages/i18n/src/index';
