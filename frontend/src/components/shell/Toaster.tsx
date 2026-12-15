'use client';
import { useAppStore } from '@/lib/store/app-store';
import { Icon } from '@/components/ui/Icon';

export function Toaster() {
  const toasts = useAppStore((s) => s.toasts);
  const dismiss = useAppStore((s) => s.dismissToast);
  if (!toasts.length) return null;
  return (
    <div className="fixed z-[60] flex flex-col gap-2 max-w-[92vw]"
      style={{ insetInlineStart: 16, bottom: 16 }} role="status" aria-live="polite">
      {toasts.map((t) => {
        const tone = t.type === 'success' ? 'success' : t.type === 'error' ? 'danger' : 'accent';
        return (
          <div key={t.id} className="glass-strong p-2 flex items-center gap-2 animate-in text-sm"
            style={{ borderInlineStartWidth: 3, borderInlineStartColor: `rgb(var(--${tone}))`, minWidth: 260 }}>
            <span style={{ color: `rgb(var(--${tone}))` }}>
              <Icon name={t.type === 'success' ? 'check' : t.type === 'error' ? 'alert' : 'info'} size={16} />
            </span>
            <span className="flex-1 min-w-0">{t.msg}</span>
            <button onClick={() => dismiss(t.id)} className="btn btn-ghost btn-icon btn-sm" aria-label="بستن"><Icon name="x" size={14} /></button>
          </div>
        );
      })}
    </div>
  );
}
