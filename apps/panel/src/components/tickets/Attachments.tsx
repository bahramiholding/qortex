'use client';
/* پیوست تیکت — انتخاب پیش از ارسال، و نمایش پس از ارسال.

   دو کامپوننت جداست چون دو چیز متفاوت‌اند: یکی فایل‌های محلیِ هنوز
   نفرستاده را نشان می‌دهد (که مرورگر خودش دارد)، دیگری فایل‌های روی
   سرور را (که باید با توکن گرفته شوند).

   تصویرها پیش‌نمایش می‌گیرند چون در تیکت پشتیبانی، بیشتر پیوست‌ها
   اسکرین‌شات خطا هستند و بازکردن هر کدام در تب جدید، خواندن گفتگو را
   قطع می‌کند. بقیهٔ فرمت‌ها فقط نشان و نام و حجم می‌گیرند. */
import { useEffect, useRef, useState } from 'react';
import { Button, Icon } from '@/components/ui';
import { useI18n } from '@/lib/i18n';
import { bytes, toFaDigits } from '@/lib/format';
import { downloadAttachment, useAttachmentUrl } from '@/lib/api/attachment-store';
import {
  ATTACH_ACCEPT, ATTACH_HINT, ATTACH_MAX_FILES, isImage, validateAttachment,
  type TicketAttachment,
} from '@/lib/api/ticket-service';

/* ── انتخاب فایل پیش از ارسال ───────────────────────── */
export function AttachmentPicker({ files, onChange, disabled }: {
  files: File[];
  onChange: (files: File[]) => void;
  disabled?: boolean;
}) {
  const { t, lang } = useI18n();
  const inputRef = useRef<HTMLInputElement>(null);
  const [error, setError] = useState('');

  const add = (picked: FileList | null) => {
    if (!picked?.length) return;
    setError('');
    const next = [...files];
    for (const f of Array.from(picked)) {
      const problem = validateAttachment(f, next.length);
      if (problem) { setError(problem); break; }
      // فایل تکراری (همان نام و همان حجم) دوباره اضافه نشود
      if (next.some((x) => x.name === f.name && x.size === f.size)) continue;
      next.push(f);
    }
    onChange(next);
  };

  const remove = (idx: number) => {
    setError('');
    onChange(files.filter((_, i) => i !== idx));
  };

  return (
    <div className="grid gap-1">
      <div className="flex items-center gap-2 flex-wrap">
        <Button size="sm" variant="soft" icon="paperclip" disabled={disabled || files.length >= ATTACH_MAX_FILES}
          onClick={() => { setError(''); inputRef.current?.click(); }}>
          {t('افزودن فایل یا تصویر')}
        </Button>
        <span className="text-faint" style={{ fontSize: 11 }}>
          {t('تصویر، PDF، Word، Excel، PowerPoint، متن — حداکثر')}{' '}
          {lang === 'fa' ? toFaDigits(t(ATTACH_HINT)) : t(ATTACH_HINT)}
        </span>
      </div>

      {files.length > 0 && (
        <ul className="flex gap-1 flex-wrap" style={{ listStyle: 'none', padding: 0, margin: 0 }}>
          {files.map((f, i) => (
            <li key={`${f.name}-${f.size}-${i}`} className="glass-sm flex items-center gap-1"
              style={{ padding: '4px 8px', borderRadius: 8 }}>
              <Icon name={isImage(f.type) ? 'eye' : 'file'} size={14} />
              <span className="text-xs truncate" style={{ maxWidth: 180 }} title={f.name}>{f.name}</span>
              <span className="text-faint" style={{ fontSize: 10 }}>{bytes(f.size)}</span>
              <button type="button" onClick={() => remove(i)} disabled={disabled}
                aria-label={t('حذف فایل')} title={t('حذف فایل')}
                style={{ border: 'none', background: 'none', cursor: 'pointer', padding: 0, display: 'grid' }}>
                <Icon name="x" size={13} />
              </button>
            </li>
          ))}
        </ul>
      )}

      {error && <span role="alert" style={{ fontSize: 11, color: 'rgb(var(--danger))' }}>{error}</span>}

      <input ref={inputRef} type="file" hidden multiple accept={ATTACH_ACCEPT}
        onChange={(e) => {
          add(e.target.files);
          // پاک‌کردن مقدار تا انتخاب دوبارهٔ همان فایل هم onChange بدهد
          e.target.value = '';
        }} />
    </div>
  );
}

