'use client';
/* حق اتصال API و کلیدهای API (CORE-API-01) — یک امضا، دو حالت (الگوی team-service).

   سرور:
     GET/PUT/DELETE /api-access/grants[/{org}]  ← سوپرادمین: اعطا/لغو (لغو ⇒ همهٔ کلیدهای سازمان باطل)
     GET  /api-access/grants/me                ← مدیر سازمان: وضعیت حق اتصال خودش
     GET/POST/DELETE /user-mgmt/api-keys        ← کلید سازمانی (فقط با اعطای مؤثر) یا کلید شخصی سوپرادمین
   کلید روی سرور با هدر «X-API-Key» احراز می‌شود (apps/api/app/core/security.py › _user_from_api_key):
   دامنهٔ read فقط GET، دامنهٔ write نوشتن هم؛ سقف نرخ هر کلید = سقف اعطا. */
import { DATA_MODE, api } from './client';

export const apiKeysAreLive = DATA_MODE === 'api';

export interface Grant {
  orgId: string; orgName?: string | null; enabled: boolean; billing: 'paid' | 'free'; monthlyFeeRial: number;
  maxKeys: number; activeKeys: number; rateLimitPerMin: number; expiresAtISO: string | null; note: string; effective: boolean;
}
export interface ApiKey {
  id: string; name: string; prefix: string; scopes: string[]; createdAtISO: string | null; lastUsedAtISO: string | null;
  expiresAtISO: string | null; isActive: boolean;
}

const grantOf = (g: any): Grant => ({
  orgId: String(g.org_id), orgName: g.org_name ?? null, enabled: !!g.enabled, billing: g.billing === 'free' ? 'free' : 'paid',
  monthlyFeeRial: Number(g.monthly_fee_rial ?? 0), maxKeys: Number(g.max_keys ?? 0), activeKeys: Number(g.active_keys ?? 0),
  rateLimitPerMin: Number(g.rate_limit_per_min ?? 0), expiresAtISO: g.expires_at ?? null, note: g.note ?? '', effective: !!g.is_effective,
});
const keyOf = (k: any): ApiKey => ({
  id: String(k.id), name: k.name, prefix: k.key_prefix, scopes: k.scopes ?? [], createdAtISO: k.created_at ?? null,
  lastUsedAtISO: k.last_used_at ?? null, expiresAtISO: k.expires_at ?? null, isActive: k.is_active !== false,
});

export async function listGrants(): Promise<Grant[]> {
  return (await api.get<any[]>('/api-access/grants')).map(grantOf);
}
export async function myGrant(): Promise<Grant> {
  return grantOf(await api.get<any>('/api-access/grants/me'));
}
export async function saveGrant(orgId: string, g: { enabled: boolean; billing: 'paid' | 'free'; monthlyFeeRial: number; maxKeys: number;
  rateLimitPerMin: number; expiresAtISO?: string | null; note?: string }): Promise<Grant> {
  const expires = g.expiresAtISO ? new Date(`${g.expiresAtISO.slice(0, 10)}T23:59:59Z`).toISOString() : null;
  return grantOf(await api.put<any>(`/api-access/grants/${orgId}`, {
    enabled: g.enabled, billing: g.billing, monthly_fee_rial: Math.max(0, Math.round(g.monthlyFeeRial || 0)),
    max_keys: Math.max(1, Math.round(g.maxKeys || 1)), rate_limit_per_min: Math.max(1, Math.round(g.rateLimitPerMin || 60)),
    expires_at: expires, note: (g.note ?? '').trim() || null,
  }));
}
export async function revokeGrant(orgId: string): Promise<void> {
  await api.del(`/api-access/grants/${orgId}`);
}

/** orgId=null ⇒ کلیدهای شخصی (فقط سوپرادمین: «کلیدهای پلتفرم») */
export async function listKeys(orgId: string | null): Promise<ApiKey[]> {
  return (await api.get<any[]>('/user-mgmt/api-keys', orgId ? { org_id: orgId } : undefined)).map(keyOf);
}
export async function createKey(input: { name: string; orgId: string | null; write: boolean; expiresAtISO?: string | null }): Promise<{ key: ApiKey; plain: string }> {
  const r = await api.post<any>('/user-mgmt/api-keys', {
    name: input.name.trim(), org_id: input.orgId, scopes: input.write ? ['read', 'write'] : ['read'],
    expires_at: input.expiresAtISO ? new Date(`${input.expiresAtISO.slice(0, 10)}T23:59:59Z`).toISOString() : null,
  });
  return { plain: r.plain_key, key: keyOf({ ...r, is_active: true, created_at: new Date().toISOString() }) };
}
export async function revokeKey(id: string): Promise<void> {
  await api.del(`/user-mgmt/api-keys/${id}`);
}
