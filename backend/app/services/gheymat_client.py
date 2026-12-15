"""نرخ برخط ارز، طلا و سکه از «قیمت» (gheymat.online) — https://gheymat.online/price-api

  GET {base}/api/prices?quote_currency=IRT&price_source=GHEYMAT
  → { "data": [ { "symbol": "USD-IRT", "buy_price": "…", "sell_price": "…", "change": "-0.77",
                  "is_up_to_date": true, "created_at": "…", "base_currency": {…}, … }, … ] }

  • سطح رایگان بدون توکن است و سقف ۲۵۰ درخواست در روز دارد؛ همهٔ نمادها با *یک* درخواست گرفته می‌شوند و
    currency_service نتیجه را ۱۵ دقیقه کش می‌کند (۹۶ درخواست در روز، حتی با چند worker، چون کش در Redis است).
  • طرح پولی: توکن در سرآیند x-api-token (GHEYMAT_API_TOKEN).
  • قیمت‌ها به تومان (IRT) و رشته‌اند؛ اینجا به ریال تبدیل می‌شوند.
  • is_up_to_date=false یعنی قیمت کهنه است: کنار گذاشته نمی‌شود ولی علامت stale می‌گیرد.

این ماژول به Redis و تنظیمات وابسته نیست تا با یک سرور ساختگی آزموده شود."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

# نماد قیمت → کد داخلی سامانه (currency_service._DEFAULT_RATES)
SYMBOL_MAP: dict[str, str] = {
    "USD": "USD", "EUR": "EUR", "AED": "AED", "TRY": "TRY", "GBP": "GBP",
    "USDT": "USDT", "GOLD18": "GOLD_18K", "GOLDO": "GOLD_OUNCE", "SEKE": "SEKE",
}
LABELS: dict[str, str] = {
    "USD": "دلار آمریکا", "EUR": "یورو", "AED": "درهم امارات", "TRY": "لیر ترکیه", "GBP": "پوند انگلیس",
    "USDT": "تتر", "GOLD_18K": "طلای ۱۸ عیار (هر گرم)", "GOLD_OUNCE": "اونس جهانی طلا", "SEKE": "سکه امامی",
}


class GheymatError(RuntimeError):
    pass


def _num(v: Any) -> float | None:
    try:
        d = Decimal(str(v).replace(",", "").strip())
    except (InvalidOperation, ValueError):
        return None
    return float(d) if d > 0 else None


def parse_prices(payload: Any, price_field: str = "buy") -> dict[str, dict[str, Any]]:
    """پاسخ /api/prices → {کد داخلی: {rial, change, stale, at}}. ردیف خراب یا ناشناخته نادیده گرفته می‌شود."""
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise GheymatError("پاسخ قیمت قالب مورد انتظار را ندارد")
    out: dict[str, dict[str, Any]] = {}
    for r in rows:
        if not isinstance(r, dict):
            continue
        sym = str(r.get("symbol") or "")
        base, _, quote = sym.partition("-")
        if not base:
            bc = r.get("base_currency") or {}
            base = str(bc.get("symbol") or "") if isinstance(bc, dict) else ""
        if quote and quote != "IRT":
            continue
        code = SYMBOL_MAP.get(base.upper())
        if not code:
            continue
        buy, sell = _num(r.get("buy_price")), _num(r.get("sell_price"))
        price = {"buy": buy or sell, "sell": sell or buy, "mid": (buy + sell) / 2 if buy and sell else (buy or sell)}.get(price_field, buy or sell)
        if not price:
            continue
        item: dict[str, Any] = {"rial": price * 10, "change": None, "stale": r.get("is_up_to_date") is False,
                                "at": r.get("created_at")}
        try:
            item["change"] = float(str(r.get("change"))) if r.get("change") not in (None, "") else None
        except ValueError:
            item["change"] = None
        prev = out.get(code)
        if prev is None or (prev["stale"] and not item["stale"]):   # اگر نماد تکرار شد، قیمت به‌روز مقدم است
            out[code] = item
    if not out:
        raise GheymatError("هیچ قیمت قابل استفاده‌ای در پاسخ نبود")
    return out


def fetch_prices_sync(base_url: str, *, token: str = "", price_source: str = "GHEYMAT", price_field: str = "buy",
                      timeout: float = 8.0) -> dict[str, dict[str, Any]]:
    import requests
    headers = {"Accept": "application/json", "User-Agent": "QortexPlus/1.0"}
    if token:
        headers["x-api-token"] = token
    try:
        resp = requests.get(f"{base_url.rstrip('/')}/api/prices", headers=headers, timeout=timeout,
                            params={"quote_currency": "IRT", "price_source": price_source})
    except requests.RequestException as exc:
        raise GheymatError(f"ارتباط با سرویس قیمت برقرار نشد: {type(exc).__name__}") from exc
    if resp.status_code == 429:
        raise GheymatError("سقف درخواست سرویس قیمت پر شده است")
    if resp.status_code != 200:
        raise GheymatError(f"سرویس قیمت پاسخ {resp.status_code} داد")
    try:
        payload = resp.json()
    except ValueError as exc:
        raise GheymatError("پاسخ سرویس قیمت JSON نیست") from exc
    return parse_prices(payload, price_field)


async def fetch_prices(base_url: str, **kw: Any) -> dict[str, dict[str, Any]]:
    import asyncio
    return await asyncio.to_thread(fetch_prices_sync, base_url, **kw)
