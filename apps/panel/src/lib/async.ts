/* کورتکس پلاس — الگوهای جریان درخواست بدون RxJS.

   در Angular این‌ها با RxJS نوشته می‌شوند (switchMap، debounceTime، distinctUntilChanged). کنسول
   React است و کتابخانهٔ جریان ندارد؛ همان معنا اینجا با چند تابع کوچک و قابل آزمون پیاده شده:

   latestOnly  ≈ switchMap         — درخواست تازه، درخواست قبلی را لغو می‌کند (AbortController)
                                      و پاسخ کهنه هرگز روی داده نمی‌نشیند (شمارهٔ نوبت).
   debounce    ≈ debounceTime      — تا مکث کاربر صبر می‌کند؛ فقط آخرین مقدار فرستاده می‌شود.
   distinct    ≈ distinctUntilChanged — مقدار تکراری (با مقایسهٔ JSON) دوباره پردازش نمی‌شود.

   این فایل به React وابسته نیست تا آزمون node بتواند معنایش را بسنجد (tests/async.test.mjs). */

export type Cancelled = { cancelled: true };
export const isCancelled = (x: unknown): x is Cancelled => !!x && typeof x === 'object' && (x as Cancelled).cancelled === true;

/** هر فراخوانی تازه، قبلی را لغو می‌کند؛ نتیجهٔ فراخوانیِ جایگزین‌شده «cancelled» است. */
export function latestOnly<A extends unknown[], R>(fn: (signal: AbortSignal, ...args: A) => Promise<R>) {
  let seq = 0;
  let ctrl: AbortController | null = null;
  const run = async (...args: A): Promise<R | Cancelled> => {
    ctrl?.abort();
    const mine = ++seq;
    const c = new AbortController();
    ctrl = c;
    try {
      const out = await fn(c.signal, ...args);
      return mine === seq ? out : { cancelled: true };
    } catch (e) {
      if (mine !== seq || c.signal.aborted) return { cancelled: true };
      throw e;
    }
  };
  run.cancel = () => { ctrl?.abort(); seq++; };
  return run;
}

/** فقط آخرین فراخوانی پس از `ms` میلی‌ثانیه سکوت اجرا می‌شود. */
export function debounce<A extends unknown[]>(fn: (...args: A) => void, ms: number) {
  let t: ReturnType<typeof setTimeout> | undefined;
  const d = (...args: A) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
  d.flush = (...args: A) => { clearTimeout(t); fn(...args); };
  d.cancel = () => clearTimeout(t);
  return d;
}

/** فقط وقتی مقدار واقعاً عوض شد صدا می‌زند (مقایسهٔ ساختاری). */
export function distinct<T>(fn: (v: T) => void, eq: (a: T, b: T) => boolean = (a, b) => JSON.stringify(a) === JSON.stringify(b)) {
  let has = false;
  let last: T;
  return (v: T) => {
    if (has && eq(last, v)) return;
    has = true; last = v;
    fn(v);
  };
}

/* ── به‌روزرسانی خوش‌بینانه با برگشت (optimistic mutation + rollback) ─────────────
   تغییر فوراً روی دادهٔ محلی اعمال می‌شود؛ اگر سرور رد کرد، دقیقاً همان عکس قبلی برمی‌گردد و
   خطا به فراخواننده می‌رسد. پاسخ سرور (اگر برگشت) جایگزین مقدار خوش‌بینانه می‌شود — عدد سرور مرجع است. */
export async function optimistic<S, R>(opts: {
  get: () => S;
  set: (s: S) => void;
  apply: (s: S) => S;
  commit: () => Promise<R>;
  reconcile?: (s: S, server: R) => S;
}): Promise<R> {
  const before = opts.get();
  opts.set(opts.apply(before));
  try {
    const server = await opts.commit();
    if (opts.reconcile) opts.set(opts.reconcile(opts.get(), server));
    return server;
  } catch (e) {
    opts.set(before);
    throw e;
  }
}

/** FE-SYNC-04 — برگشت دقیق: اگر از لحظهٔ این تغییر، تغییر تازه‌تری نیامده، دادهٔ محلی دقیقاً به عکس قبل از
    تغییر برمی‌گردد (نه فقط «هرچه سرور بعداً بدهد»)؛ اگر تغییر تازه‌تری آمده، آن را دور نمی‌ریزد. */
export function rollbackTarget<T>(current: T, after: T, before: T): T | null {
  return current === after ? before : null;
}
