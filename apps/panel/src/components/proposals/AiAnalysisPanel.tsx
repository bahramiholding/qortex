'use client';
/* زبانهٔ «تحلیل هوشمند» صفحهٔ طرح (CORE-AI-01 / FE-AI-01).
   حالت سرور: POST /ai/{id}/analyze/full — هوش مصنوعی اگر کلید OPENAI_API_KEY تنظیم شده باشد، وگرنه تحلیل
   قاعده‌محور سرور (app/services/ai_rules.py). حالت نمایشی: همان قواعد در مرورگر (lib/proposals/ai-rules.ts).
   هر دو یک شکل JSON دارند؛ برچسب منبع همیشه نشان داده می‌شود تا کاربر بداند تحلیل از کجا آمده است. */
import { useCallback, useEffect, useState } from 'react';
import { Badge, Button, Card, Empty, Note, SectionTitle, Table } from '@/components/ui';
import { T } from '@/components/ui/T';
import { Gauge } from '@/components/charts';
import { DATA_MODE, api, ApiError } from '@/lib/api/client';
import { analyzeAll, factsFromKpis, type AnalysisKind } from '@/lib/proposals/ai-rules';
import { toFaDigits } from '@/lib/format';

type Analyses = Partial<Record<AnalysisKind, any>>;
interface Result { analyses: Analyses; source: 'openai' | 'rule_based_fallback' | 'mixed'; fromCache: boolean }

const LEVEL_TONE: Record<string, 'success' | 'warning' | 'danger' | 'default'> = {
  'کم': 'success', low: 'success', 'متوسط': 'warning', medium: 'warning', 'زیاد': 'danger', high: 'danger', 'بحرانی': 'danger', critical: 'danger',
};
const toneOf = (lv?: string) => LEVEL_TONE[String(lv ?? '').trim().toLowerCase()] ?? 'default';
const PRIORITY_TONE: Record<string, 'danger' | 'warning' | 'default'> = { 'فوری': 'danger', urgent: 'danger', immediate: 'danger', 'کوتاه‌مدت': 'warning', 'short-term': 'warning' };
const FORCES: [string, string][] = [
  ['competitive_rivalry', 'رقابت میان رقبا'], ['supplier_power', 'قدرت تأمین‌کنندگان'], ['buyer_power', 'قدرت خریداران'],
  ['threat_of_substitutes', 'تهدید جایگزین‌ها'], ['threat_of_new_entrants', 'تهدید ورود رقبای تازه'],
];
const RISK_GROUPS: [string, string][] = [
  ['financial_risks', 'مالی'], ['market_risks', 'بازار'], ['operational_risks', 'عملیاتی'], ['regulatory_risks', 'قانونی'],
];
const IMPROVE_GROUPS: [string, string][] = [
  ['financial_improvements', 'مالی'], ['operational_improvements', 'عملیاتی'], ['strategic_improvements', 'راهبردی'],
];
const list = (v: unknown): any[] => (Array.isArray(v) ? v : []);

