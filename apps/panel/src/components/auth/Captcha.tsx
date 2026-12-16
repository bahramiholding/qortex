'use client';
/* سؤال امنیتی (کپچا) — سرور آن را در ثبت‌نام، درخواست کد پیامکی و ورود پس از
   چند تلاش ناموفق اجباری می‌کند (apps/api/app/routers/auth_security.py › require_captcha).

   هر توکن فقط یک بار سنجیده می‌شود، پس پس از هر ارسالِ ناموفق باید سؤال تازه
   گرفت: والد با تغییر `nonce` این کار را می‌کند. */
import { useCallback, useEffect, useId, useRef, useState } from 'react';
import { Button, Field, Input } from '@/components/ui';
import { api, ApiError } from '@/lib/api/client';
import { isCaptchaPayload, type CaptchaPayload } from '@/lib/api/captcha';
import { useT } from '@/lib/i18n';

export interface CaptchaValue { token: string; answer: string }


export function Captcha({ nonce = 0, onChange }: { nonce?: number; onChange: (v: CaptchaValue | null) => void }) {
  const [q, setQ] = useState<CaptchaPayload | null>(null);
  const t = useT();
  const [answer, setAnswer] = useState('');
  const [err, setErr] = useState('');
  const [loading, setLoading] = useState(false);
  const fieldId = useId();
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);

  /* ۵۰۲/۵۰۳/۵۰۴ یا قطع شبکه معمولاً یعنی سرویس در حال راه‌اندازی دوباره است —
     چند بار با فاصلهٔ فزاینده دوباره تلاش می‌کنیم تا کاربر سؤال خالی نبیند. */
  const load = useCallback(async () => {
    setErr(''); setAnswer(''); onChange(null); setLoading(true);
    const waits = [0, 1500, 3000, 6000];
    for (let i = 0; i < waits.length; i++) {
      if (waits[i]) await new Promise((r) => setTimeout(r, waits[i]));
      if (!alive.current) return;
      try {
        const r = await api.get<unknown>('/auth/captcha', undefined, { anonymous: true });
        if (!alive.current) return;
        // پاسخِ بی‌سؤال مثل قطعیِ موقت: دوباره تلاش، و در پایان پیام روشن (نه جعبهٔ خالی)
        if (!isCaptchaPayload(r)) throw new ApiError(502, null);
        setQ(r); setLoading(false);
        return;
      } catch (e) {
        const st = e instanceof ApiError ? e.status : 0;
        const transient = st === 0 || st === 502 || st === 503 || st === 504;
        if (!transient || i === waits.length - 1) {
          if (!alive.current) return;
          setQ(null); setLoading(false);
          setErr(st === 429
            ? 'درخواست زیاد بود؛ یک دقیقه بعد دکمهٔ تازه‌سازی را بزنید.'
            : 'سؤال امنیتی بارگذاری نشد؛ دکمهٔ تازه‌سازی را بزنید.');
          return;
        }
      }
    }
    // onChange عمداً در وابستگی‌ها نیست تا هر رندرِ والد سؤال تازه نگیرد
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => { void load(); }, [load, nonce]);

  return (
    <Field label="سؤال امنیتی" error={err || undefined} hint="برای جلوگیری از ربات‌ها — حاصل را با رقم وارد کنید">
      <div className="flex items-center gap-2">
        {q?.image ? (
          /* v8.4.2: سؤال تصویری (سرور متن نمی‌فرستد) */
          <img src={q.image} alt={t('سؤال امنیتی')} data-testid="captcha-image" width={168} height={51}
            className="glass-sm" style={{ width: 168, maxWidth: '46vw', height: 'auto', aspectRatio: '230 / 70', userSelect: 'none', flex: 'none' }} draggable={false} />
        ) : (
          <span className="glass-sm px-3 py-2 font-bold" dir="ltr" data-testid="captcha-question"
            style={{ minWidth: 110, textAlign: 'center', userSelect: 'none' }}>
            {q?.question ?? (loading ? '…' : '⚠')}
          </span>
        )}
        <Input id={`captcha-${fieldId}`} name="captcha_answer" autoComplete="off"
          value={answer} inputMode="numeric" maxLength={4} ltr required aria-label="پاسخ سؤال امنیتی"
          data-testid="captcha-answer"
          onChange={(e) => {
            // ارقام عربی (٠-٩) هم پذیرفته شوند — بعضی صفحه‌کلیدهای گوشی آن‌ها را می‌فرستند و پیش‌تر پاک می‌شدند؛
            // سرور (int پایتون) هر سه نوع رقم را می‌خواند.
            const v = e.target.value.replace(/[^0-9۰-۹٠-٩]/g, '');
            setAnswer(v);
            onChange(q && v ? { token: q.token, answer: v } : null);
          }} />
        <Button type="button" variant="ghost" size="sm" icon="refresh" aria-label="سؤال تازه" data-testid="captcha-refresh"
          disabled={loading} onClick={() => void load()} />
      </div>
    </Field>
  );
}
