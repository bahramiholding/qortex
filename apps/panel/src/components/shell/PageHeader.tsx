'use client';
import type { ReactNode } from 'react';
import { Icon } from '@/components/ui/Icon';
import { useT } from '@/lib/i18n';

export function PageHeader({ icon, title, sub, action }: { icon?: string; title: string; sub?: string; action?: ReactNode }) {
  const t = useT();
  return (
    <div className="flex items-start justify-between gap-2 flex-wrap">
      <div className="flex items-center gap-2 min-w-0">
        {icon && <span className="grid place-items-center rounded-md shrink-0" style={{ width: 38, height: 38, background: 'rgb(var(--accent) / .14)', color: 'rgb(var(--accent-2))' }}><Icon name={icon} size={20} /></span>}
        <div className="min-w-0">
          <h1 className="text-xl font-extrabold truncate">{t(title)}</h1>
          {sub && <p className="text-sm text-muted">{t(sub)}</p>}
        </div>
      </div>
      {action}
    </div>
  );
}
