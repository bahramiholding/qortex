// Restructure phase 5: the TypeScript finance engine lives in packages/finance-engine (shared by panel and landing).
// This path re-exports it unchanged, so '@/lib/engine/finance' keeps working for every importer.
export * from '../../../../../packages/finance-engine/src/finance';
