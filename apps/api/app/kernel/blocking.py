"""اجرای کارهای سنگینِ هم‌گام (PDF، اکسل) بیرون از حلقهٔ رویداد — v8.3.8 (ممیزی: QX-PERF-01).
Restructure phase 3: the single implementation for core and the budget module (one _PDF_POOL per process).

پیش از این WeasyPrint و openpyxl مستقیم داخل مسیرهای async اجرا می‌شدند. ساخت یک PDF چندثانیه طول
می‌کشد و در این مدت کل ورکر uvicorn هیچ درخواست دیگری (ورود، health، صفحه‌ها) را پاسخ نمی‌داد؛ با دو ورکر،
دو خروجی هم‌زمان کافی بود تا سامانه برای همه از کار بیفتد و healthcheck هم بیفتد.

  run_pdf       — یک رشتهٔ اختصاصی (WeasyPrint/Pango را هم‌زمان در چند رشته اجرا نمی‌کنیم)
  run_blocking  — استخر پیش‌فرض asyncio (اکسل، کارهای سبک‌تر)

GIL کامل آزاد نمی‌شود، ولی پایتون هر چند میلی‌ثانیه بین رشته‌ها جابه‌جا می‌شود و حلقهٔ رویداد به
درخواست‌های دیگر می‌رسد: تأخیر بالا می‌رود، اما سامانه از کار نمی‌افتد.
"""
from __future__ import annotations

import asyncio
import contextvars
import functools
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any, TypeVar

T = TypeVar("T")

_PDF_POOL = ThreadPoolExecutor(max_workers=1, thread_name_prefix="qx-pdf")


async def run_pdf(fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    # زبان درخواست (ContextVar در LangMiddleware) باید به رشتهٔ PDF برسد؛ run_in_executor برخلاف
    # asyncio.to_thread زمینه را خودش کپی نمی‌کند و PDF انگلیسی با پاورقی فارسی ساخته می‌شد.
    loop = asyncio.get_running_loop()
    ctx = contextvars.copy_context()
    return await loop.run_in_executor(_PDF_POOL, functools.partial(ctx.run, fn, *args, **kwargs))


async def run_blocking(fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    return await asyncio.to_thread(fn, *args, **kwargs)
