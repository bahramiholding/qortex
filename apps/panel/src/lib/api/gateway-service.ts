'use client';
/* درگاه پرداخت و سرویس پیامک — تنظیمات واقعیِ سرور.

   ══ چه چیزی عوض شد ══

   صفحهٔ «تنظیمات سیستم» این دو بخش را داشت، ولی هرچه سوپرادمین وارد
   می‌کرد در `localStorage` می‌نشست و به سرور نمی‌رسید؛ دکمه‌های «تست
   اتصال» و «ارسال پیامک آزمایشی» هم فقط یک پیام سبز نشان می‌دادند
   بدون اینکه چیزی بفرستند. یعنی مالک فکر می‌کرد درگاه تنظیم شده، تا
   روزی که اولین پرداخت واقعی شکست بخورد.

   حالا همه‌چیز به `/licensing/admin/*` وصل است: پیکربندی روی سرور با
   Fernet رمزنگاری می‌شود، «تست» واقعاً درخواست می‌زند، و تراکنش‌ها از
   جدول واقعی می‌آیند.

   ══ فهرست ارائه‌دهنده‌ها از سرور می‌آید ══

   نام فیلدها (`merchant_id`، `api_key`، …) و بلوک JSONی که از رویشان
   ساخته می‌شود، هر دو در `apps/api/app/services/gateway_presets.py`
   تعریف شده‌اند. اینجا هیچ‌کدام تکرار نمی‌شوند — فرم از روی همان
   فراداده ساخته می‌شود. تکرارشان یعنی همان واگرایی بی‌صدایی که این
   پروژه چند بار خورده: فرم یک نام می‌فرستد، سرور نام دیگری می‌خواهد. */

import { DATA_MODE } from './client';
import { licensingApi, listOf } from './endpoints';

export const gatewayMode: 'api' | 'mock' = DATA_MODE;
export const gatewayIsLive = gatewayMode === 'api';

export type GatewayKind = 'payment' | 'sms';

export interface PresetField {
  key: string;
  label: string;
  hint: string;
  secret: boolean;
  required: boolean;
  placeholder: string;
}

export interface GatewayPreset {
  key: string;
  label: string;
  kind: GatewayKind;
  note: string;
  docsUrl: string;
  fields: PresetField[];
}

export interface PresetCatalog {
  payment: GatewayPreset[];
  sms: GatewayPreset[];
  /** کلید ویژهٔ «بلوک JSON را خودم می‌نویسم» */
  custom: string;
  /** رشته‌ای که سرور به‌جای مقدار محرمانه برمی‌گرداند */
  mask: string;
}

export interface GatewayConfig {
  id: string;
  name: string;
  isActive: boolean;
  preset: string;
  fields: Record<string, string>;
  hasCustomConfig: boolean;
  /** پیکربندی با کلید فعلی رمزگشایی نشد — باید دوباره وارد شود */
  unreadable: boolean;
  createdAtISO: string | null;
  updatedAtISO: string | null;
}

export interface TestOutcome {
  success: boolean;
  detail: string;
  redirectUrl?: string | null;
  statusCode?: number | null;
  /** پیامک: «otp» همان مسیر کد تأیید (الگو) است؛ «text» پیامک متنی از خط حساب */
  mode?: 'otp' | 'text' | null;
  /** کدِ آزمونی که فرستاده شد — با پیامکِ رسیده مقایسه شود */
  sentCode?: string | null;
  /** توضیح فارسیِ کد خطای سرویس (مثلاً ملی‌پیامک −۱۰۹ = IP سرور مجاز نیست) */
  reason?: string;
}

export interface BillingTransaction {
  id: string;
  org: string;
  plan: string;
  amountRial: number;
  status: string;
  reference: string | null;
  createdAtISO: string | null;
  verifiedAtISO: string | null;
}

const str = (v: unknown): string => (v == null ? '' : String(v));

function toConfig(r: Record<string, unknown>): GatewayConfig {
  return {
    id: str(r.id),
    name: str(r.name) || '—',
    isActive: r.is_active === true,
    preset: str(r.preset) || 'custom',
    fields: (r.fields as Record<string, string>) ?? {},
    hasCustomConfig: r.hasCustomConfig === true,
    unreadable: r.unreadable === true,
    createdAtISO: r.created_at ? str(r.created_at) : null,
    updatedAtISO: r.updated_at ? str(r.updated_at) : null,
  };
}

const EMPTY_CATALOG: PresetCatalog = { payment: [], sms: [], custom: 'custom', mask: '••••••••' };

