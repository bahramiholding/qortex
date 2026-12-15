'use client';
/* زبانهٔ «اسناد» صفحهٔ طرح (CORE-DOC-01).
   حالت سرور: /documents (بارگذاری با همان بازرسی سرور — سقف حجم، فهرست سفید قالب، بررسی امضای فایل؛
   فقط طرح همین سازمان؛ ناظر بارگذاری نمی‌کند؛ حذف فقط بارگذارنده یا مدیر). دانلود با توکن خوانده و به
   فایل تبدیل می‌شود چون پیوند ساده هدر Authorization نمی‌فرستد.
   حالت نمایشی: همان سیاست در مرورگر (lib/upload-limits › proposal) و ذخیرهٔ dataURL در وضعیت محلی. */
import { useCallback, useEffect, useRef, useState } from 'react';
import { Badge, Button, Card, Empty, Note, SectionTitle, Table } from '@/components/ui';
import { T } from '@/components/ui/T';
import { API_BASE, DATA_MODE, api, ensureAccessToken } from '@/lib/api/client';
import { acceptOf, humanSize, uploadProfile, validateUpload } from '@/lib/upload-limits';
import { saveBlob } from '@/lib/api/report-service';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { fromNow, toFaDigits } from '@/lib/format';
import { formatLang } from '@/lib/format';

interface Doc { id: string; name: string; mime: string; size: number; category: string; byId?: string | null; byName?: string | null; at: string; dataUrl?: string }

const CATEGORIES: [string, string][] = [
  ['proposal_attachment', 'پیوست طرح'], ['contract', 'قرارداد'], ['license', 'مجوز'], ['certificate', 'گواهی'], ['general', 'عمومی'],
];
const catLabel = (k: string) => CATEGORIES.find(([x]) => x === k)?.[1] ?? k;

