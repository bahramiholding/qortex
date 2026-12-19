'use client';
import { T } from '@/components/ui/T';
import { Suspense, useMemo, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import { Badge, Card, Empty, Table } from '@/components/ui';
import { PageHeader } from '@/components/shell/PageHeader';
import { BcgMatrix, ChartFrame, HBar, VBar } from '@/components/charts';
import { useAppStore, useLocalScope } from '@/lib/store/app-store';
import { bcgQuadrant, BCG_LABEL, type BcgQuadrant } from '@/lib/engine/finance';
import { fmt, fmtDec, toFaDigits, fmtPct } from '@/lib/format';

interface BcgItem { name: string; growthRate: number; relativeShare: number; invest: number; quadrant: BcgQuadrant }

function CompareInner() {
  const params = useSearchParams();
  const db = useAppStore((s) => s.db);
  const scope = useLocalScope();   // شناسهٔ محلی، نه شناسهٔ سرور — app-store.ts › useLocalScope
  const ids = (params.get('ids') ?? '').split(',').filter(Boolean);
  const all = (db.proposals ?? []).filter((p: any) => p.orgId === scope.orgId);
  const [picked, setPicked] = useState<string[]>(ids.length ? ids : all.slice(0, 3).map((p: any) => p.id));
  const items = all.filter((p: any) => picked.includes(p.id));

  /* تایپ صریح: db.proposals از نوع any است، پس items هم any می‌شود و
     بدون این، پارامتر callbackهای پایین implicit any می‌گیرند. */
  const bcg = useMemo<BcgItem[]>(() => items.map((p: any) => {
    const q = bcgQuadrant(p.growthRate ?? 0, p.marketShare ?? 0, p.competitorMaxShare ?? 0);
    return { name: p.title, growthRate: p.growthRate ?? 0, relativeShare: q.relativeShare, invest: p.invest ?? 0, quadrant: q.quadrant };
  }), [items]);

  if (!all.length) return <Card><Empty title="طرحی برای مقایسه نیست" /></Card>;

  return (
    <div className="grid gap-3">
      <PageHeader icon="trend" title="مقایسهٔ طرح‌ها" sub="حداقل دو طرح را انتخاب کنید" />
      <Card>
        <div className="flex gap-1 flex-wrap">
          {all.map((p: any) => {
            const on = picked.includes(p.id);
            return (
              <button key={p.id} className={`btn btn-sm ${on ? 'btn-primary' : ''}`}
                onClick={() => setPicked((s) => (on ? s.filter((x) => x !== p.id) : [...s, p.id]))}>{p.title}</button>
            );
          })}
        </div>
      </Card>

      {items.length < 2 ? <Card><Empty title="حداقل دو طرح انتخاب کنید" /></Card> : (
        <>
          <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(320px, 100%), 1fr))' }}>
            <ChartFrame title="مقایسهٔ NPV" sub="میلیون ریال" height={240}>
              <HBar data={items.map((p: any) => ({ name: p.title, value: p.npv }))} unit="میلیون ریال" height={220} />
            </ChartFrame>
            <ChartFrame title="IRR و نقطهٔ سربه‌سر" sub="درصد" height={240}>
              <VBar height={220} data={items.map((p: any) => ({ name: p.title, IRR: p.irr, 'سربه‌سر': p.bep }))}
                series={[{ key: 'IRR', label: 'IRR' }, { key: 'سربه‌سر', label: 'سربه‌سر' }]} unit="٪" />
            </ChartFrame>
          </div>

          <ChartFrame title="ماتریس BCG" sub="محور افقی: سهم نسبی بازار · محور عمودی: نرخ رشد · اندازه: سرمایه‌گذاری" height={360}>
            <BcgMatrix items={bcg} />
          </ChartFrame>

          <Card>
            <Table nowrapHead head={['شاخص', ...items.map((p: any) => p.title)]}>
              {[
                ['NPV (میلیون ریال)', (p: any) => toFaDigits(fmt(p.npv))],
                ['IRR', (p: any) => fmtPct(p.irr)],
                ['نقطهٔ سربه‌سر', (p: any) => fmtPct(p.bep)],
                ['سرمایه‌گذاری (میلیون ریال)', (p: any) => toFaDigits(fmt(p.invest))],
                ['NPV به ازای سرمایه', (p: any) => toFaDigits(fmtDec((p.npv / (p.invest || 1)), 2))],
                ['وضعیت', (p: any) => p.status],
              ].map(([label, fn]: any) => (
                <tr key={label}>
                  <td className="font-semibold">{label}</td>
                  {items.map((p: any) => <td key={p.id} className="num">{fn(p)}</td>)}
                </tr>
              ))}
              <tr>
                <td className="font-semibold"><T>جایگاه BCG</T></td>
                {bcg.map((b) => <td key={b.name}><Badge tone={b.quadrant === 'star' ? 'success' : b.quadrant === 'dog' ? 'danger' : 'warning'}>{BCG_LABEL[b.quadrant]}</Badge></td>)}
              </tr>
            </Table>
          </Card>
        </>
      )}
    </div>
  );
}
export default function ComparePage() { return <Suspense fallback={<Card><div className="skeleton" style={{ height: 200 }} /></Card>}><CompareInner /></Suspense>; }