export function AiAnalysisPanel({ proposalId, title, kpis, wizard }: { proposalId: string; title: string; kpis: any; wizard: any }) {
  const [res, setRes] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [ml, setMl] = useState<any>(null);

  const load = useCallback(async (force = false) => {
    setBusy(true); setError('');
    try {
      if (DATA_MODE !== 'api') {
        if (!kpis) throw new Error('برای تحلیل، محاسبات مالی طرح باید کامل باشد.');
        setRes({ analyses: analyzeAll(factsFromKpis(kpis, wizard, title)), source: 'rule_based_fallback', fromCache: false });
        return;
      }
      const r = await api.post<{ analyses: Record<string, { result: any; source: string; from_cache: boolean }> }>(
        `/ai/${proposalId}/analyze/full`, undefined, { query: { force_refresh: force } });
      // امتیاز آمادگی سرمایه‌گذاری (مدل امتیازدهی بانکی سرور — /analytics/{id}/predict)
      try { setMl(await api.post<any>(`/analytics/${proposalId}/predict`)); } catch { setMl(null); }
      const entries = Object.entries(r.analyses ?? {});
      const sources = new Set(entries.map(([, v]) => v.source));
      setRes({
        analyses: Object.fromEntries(entries.map(([k, v]) => [k, v.result])) as Analyses,
        source: sources.size === 1 ? ([...sources][0] as Result['source']) : 'mixed',
        fromCache: entries.every(([, v]) => v.from_cache),
      });
    } catch (e) {
      setError(e instanceof ApiError ? e.message : e instanceof Error ? e.message : String(e));
    } finally { setBusy(false); }
  }, [proposalId, kpis, wizard, title]);

  useEffect(() => { void load(false); }, [load]);

  if (error) return <Card><Empty icon="alert" title="تحلیل انجام نشد" hint={error} action={<Button onClick={() => load(false)}><T>تلاش دوباره</T></Button>} /></Card>;
  if (!res) return <Card><Empty icon="sparkles" title="در حال تحلیل طرح…" /></Card>;

  const ex = res.analyses.executive_summary ?? {};
  const sw = res.analyses.swot ?? {};
  const rk = res.analyses.risk ?? {};
  const mk = res.analyses.market_analysis ?? {};
  const im = res.analyses.improvement_suggestions ?? {};
  const score = Number(ex.viability_score ?? 0);

  return (
    <div className="grid gap-3">
      <Card>
        <div className="flex items-center gap-2 flex-wrap">
          <Badge tone={res.source === 'openai' ? 'accent' : 'default'} dot>
            {res.source === 'openai' ? 'تحلیل هوش مصنوعی' : res.source === 'mixed' ? 'هوش مصنوعی و قاعده‌محور' : 'تحلیل قاعده‌محور (بدون هوش مصنوعی)'}
          </Badge>
          {res.fromCache && <Badge><T>از حافظهٔ موقت</T></Badge>}
          <div className="flex-1" />
          <Button size="sm" variant="soft" icon="refresh" loading={busy} onClick={() => load(true)}><T>تحلیل دوباره</T></Button>
        </div>
        {res.source !== 'openai' && (
          <div className="mt-2"><Note tone="info"><T>این تحلیل از روی شاخص‌های مالی طرح و قواعد استاندارد ارزیابی ساخته شده است.</T></Note></div>
        )}
      </Card>

      {ml && (
        <Card>
          <SectionTitle icon="gauge" title="امتیاز آمادگی سرمایه‌گذاری" sub="مدل امتیازدهی سرور بر پایهٔ معیارهای بانکی" />
          <div className="flex items-center gap-3 flex-wrap">
            <Gauge value={Number(ml.score ?? 0)} size={120} tone={Number(ml.score) >= 70 ? 'success' : Number(ml.score) >= 50 ? 'warning' : 'danger'} />
            <div className="min-w-0 flex-1 grid gap-1">
              <div className="flex gap-1 flex-wrap items-center">
                <span className="text-xl font-extrabold num">{toFaDigits(Math.round(Number(ml.score ?? 0)))}</span>
                {ml.label && <Badge tone="accent">{ml.label}</Badge>}
                {ml.bankability && <Badge>{ml.bankability}</Badge>}
              </div>
              <div className="grid gap-1" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))' }}>
                {Object.entries(ml.breakdown ?? {}).map(([k, v]: [string, any]) => (
                  <div key={k} className="text-xs"><span className="text-muted">{v.label}</span> <span className="num font-bold">{toFaDigits(Math.round(v.score))}/{toFaDigits(v.max)}</span></div>
                ))}
              </div>
            </div>
          </div>
          {list(ml.risk_flags).length > 0 && <ul className="mt-2 grid gap-1 list-disc ps-5 text-sm">{list(ml.risk_flags).map((x, i) => <li key={i}>{x}</li>)}</ul>}
        </Card>
      )}

      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(320px, 100%), 1fr))' }}>
        <Card>
          <SectionTitle icon="sparkles" title="خلاصهٔ اجرایی" />
          <div className="flex items-center gap-3 flex-wrap">
            <Gauge value={score} size={130} tone={score >= 75 ? 'success' : score >= 50 ? 'warning' : 'danger'} />
            <div className="min-w-0 flex-1">
              <div className="text-2xl font-extrabold num">{toFaDigits(score)}<span className="text-sm text-muted"> / {toFaDigits(100)}</span></div>
              <Badge tone={score >= 75 ? 'success' : score >= 50 ? 'warning' : 'danger'}>{ex.viability_label ?? '—'}</Badge>
            </div>
          </div>
          {ex.project_overview && <p className="mt-2">{ex.project_overview}</p>}
          {ex.investment_highlight && <p className="text-muted text-sm">{ex.investment_highlight}</p>}
          <ul className="mt-2 grid gap-1 list-disc ps-5">{list(ex.financial_highlights).map((h, i) => <li key={i}>{h}</li>)}</ul>
          {ex.conclusion && <p className="mt-2 font-bold">{ex.conclusion}</p>}
        </Card>

        <Card>
          <SectionTitle icon="target" title="تحلیل SWOT" />
          <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(2, minmax(0, 1fr))' }}>
            {([['strengths', 'نقاط قوت', 'success'], ['weaknesses', 'نقاط ضعف', 'danger'], ['opportunities', 'فرصت‌ها', 'accent'], ['threats', 'تهدیدها', 'warning']] as const).map(([k, lbl, tone]) => (
              <div key={k} className="glass p-2 rounded-xl min-w-0">
                <Badge tone={tone}>{lbl}</Badge>
                <ul className="mt-1 grid gap-1 list-disc ps-4 text-sm">{list(sw[k]).map((x, i) => <li key={i}>{typeof x === 'string' ? x : JSON.stringify(x)}</li>)}</ul>
              </div>
            ))}
          </div>
          {sw.recommendation && <p className="mt-2 text-sm"><b><T>توصیه:</T></b> {sw.recommendation}</p>}
        </Card>
      </div>

      <Card>
        <SectionTitle icon="shield" title="ریسک‌ها" action={<div className="flex gap-1 items-center">
          <Badge tone={toneOf(rk.risk_level)}>{rk.risk_level ?? '—'}</Badge>
          <span className="num text-sm">{toFaDigits(rk.risk_score ?? 0)} / {toFaDigits(10)}</span>
        </div>} />
        <Table head={['دسته', 'ریسک', 'احتمال', 'اثر', 'راه کاهش']} empty={<Empty title="ریسکی فهرست نشده است" />}>
          {RISK_GROUPS.flatMap(([k, lbl]) => list(rk[k]).map((r, i) => (
            <tr key={`${k}${i}`}>
              <td className="table-nowrap">{lbl}</td>
              <td><b>{r.title}</b><div className="text-muted text-xs">{r.description}</div></td>
              <td><Badge tone={toneOf(r.probability)}>{r.probability}</Badge></td>
              <td><Badge tone={toneOf(r.impact)}>{r.impact}</Badge></td>
              <td className="text-sm">{r.mitigation}</td>
            </tr>
          )))}
        </Table>
        {rk.summary && <p className="mt-2 text-sm">{rk.summary}</p>}
      </Card>

      <div className="grid gap-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(320px, 100%), 1fr))' }}>
        <Card>
          <SectionTitle icon="trend" title="تحلیل بازار (پنج نیروی پورتر)" />
          {mk.target_market && <p className="text-sm">{mk.target_market}</p>}
          <Table head={['نیرو', 'سطح', 'توضیح']}>
            {FORCES.map(([k, lbl]) => {
              const f = mk.porters_five_forces?.[k] ?? {};
              return <tr key={k}><td className="table-nowrap">{lbl}</td><td><Badge tone={toneOf(f.level)}>{f.level ?? '—'}</Badge></td><td className="text-sm">{f.analysis ?? ''}</td></tr>;
            })}
          </Table>
          {mk.pricing_analysis && <p className="mt-2 text-sm"><b><T>قیمت‌گذاری:</T></b> {mk.pricing_analysis}</p>}
          {list(mk.marketing_recommendations).length > 0 && <ul className="mt-1 grid gap-1 list-disc ps-5 text-sm">{list(mk.marketing_recommendations).map((x, i) => <li key={i}>{x}</li>)}</ul>}
        </Card>

        <Card>
          <SectionTitle icon="zap" title="پیشنهادهای بهبود" />
          <Table head={['حوزه', 'پیشنهاد', 'اثر انتظاری', 'اولویت']}>
            {IMPROVE_GROUPS.flatMap(([k, lbl]) => list(im[k]).map((s, i) => (
              <tr key={`${k}${i}`}>
                <td className="table-nowrap">{lbl}</td><td>{s.suggestion}</td><td className="text-sm text-muted">{s.expected_impact}</td>
                <td><Badge tone={PRIORITY_TONE[String(s.priority ?? '').toLowerCase()] ?? 'default'}>{s.priority}</Badge></td>
              </tr>
            )))}
          </Table>
          {list(im.critical_actions).length > 0 && <>
            <div className="mt-2 font-bold text-sm"><T>اقدام‌های حیاتی</T></div>
            <ul className="grid gap-1 list-disc ps-5 text-sm">{list(im.critical_actions).map((x, i) => <li key={i}>{x}</li>)}</ul>
          </>}
          {list(im.quick_wins).length > 0 && <>
            <div className="mt-2 font-bold text-sm"><T>اقدام‌های سریع</T></div>
            <ul className="grid gap-1 list-disc ps-5 text-sm">{list(im.quick_wins).map((x, i) => <li key={i}>{x}</li>)}</ul>
          </>}
        </Card>
      </div>
    </div>
  );
}