/* ── فراداده ─────────────────────────────────────────── */

export async function getPresets(): Promise<PresetCatalog> {
  if (!gatewayIsLive) return EMPTY_CATALOG;
  const d = (await licensingApi.gatewayPresets()) as Partial<PresetCatalog>;
  return {
    payment: d?.payment ?? [],
    sms: d?.sms ?? [],
    custom: d?.custom ?? 'custom',
    mask: d?.mask ?? '••••••••',
  };
}

/* ── خواندن ──────────────────────────────────────────── */

export async function listGateways(kind: GatewayKind): Promise<GatewayConfig[]> {
  if (!gatewayIsLive) return [];
  const res = kind === 'payment' ? await licensingApi.paymentGateways() : await licensingApi.smsProviders();
  return listOf<Record<string, unknown>>(res).map(toConfig);
}

/* ── نوشتن ───────────────────────────────────────────── */

/* v8.3: «حالت آزمایشی» حذف شد — هر سرویس پیامک و درگاه پرداخت همیشه واقعی است. */
export interface GatewayInput {
  name: string;
  isActive: boolean;
  preset: string;
  fields: Record<string, string>;
  /** فقط برای مسیر پیشرفته (`preset === 'custom'`) */
  rawConfig?: Record<string, unknown>;
}

function payload(input: GatewayInput): Record<string, unknown> {
  return {
    name: input.name.trim(),
    is_active: input.isActive,
    preset: input.preset,
    fields: input.fields,
    ...(input.rawConfig ? { config: input.rawConfig } : {}),
  };
}

export async function saveGateway(
  kind: GatewayKind, input: GatewayInput, id?: string,
): Promise<GatewayConfig> {
  const body = payload(input);
  const res = kind === 'payment'
    ? (id ? await licensingApi.updatePaymentGateway(id, body) : await licensingApi.createPaymentGateway(body))
    : (id ? await licensingApi.updateSmsProvider(id, body) : await licensingApi.createSmsProvider(body));
  return toConfig(res as Record<string, unknown>);
}

export async function deleteGateway(kind: GatewayKind, id: string): Promise<void> {
  if (kind === 'payment') await licensingApi.removePaymentGateway(id);
  else await licensingApi.removeSmsProvider(id);
}

/* ── آزمون واقعی ─────────────────────────────────────── */

export async function testGateway(
  kind: GatewayKind, id: string, phone?: string, mode?: 'otp' | 'text',
): Promise<TestOutcome> {
  const res = kind === 'payment'
    ? await licensingApi.testPaymentGateway(id)
    : await licensingApi.testSmsProvider(id, { phone: (phone ?? '').trim(), ...(mode ? { mode } : {}) });
  const d = res as Record<string, unknown>;
  return {
    success: d.success === true,
    detail: str(d.detail),
    redirectUrl: d.redirectUrl ? str(d.redirectUrl) : null,
    statusCode: typeof d.statusCode === 'number' ? d.statusCode : null,
    mode: d.mode === 'otp' || d.mode === 'text' ? d.mode : null,
    sentCode: d.sentCode ? str(d.sentCode) : null,
    reason: str(d.reason),
  };
}

/* ── تراکنش‌های واقعی ────────────────────────────────── */

export async function listTransactions(): Promise<BillingTransaction[]> {
  if (!gatewayIsLive) return [];
  const rows = listOf<Record<string, unknown>>(await licensingApi.paymentTransactions({ limit: 30 }));
  return rows.map((t) => ({
    id: str(t.id),
    org: str(t.org) || '—',
    plan: str(t.plan) || '—',
    amountRial: Number(t.amountRial ?? 0),
    status: str(t.status) || '—',
    reference: t.reference ? str(t.reference) : null,
    createdAtISO: t.createdAt ? str(t.createdAt) : null,
    verifiedAtISO: t.verifiedAt ? str(t.verifiedAt) : null,
  }));
}

/** برچسب فارسی وضعیت تراکنش — واژگان سرور انگلیسی است. */
export const TXN_STATUS_FA: Record<string, string> = {
  initiated: 'شروع‌شده',
  awaiting_verification: 'در انتظار تأیید',
  success: 'موفق',
  failed: 'ناموفق',
};

export function txnTone(status: string): 'success' | 'danger' | 'warning' | 'default' {
  if (status === 'success') return 'success';
  if (status === 'failed') return 'danger';
  if (status === 'awaiting_verification') return 'warning';
  return 'default';
}
