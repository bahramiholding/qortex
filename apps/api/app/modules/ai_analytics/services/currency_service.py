
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.core.config import settings
from app.core.logging import get_logger
from app.core.redis import CacheService

logger = get_logger(__name__)
_cache = CacheService(prefix="currency_v2")

GRAMS_PER_TROY_OUNCE = 31.1034768
KARAT_18_PURITY = 18 / 24

_DEFAULT_RATES: dict[str, float] = {
    "IRR": 1.0,
    "IRT": 0.1,
    "USD": 1 / 1_870_000,
    "EUR": 1 / 2_030_000,
    "TRY": 1 / 46_000,
    "AED": 1 / 509_000,
    "GBP": 1 / 2_370_000,
    "GOLD_OUNCE": 1 / (2_400 * 1_870_000),
    "GOLD_18K": 1 / (2_400 * 1_870_000 / GRAMS_PER_TROY_OUNCE * KARAT_18_PURITY),
    "USDT": 1 / 1_880_000,
    "SEKE": 1 / 1_350_000_000,
}

SUPPORTED_CURRENCIES = set(_DEFAULT_RATES.keys())
_GOLD_KEYS = {"GOLD_OUNCE", "GOLD_18K", "SEKE"}


class CurrencyService:

    async def get_rates(self, base: str = "IRR") -> dict[str, float]:
        cache_key = f"rates:{base}"
        cached = await _cache.get(cache_key)
        if cached:
            return cached

        rates = await self._fetch_rates(base)
        ttl = (int(getattr(settings, "price_cache_ttl", 900)) if getattr(settings, "price_provider", "gheymat") == "gheymat"
               else settings.exchange_rate_cache_ttl)
        await _cache.set(cache_key, rates, ttl=ttl)
        return rates

    async def convert(
        self,
        amount: float,
        from_currency: str,
        to_currency: str,
    ) -> float:
        if from_currency == to_currency:
            return amount
        if from_currency not in SUPPORTED_CURRENCIES:
            raise ValueError(f"ارز '{from_currency}' پشتیبانی نمی‌شود")
        if to_currency not in SUPPORTED_CURRENCIES:
            raise ValueError(f"ارز '{to_currency}' پشتیبانی نمی‌شود")

        rates = await self.get_rates("IRR")

        if from_currency == "IRR":
            amount_in_irr = amount
        else:
            rate_from = rates.get(from_currency, _DEFAULT_RATES.get(from_currency, 1))
            amount_in_irr = amount / rate_from

        if to_currency == "IRR":
            return amount_in_irr

        rate_to = rates.get(to_currency, _DEFAULT_RATES.get(to_currency, 1))
        return amount_in_irr * rate_to

    async def convert_proposal_kpis(
        self,
        kpis: dict[str, Any],
        from_currency: str,
        to_currency: str,
    ) -> dict[str, Any]:
        if from_currency == to_currency:
            return kpis

        monetary_fields = {
            "npv", "total_investment", "total_fixed_assets",
            "total_fixed_investment", "working_capital",
            "revenue_at_full_capacity", "total_cost_at_full_capacity",
            "net_profit_at_full_capacity", "bep_revenue",
            "pre_operation_costs", "annual_depreciation",
        }

        converted = dict(kpis)
        for field in monetary_fields:
            val = kpis.get(field)
            if val is not None and isinstance(val, (int, float)):
                converted[field] = await self.convert(val, from_currency, to_currency)

        converted["_currency"] = to_currency
        converted["_converted_at"] = datetime.now(UTC).isoformat()
        return converted

    async def _fetch_rates(self, base: str) -> dict[str, float]:
        if getattr(settings, "price_provider", "gheymat") == "gheymat":
            irr_rates = await self._fetch_gheymat()
        else:
            fx_rates = await self._fetch_fx_rates()
            gold_rates = await self._fetch_gold_price()
            irr_rates = {**fx_rates, **gold_rates}

        if base != "IRR":
            base_rate = irr_rates.get(base, 1.0)
            return {k: v / base_rate for k, v in irr_rates.items()}
        return irr_rates

    async def gheymat_snapshot(self) -> dict[str, Any] | None:
        """آخرین پاسخ موفق قیمت (با کش ۱۵ دقیقه‌ای و نسخهٔ پشتیبان سه‌روزه) — برای نمایش منبع و زمان."""
        snap = await _cache.get("gheymat:snapshot")
        if snap:
            return snap
        await self._fetch_gheymat()
        return await _cache.get("gheymat:snapshot") or await _cache.get("gheymat:snapshot:last")

    async def _fetch_gheymat(self) -> dict[str, float]:
        """نرخ برخط از gheymat.online با یک درخواست برای همهٔ نمادها. شکست → آخرین پاسخ سالم (تا ۳ روز)
        و در نبودش نرخ پیش‌فرض؛ پس از شکست ۵ دقیقه دوباره تلاش نمی‌شود تا سقف روزانهٔ سطح رایگان نسوزد."""
        from app.services.gheymat_client import GheymatError, fetch_prices
        defaults = dict(_DEFAULT_RATES)
        if await _cache.get("gheymat:backoff"):
            last = await _cache.get("gheymat:snapshot:last")
            return {**defaults, **(last or {}).get("rates", {})}
        try:
            prices = await fetch_prices(settings.gheymat_api_url, token=settings.gheymat_api_token,
                                        price_source=settings.gheymat_price_source,
                                        price_field=settings.gheymat_price_field)
        except (GheymatError, Exception) as exc:  # noqa: BLE001 — هر خطای شبکه/قالب همین مسیر را دارد
            logger.warning(f"gheymat price fetch failed: {exc}")
            await _cache.set("gheymat:backoff", 1, ttl=300)
            last = await _cache.get("gheymat:snapshot:last")
            return {**defaults, **(last or {}).get("rates", {})}
        rates = {code: 1.0 / p["rial"] for code, p in prices.items() if p.get("rial")}
        snap = {"rates": rates, "meta": prices, "fetched_at": datetime.now(UTC).isoformat()}
        ttl = int(getattr(settings, "price_cache_ttl", 900))
        await _cache.set("gheymat:snapshot", snap, ttl=ttl)
        await _cache.set("gheymat:snapshot:last", snap, ttl=86400 * 3)
        return {**defaults, **rates}

    async def _fetch_fx_rates(self) -> dict[str, float]:
        if not settings.exchange_rate_api_key:
            logger.warning("EXCHANGE_RATE_API_KEY (کلید Navasan) تنظیم نشده — از نرخ پیش‌فرض استفاده می‌شود")
            return {k: v for k, v in _DEFAULT_RATES.items() if k not in _GOLD_KEYS}

        NAVASAN_SYMBOL_MAP = {"USD": "usd_sell", "EUR": "eur_sell", "TRY": "try_sell", "AED": "aed_sell", "GBP": "gbp_sell"}

        try:
            import httpx
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    "http://api.navasan.tech/latest/",
                    params={"api_key": settings.exchange_rate_api_key},
                )
                resp.raise_for_status()
                data = resp.json()

                irr_rates: dict[str, float] = {"IRR": 1.0, "IRT": 0.1}
                for currency, symbol in NAVASAN_SYMBOL_MAP.items():
                    entry = data.get(symbol)
                    if not entry or "value" not in entry:
                        raise ValueError(f"نماد '{symbol}' در پاسخ Navasan یافت نشد")
                    price_toman = float(str(entry["value"]).replace(",", ""))
                    price_rial = price_toman * 10
                    irr_rates[currency] = 1.0 / price_rial

                logger.info("نرخ ارز (بازار آزاد) از Navasan دریافت شد")
                await _cache.set("rates:IRR:fx:stale", irr_rates, ttl=86400 * 3)
                return irr_rates

        except Exception as exc:
            logger.warning(
                f"خطا در دریافت نرخ ارز از Navasan: {exc} — از کش قدیمی یا پیش‌فرض استفاده می‌شود"
            )
            old_cache = await _cache.get("rates:IRR:fx:stale")
            if old_cache:
                return old_cache
            return {k: v for k, v in _DEFAULT_RATES.items() if k not in _GOLD_KEYS}

    async def _fetch_gold_price(self) -> dict[str, float]:
        if not settings.metals_api_key:
            logger.warning("METALS_API_KEY تنظیم نشده — از نرخ پیش‌فرض طلا استفاده می‌شود")
            return {k: v for k, v in _DEFAULT_RATES.items() if k in _GOLD_KEYS}

        try:
            import httpx
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(
                    settings.metals_api_url,
                    params={"access_key": settings.metals_api_key, "base": "USD", "symbols": "XAU"},
                )
                resp.raise_for_status()
                data = resp.json()
                if not data.get("success", True):
                    raise ValueError("متلز-API خطا برگرداند")

                xau_per_usd = data.get("rates", {}).get("XAU")
                if not xau_per_usd:
                    raise ValueError("فیلد XAU در پاسخ متلز-API یافت نشد")
                ounce_price_usd = 1 / xau_per_usd if xau_per_usd < 1 else xau_per_usd

                fx = await self._fetch_fx_rates()
                usd_to_irr = 1 / fx.get("USD", _DEFAULT_RATES["USD"])
                ounce_price_irr = ounce_price_usd * usd_to_irr

                return {
                    "GOLD_OUNCE": 1 / ounce_price_irr,
                    "GOLD_18K": 1 / (ounce_price_irr / GRAMS_PER_TROY_OUNCE * KARAT_18_PURITY),
                }
        except Exception as exc:
            logger.warning(f"خطا در دریافت نرخ طلا: {exc} — از نرخ پیش‌فرض/کش استفاده می‌شود")
            old_cache = await _cache.get("rates:IRR:gold:stale")
            if old_cache:
                return old_cache
            return {k: v for k, v in _DEFAULT_RATES.items() if k in _GOLD_KEYS}

    def _get_defaults(self, base: str) -> dict[str, float]:
        if base == "IRR":
            return dict(_DEFAULT_RATES)
        base_rate = _DEFAULT_RATES.get(base, 1.0)
        return {k: v / base_rate for k, v in _DEFAULT_RATES.items()}

    async def get_rate_info(self) -> dict[str, Any]:
        rates = await self.get_rates("IRR")
        provider = getattr(settings, "price_provider", "gheymat")
        meta: dict[str, Any] = {}
        updated = datetime.now(UTC).isoformat()
        live = False
        if provider == "gheymat":
            snap = await _cache.get("gheymat:snapshot") or await _cache.get("gheymat:snapshot:last")
            if snap:
                meta, updated, live = snap.get("meta") or {}, snap.get("fetched_at") or updated, True
        from app.services.gheymat_client import LABELS
        order = ["USD", "EUR", "AED", "TRY", "USDT", "GOLD_18K", "SEKE", "GOLD_OUNCE"]
        out: dict[str, Any] = {}
        for code in order:
            r = rates.get(code)
            if not r:
                continue
            m = meta.get(code) or {}
            out[code] = {"rate": 1 / r, "label": LABELS.get(code, code), "change": m.get("change"),
                         "stale": bool(m.get("stale")) if m else not live, "at": m.get("at")}
        src = "gheymat" if live else ("navasan" if provider == "navasan" and settings.exchange_rate_api_key else "default")
        return {
            "base": "IRR",
            "rates": out,
            "updated_at": updated,
            "source": {
                "fx": src,
                "gold": src if src == "gheymat" else ("metals-api" if settings.metals_api_key else "default"),
                "name": "قیمت (gheymat.online)" if src == "gheymat" else None,
            },
        }


currency_service = CurrencyService()
