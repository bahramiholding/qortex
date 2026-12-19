'use client';
/* فیلترهای ذخیره‌شدهٔ فهرست طرح‌ها — v1.5: در حالت سرور روی /proposals/saved-filters (هر کاربر فیلترهای
   خودش، در همهٔ دستگاه‌ها)؛ در حالت نمایشی وضعیت محلی همان کاربر. */
import { DATA_MODE, api } from './client';

export interface SavedFilter { id: string; name: string; q: string; status: string; isDefault?: boolean }
export const savedFiltersLive = DATA_MODE === 'api';

export async function listSavedFilters(): Promise<SavedFilter[]> {
  const rows = await api.get<any[]>('/proposals/saved-filters');
  return rows.map((r) => ({ id: String(r.id), name: r.name, q: r.filters?.q ?? '', status: r.filters?.status ?? 'همه', isDefault: !!r.is_default }));
}
export async function createSavedFilter(name: string, q: string, status: string): Promise<void> {
  await api.post('/proposals/saved-filters', { name, filters: { q: q || null, status: status === 'همه' ? null : status } });
}
export async function deleteSavedFilter(id: string): Promise<void> {
  await api.del(`/proposals/saved-filters/${id}`);
}