/* ── نمایش پیوست‌های ذخیره‌شده ───────────────────────── */
function ImageAttachment({ ticketId, att }: { ticketId: string; att: TicketAttachment }) {
  const { t } = useI18n();
  const remote = useAttachmentUrl(att.dataUrl ? '' : ticketId, att.dataUrl ? '' : att.id);
  const { url, loading, failed } = att.dataUrl ? { url: att.dataUrl, loading: false, failed: false } : remote;
  const [zoom, setZoom] = useState(false);

  /* بستن نمای بزرگ با Escape — بدون این، تنها راه خروج کلیک روی
     پس‌زمینه بود و با صفحه‌کلید اصلاً بسته نمی‌شد. */
  useEffect(() => {
    if (!zoom) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setZoom(false); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [zoom]);

  if (failed) return <FileAttachment ticketId={ticketId} att={att} />;

  return (
    <>
      <button type="button" onClick={() => url && setZoom(true)}
        className="glass-sm" title={att.filename} aria-label={att.filename}
        style={{ padding: 3, borderRadius: 10, cursor: url ? 'zoom-in' : 'progress', border: 'none' }}>
        {url ? (
          <img src={url} alt={att.filename}
            style={{ display: 'block', maxWidth: 160, maxHeight: 120, borderRadius: 7, objectFit: 'cover' }} />
        ) : (
          <span className="grid place-items-center text-muted" style={{ width: 160, height: 90 }}>
            <Icon name={loading ? 'loader' : 'file'} size={20} className={loading ? 'animate-spin' : ''} />
          </span>
        )}
      </button>

      {zoom && url && (
        <div onClick={() => setZoom(false)} role="dialog" aria-modal="true" aria-label={att.filename}
          style={{
            position: 'fixed', inset: 0, zIndex: 90, background: 'rgba(0,0,0,.72)',
            display: 'grid', placeItems: 'center', padding: 24, cursor: 'zoom-out',
          }}>
          <img src={url} alt={att.filename}
            style={{ maxWidth: '92vw', maxHeight: '86vh', borderRadius: 12 }} />
          <span className="text-xs" style={{ color: '#fff', marginTop: 8 }}>
            {att.filename} — {t('برای بستن کلیک کنید')}
          </span>
        </div>
      )}
    </>
  );
}

function FileAttachment({ ticketId, att }: { ticketId: string; att: TicketAttachment }) {
  const { t } = useI18n();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  return (
    <button type="button" className="glass-sm flex items-center gap-2"
      style={{ padding: '6px 10px', borderRadius: 9, cursor: 'pointer', border: 'none', textAlign: 'start' }}
      title={t('دانلود')} disabled={busy}
      onClick={async () => {
        if (att.dataUrl) {   // حالت محلی: محتوا همین‌جاست
          const a = document.createElement('a');
          a.href = att.dataUrl; a.download = att.filename; document.body.appendChild(a); a.click(); a.remove();
          return;
        }
        setBusy(true);
        const ok = await downloadAttachment(ticketId, att.id, att.filename);
        setFailed(!ok);
        setBusy(false);
      }}>
      <Icon name={busy ? 'loader' : 'download'} size={15} className={busy ? 'animate-spin' : ''} />
      <span className="grid" style={{ minWidth: 0 }}>
        <span className="text-xs truncate" style={{ maxWidth: 200 }}>{att.filename}</span>
        <span className="text-faint" style={{ fontSize: 10 }}>
          {failed ? t('دریافت نشد — دوباره تلاش کنید') : bytes(att.sizeBytes)}
        </span>
      </span>
    </button>
  );
}

export function AttachmentList({ ticketId, attachments }: {
  ticketId: string; attachments: TicketAttachment[];
}) {
  if (!attachments.length) return null;
  return (
    <div className="flex gap-1 flex-wrap mt-2">
      {attachments.map((a) => (
        isImage(a.mimeType)
          ? <ImageAttachment key={a.id} ticketId={ticketId} att={a} />
          : <FileAttachment key={a.id} ticketId={ticketId} att={a} />
      ))}
    </div>
  );
}
