'use client';
import { T } from '@/components/ui/T';
import { useEffect, useState } from 'react';
import { fmt, fmtDateTime, toFaDigits } from '@/lib/format';
import { Icon } from '@/components/ui/Icon';
import { useSiteLang } from './SiteChrome';

interface Rate { code: string; name: string; rialRate: number; change?: number | null; stale?: boolean }

export function CurrencyTicker({ codes }: { codes: string[] }) {
  const [rates, setRates] = useState<Rate[] | null>(null);
  const [meta, setMeta] = useState<{ source: string; updatedAt: string; providerName?: string | null } | null>(null);
  const isFa = (useSiteLang()?.lang ?? 'fa') === 'fa';

  useEffect(() => {
    let alive = true;
    const load = () => fetch(`/api/public/rates?codes=${codes.join(',')}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => { if (alive && d) { setRates(d.rates); setMeta({ source: d.source, updatedAt: d.updatedAt, providerName: d.providerName }); } })
      .catch(() => {});
    load();
    const id = setInterval(load, 15 * 60 * 1000);  // هم‌راستا با کش سرور
    return () => { alive = false; clearInterval(id); };
  }, [codes]);

  if (!rates) return <div className="glass p-3"><div className="skeleton" style={{ height: 90 }} /></div>;
  if (!rates.length) return null;

  return (
    <div className="glass p-2">
      <div className="grid gap-1">
        {rates.map((r) => (
          <div key={r.code} className="flex items-center justify-between gap-2 py-1"
            style={{ borderBottom: '1px solid rgb(var(--line) / .5)' }}>
            <span className="flex items-center gap-2 min-w-0">
              <span className="badge en num">{r.code}</span>
              <span className="text-sm truncate">{r.name}</span>
              {r.stale && <span className="text-xs" style={{ color: 'rgb(var(--warning))' }}>{isFa ? 'قدیمی' : 'stale'}</span>}
            </span>
            <span className="flex items-center gap-1 shrink-0">
              <span className="num font-bold">{isFa ? toFaDigits(fmt(r.rialRate)) : fmt(r.rialRate, 'en')}</span>
              <span className="text-xs text-muted"><T>ریال</T></span>
              {r.change != null && r.change !== 0 && (
                <span className="text-xs num" style={{ color: r.change > 0 ? 'rgb(var(--success))' : 'rgb(var(--danger))' }}>
                  <Icon name={r.change > 0 ? 'arrowUp' : 'arrowDown'} size={11} />{isFa ? toFaDigits(Math.abs(r.change)) : Math.abs(r.change)}
                </span>
              )}
            </span>
          </div>
        ))}
      </div>
      {meta && (
        <div className="text-xs text-muted mt-1">
          {/* بازدیدکننده جزئیات پیکربندی سرور را نمی‌بیند؛ نرخ پنل یا سرویس بیرونی هر دو «به‌روزرسانی» است */}
          {meta.source === 'api' || meta.source === 'panel'
            ? (isFa ? 'به‌روزرسانی خودکار' : 'Updated automatically')
            : (isFa ? 'آخرین به‌روزرسانی' : 'Last updated')}
          {' · '}{fmtDateTime(meta.updatedAt, isFa ? 'fa' : 'en')}
          {meta.providerName ? <>{' · '}{isFa ? 'منبع: ' : 'Source: '}{meta.providerName}</> : null}
        </div>
      )}
    </div>
  );
}
