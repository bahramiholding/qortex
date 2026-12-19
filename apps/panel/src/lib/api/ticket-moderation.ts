'use client';
/* ناظران تیکت و گزارش تخلف (v1.5 — پیش‌تر فقط روی سرور بودند و کنسول صدایشان نمی‌زد).
   POST/GET/DELETE /tickets/{id}/watchers · POST/GET/PATCH /tickets/abuse-reports */
import { api } from './client';

export interface Watcher { userId: string; fullName: string }
export interface AbuseReport { id: string; ticketId: string; messageId: string | null; reason: string; description: string | null; status: string; createdAtISO: string }

export const ABUSE_REASONS: [string, string][] = [
  ['profanity', 'توهین یا ناسزا'], ['harassment', 'آزار و مزاحمت'], ['spam', 'هرزنامه'], ['bad_data', 'دادهٔ نادرست یا گمراه‌کننده'], ['other', 'سایر'],
];
export const ABUSE_STATUS: Record<string, string> = { open: 'باز', reviewed: 'بررسی‌شده', actioned: 'اقدام‌شده', dismissed: 'ردشده' };

export async function listWatchers(ticketId: string): Promise<Watcher[]> {
  return (await api.get<any[]>(`/tickets/${ticketId}/watchers`)).map((w) => ({ userId: String(w.user_id), fullName: w.full_name }));
}
export async function addWatcher(ticketId: string, userId: string): Promise<void> {
  await api.post(`/tickets/${ticketId}/watchers`, undefined, { query: { watcher_user_id: userId } });
}
export async function removeWatcher(ticketId: string, userId: string): Promise<void> {
  await api.del(`/tickets/${ticketId}/watchers/${userId}`);
}
export async function reportAbuse(ticketId: string, reason: string, description: string, messageId?: string | null): Promise<void> {
  await api.post('/tickets/abuse-reports', { ticket_id: ticketId, message_id: messageId ?? null, reason, description: description.trim() || null });
}
export async function listAbuseReports(orgId?: string | null): Promise<AbuseReport[]> {
  const rows = await api.get<any[]>('/tickets/abuse-reports', orgId ? { org_id: orgId } : undefined);
  return rows.map((r) => ({ id: String(r.id), ticketId: String(r.ticket_id), messageId: r.message_id ?? null, reason: r.reason,
    description: r.description ?? null, status: r.status, createdAtISO: r.created_at }));
}
export async function reviewAbuseReport(id: string, status: 'reviewed' | 'actioned' | 'dismissed', note?: string): Promise<void> {
  await api.patch(`/tickets/abuse-reports/${id}`, { status, note: note ?? null });
}
