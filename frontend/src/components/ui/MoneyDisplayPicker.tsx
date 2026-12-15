'use client';
/* کورتکس پلاس — انتخاب ارز و واحد نمایش مبالغ (به ازای هر کاربر).
   مثل «نمایش مبالغ بر حسب» دموی طرح تجاری (detailDisplayCurrency)، با واحدهای ریال/هزار/میلیون/میلیارد. */
import { useAppStore } from '@/lib/store/app-store';
import { useI18n } from '@/lib/i18n';
import { SCALES, displayCurrencies, moneyUnitLabel, useMoneyDisplay, type ScaleKey } from '@/lib/money-display';
import { Icon } from './Icon';

export function MoneyDisplayPicker({ compact = false }: { compact?: boolean }) {
  const d = useMoneyDisplay();
  const { lang } = useI18n();
  const session = useAppStore((s) => s.session);
  const commit = useAppStore((s) => s.commit);
  const set = (patch: { currency?: string; scale?: ScaleKey }) => {
    if (!session) return;
    commit((db) => {
      db.moneyDisplay = { ...(db.moneyDisplay ?? {}), [session.userId]: { currency: d.currency, scale: d.scale, ...patch } };
    });
  };
  const list = displayCurrencies();
  /* «هزار یورو»، «میلیون دلار» — نام فارسی ارز، نه کد لاتین (پیش‌تر «هزار EUR» نشان می‌داد) */
  const scaleName = (k: ScaleKey, cur: string) => moneyUnitLabel(lang, { currency: cur, scale: k });
  return (
    <div className="flex items-center gap-1 flex-wrap" aria-label={lang === 'fa' ? 'ارز و واحد نمایش مبالغ' : 'Display currency and unit'}>
      {!compact && <Icon name="currency" size={15} className="text-muted" />}
      <select className="input" style={{ width: 'auto', padding: '4px 8px', fontSize: 13 }} value={d.currency}
        aria-label={lang === 'fa' ? 'ارز نمایش' : 'Currency'} onChange={(e) => set({ currency: e.target.value })}>
        {list.map((c) => <option key={c.code} value={c.code}>{lang === 'fa' ? c.name : (c.nameEn || c.code)}</option>)}
      </select>
      <select className="input" style={{ width: 'auto', padding: '4px 8px', fontSize: 13 }} value={d.scale}
        aria-label={lang === 'fa' ? 'واحد نمایش' : 'Unit'} onChange={(e) => set({ scale: e.target.value as ScaleKey })}>
        {SCALES.map((s) => <option key={s.key} value={s.key}>{scaleName(s.key, d.currency)}</option>)}
      </select>
    </div>
  );
}
