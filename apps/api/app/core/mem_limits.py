"""جانشینِ درون‌حافظه‌ای Redis برای سقف درخواست و قفل حساب (v8.3.9، ممیزی QX-SEC-08).

پیش‌تر اگر Redis از کار می‌افتاد، سقف درخواست، قفل حساب و سقف سراسری «باز» می‌ماندند (fail-open) و در همان
مدت حدس رمز بی‌حد ممکن بود. حالا همان قاعده‌ها با شمارنده‌های همین فرایند ادامه می‌یابند. چون هر ورکر حافظهٔ
جدای خودش را دارد، سقف واقعی تا «سقف × تعداد ورکر» شل می‌شود — بسیار بهتر از بی‌سقف، و فقط تا Redis برگردد.
اندازه محدود است (کهنه‌ترین کلیدها کنار می‌روند) تا حمله با کلیدهای بسیار حافظه را پر نکند.
"""
from __future__ import annotations

import threading
import time
from collections import OrderedDict, deque

MAX_KEYS = 20_000
_WARN_EVERY = 60.0


class MemWindow:
    """شمارندهٔ پنجرهٔ لغزان: hit(key, window) ← تعداد درخواست‌ها در پنجره، با همین یکی."""

    def __init__(self, max_keys: int = MAX_KEYS) -> None:
        self._d: OrderedDict[str, deque[float]] = OrderedDict()
        self._max = max_keys
        self._lock = threading.Lock()

    def hit(self, key: str, window: float, now: float | None = None) -> int:
        now = time.time() if now is None else now
        with self._lock:
            q = self._d.get(key)
            if q is None:
                q = self._d[key] = deque()
                while len(self._d) > self._max:
                    self._d.popitem(last=False)
            else:
                self._d.move_to_end(key)
            while q and q[0] <= now - window:
                q.popleft()
            q.append(now)
            return len(q)

    def oldest(self, key: str) -> float | None:
        q = self._d.get(key)
        return q[0] if q else None


class MemKV:
    """کلید-مقدار با انقضا (برای قفل حساب)."""

    def __init__(self, max_keys: int = MAX_KEYS) -> None:
        self._d: OrderedDict[str, tuple[str, float]] = OrderedDict()
        self._max = max_keys
        self._lock = threading.Lock()

    def _alive(self, key: str, now: float) -> tuple[str, float] | None:
        v = self._d.get(key)
        if v is None:
            return None
        if v[1] <= now:
            self._d.pop(key, None)
            return None
        return v

    def get(self, key: str, now: float | None = None) -> str | None:
        now = time.time() if now is None else now
        with self._lock:
            v = self._alive(key, now)
            return v[0] if v else None

    def set(self, key: str, value: object, ttl: float, now: float | None = None) -> None:
        now = time.time() if now is None else now
        with self._lock:
            self._d[key] = (str(value), now + ttl)
            self._d.move_to_end(key)
            while len(self._d) > self._max:
                self._d.popitem(last=False)

    def incr(self, key: str, ttl: float, now: float | None = None) -> int:
        """یکی بیشتر؛ انقضا از نخستین شمارش (همان INCR + EXPIRE در Redis)."""
        now = time.time() if now is None else now
        with self._lock:
            v = self._alive(key, now)
            n = int(v[0]) + 1 if v else 1
            exp = v[1] if v else now + ttl
            self._d[key] = (str(n), exp)
            self._d.move_to_end(key)
            while len(self._d) > self._max:
                self._d.popitem(last=False)
            return n

    def expire(self, key: str, ttl: float, now: float | None = None) -> None:
        now = time.time() if now is None else now
        with self._lock:
            v = self._alive(key, now)
            if v:
                self._d[key] = (v[0], now + ttl)

    def delete(self, *keys: str) -> None:
        with self._lock:
            for k in keys:
                self._d.pop(k, None)

    def count_prefix(self, prefix: str, now: float | None = None) -> int:
        now = time.time() if now is None else now
        with self._lock:
            return sum(1 for k, (_, exp) in self._d.items() if k.startswith(prefix) and exp > now)


WINDOWS = MemWindow()
KV = MemKV()
_last_warn = [0.0]


def warn_fallback(logger, what: str) -> None:
    """یک خطای ERROR در هر دقیقه برای هر فرایند — تا پایش ببیند، بی‌آن‌که لاگ را پر کند."""
    now = time.time()
    if now - _last_warn[0] >= _WARN_EVERY:
        _last_warn[0] = now
        logger.error(f"ردیس در دسترس نیست — {what} با شمارندهٔ درون‌حافظه‌ای ادامه یافت (نه بی‌سقف)")