export function DocumentsPanel({ proposalId, canUpload }: { proposalId: string; canUpload: boolean }) {
  const profile = uploadProfile('proposal');
  const session = useAppStore((s) => s.session);
  const scope = useLocalScope();
  const commit = useAppStore((s) => s.commit);
  const localDocs = useAppStore((s) => s.db.proposalDocuments);
  const toast = useAppStore((s) => s.toast);
  const [serverDocs, setServerDocs] = useState<Doc[] | null>(null);
  const [category, setCategory] = useState('proposal_attachment');
  const [busy, setBusy] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const isAdmin = session?.role === 'org_admin' || session?.role === 'super_admin';

  const reload = useCallback(async () => {
    if (DATA_MODE !== 'api') return;
    try {
      const r = await api.get<{ items: any[] }>('/documents/', { proposal_id: proposalId, page_size: 100 });
      setServerDocs(r.items.map((d) => ({ id: d.id, name: d.original_filename, mime: d.mime_type, size: d.file_size_bytes,
        category: d.category, byId: d.uploaded_by, byName: d.uploaded_by_name, at: d.created_at })));
    } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); setServerDocs([]); }
  }, [proposalId, toast]);
  useEffect(() => { void reload(); }, [reload]);

  const docs: Doc[] = DATA_MODE === 'api'
    ? (serverDocs ?? [])
    : ((localDocs ?? []) as any[]).filter((d) => d.proposalId === proposalId);

  const upload = async (files: FileList | null) => {
    if (!files?.length) return;
    const picked = Array.from(files);
    for (let i = 0; i < picked.length; i++) {
      const err = validateUpload(picked[i], 'proposal', i);
      if (err) { toast(err, 'error'); return; }
    }
    setBusy(true);
    try {
      for (const f of picked) {
        if (DATA_MODE === 'api') {
          const form = new FormData();
          form.append('file', f); form.append('proposal_id', proposalId); form.append('category', category);
          await api.upload('/documents/upload', form);
        } else {
          const dataUrl = await new Promise<string>((res, rej) => { const r = new FileReader(); r.onload = () => res(String(r.result)); r.onerror = rej; r.readAsDataURL(f); });
          commit((d) => {
            d.proposalDocuments = [...(d.proposalDocuments ?? []), { id: `doc${Date.now()}${Math.round(Math.random() * 1e4)}`, proposalId,
              name: f.name, mime: f.type, size: f.size, category, byId: scope.userId, byName: session?.name ?? '', at: new Date().toISOString(), dataUrl }];
          });
        }
      }
      toast(picked.length > 1 ? 'اسناد بارگذاری شدند.' : 'سند بارگذاری شد.', 'success');
      await reload();
    } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
    finally { setBusy(false); if (input.current) input.current.value = ''; }
  };

  const download = async (d: Doc) => {
    try {
      if (DATA_MODE !== 'api') {
        const blob = await (await fetch(d.dataUrl!)).blob();
        saveBlob(blob, d.name); return;
      }
      const at = await ensureAccessToken();
      const res = await fetch(`${API_BASE}/documents/${d.id}/download`, { headers: { 'X-Lang': formatLang(), ...(at ? { Authorization: `Bearer ${at}` } : {}) } });
      if (!res.ok) throw new Error('دانلود سند ناموفق بود.');
      saveBlob(await res.blob(), d.name);
    } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
  };

  const remove = async (d: Doc) => {
    if (!window.confirm('این سند حذف شود؟')) return;
    try {
      if (DATA_MODE === 'api') { await api.del(`/documents/${d.id}`); await reload(); }
      else commit((db) => { db.proposalDocuments = (db.proposalDocuments ?? []).filter((x: any) => x.id !== d.id); });
      toast('سند حذف شد.', 'success');
    } catch (e) { toast(e instanceof Error ? e.message : String(e), 'error'); }
  };

  const mine = (d: Doc) => !!d.byId && (d.byId === scope.userId || d.byId === session?.userId);

  return (
    <Card>
      <SectionTitle icon="paperclip" title="اسناد طرح" sub={`حداکثر ${toFaDigits(profile.maxFiles)} فایل در هر بار، هر فایل تا ${humanSize(profile.maxBytes)} — PDF، CSV، PNG، JPG`}
        action={canUpload ? <div className="flex gap-1 items-center flex-wrap">
          <select className="select" value={category} onChange={(e) => setCategory(e.target.value)} aria-label="نوع سند">
            {CATEGORIES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
          </select>
          <input ref={input} type="file" multiple hidden accept={acceptOf(profile)} onChange={(e) => upload(e.target.files)} />
          <Button size="sm" variant="primary" icon="upload" loading={busy} onClick={() => input.current?.click()}><T>بارگذاری سند</T></Button>
        </div> : undefined} />
      {!canUpload && <Note tone="info"><T>نقش شما فقط اجازهٔ دیدن و دانلود اسناد را می‌دهد.</T></Note>}
      <Table head={['نام فایل', 'نوع', 'حجم', 'بارگذاری', '']} empty={<Empty icon="paperclip" title="سندی پیوست نشده است" hint="پیش‌فاکتور، مجوز، قرارداد یا هر مدرک پشتیبان طرح را اینجا بارگذاری کنید." />}>
        {docs.map((d) => (
          <tr key={d.id}>
            <td className="min-w-0"><span className="en" dir="auto">{d.name}</span></td>
            <td><Badge>{catLabel(d.category)}</Badge></td>
            <td className="num table-nowrap">{humanSize(d.size)}</td>
            <td className="text-sm text-muted table-nowrap">{d.byName ? `${d.byName} · ` : ''}{fromNow(d.at)}</td>
            <td className="table-nowrap">
              <div className="flex gap-1">
                <Button size="sm" variant="soft" icon="download" onClick={() => download(d)}><T>دانلود</T></Button>
                {(mine(d) || isAdmin) && <Button size="sm" variant="ghost" icon="trash" onClick={() => remove(d)} aria-label="حذف سند" />}
              </div>
            </td>
          </tr>
        ))}
      </Table>
    </Card>
  );
}
