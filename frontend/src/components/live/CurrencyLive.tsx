'use client';
/* نرخ ارز در حالت api — از سرور (GET /analytics/currency/rates).
   نسخهٔ محلی مستقیم از مرورگر به سرویس بیرونی با کلید API درخواست می‌زد؛ در تولید CSP
   (connect-src 'self') جلویش را می‌گیرد و کلید هم در مرورگر لو می‌رفت. منبع و کلید نرخ روی سرور است:
   منبع پیش‌فرض: gheymat.online (هر ۱۵ دقیقه، app/services/gheymat_client.py). */
import { useEffect, useState } from 'react';
import { Badge, Card, Note, SectionTitle, Table } from '@/components/ui';
import { T } from '@/components/ui/T';
import { useI18n } from '@/lib/i18n';
import { PageHeader } from '@/components/shell/PageHeader';
import { ApiError, api } from '@/lib/api/client';
import { fmt, fmtDec, toFaDigits, toJalali } from '@/lib/format';

interface RateInfo {
  rates: Record<string, { rate: number; label: string; change?: number | null; stale?: boolean }>;
  updated_at: string; source: { fx: string; gold: string; name?: string | null };
}

export function CurrencyLive() {
  const [info, setInfo] = useState<RateInfo | null>(null);
  const [error, setError] = useState('');
  const { lang, t } = useI18n();
  useEffect(() => { api.get<RateInfo>('/analytics/currency/rates').then(setInfo).catch((e) => setError((e as ApiError).message)); }, []);
  return (
    <div className="grid gap-3">
      <PageHeader icon="currency" title="نرخ ارز و طلا" sub="مرجع تبدیل ارزی در طرح‌ها" />
      {error && <Note tone="danger">{error}</Note>}
      {info && info.source.fx === 'default' && (
        <Note tone="warning"><T>منبع نرخ زنده فعال نیست؛ نرخ‌های پیش‌فرض نشان داده می‌شود.</T></Note>
      )}
      <Card>
        <SectionTitle icon="currency" title="نرخ‌ها (ریال)"
          sub={info ? `${info.source.name ? `${t('منبع:')} ${t(info.source.name)} · ` : ''}${toJalali(info.updated_at)} ${new Date(info.updated_at).toLocaleTimeString(lang === 'en' ? 'en-GB' : 'fa-IR', { hour: '2-digit', minute: '2-digit' })}` : ''} />
        {!info ? <div className="skeleton" style={{ height: 120 }} /> : (
          <Table head={['ارز', 'نرخ', 'تغییر ۲۴ ساعته', 'وضعیت']}>
            {Object.entries(info.rates).map(([k, v]) => (
              <tr key={k} data-testid={`rate-${k}`}>
                <td>{t(v.label)}</td>
                <td className="num">{v.rate ? fmt(Math.round(v.rate)) : '—'}</td>
                <td className="num" style={{ color: v.change ? (v.change > 0 ? 'rgb(var(--success))' : 'rgb(var(--danger))') : undefined }}>
                  {v.change != null ? `${toFaDigits(fmtDec(v.change, 2))}٪` : '—'}
                </td>
                <td>{v.stale ? <Badge tone="warning">قدیمی</Badge> : <Badge tone="success">به‌روز</Badge>}</td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
    </div>
  );
}
