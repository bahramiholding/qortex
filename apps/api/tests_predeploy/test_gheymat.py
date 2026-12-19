"""نرخ برخط از gheymat.online — کد واقعی در برابر شبیه‌ساز همان پاسخ مستند (https://gheymat.online/price-api)."""
import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import ClassVar
from urllib.parse import parse_qs, urlparse

import pytest

from app.services import gheymat_client as g

ROWS = [
    {"symbol": "USD-IRT", "price_source": {"symbol": "GHEYMAT"}, "buy_price": "105250.00000000", "sell_price": "104900.00000000",
     "change": "-0.77", "is_up_to_date": True, "created_at": "2026-11-17T11:00:00.000000Z"},
    {"symbol": "EUR-IRT", "buy_price": "121400.00000000", "sell_price": "121000.00000000", "change": "0.31", "is_up_to_date": True,
     "created_at": "2026-11-17T11:00:00Z"},
    {"symbol": "GOLD18-IRT", "buy_price": "9870000.00000000", "sell_price": "9850000.00000000", "change": "1.2", "is_up_to_date": False,
     "created_at": "2026-11-17T09:00:00Z"},
    {"symbol": "SEKE-IRT", "buy_price": "118500000", "sell_price": "118000000", "change": "", "is_up_to_date": True, "created_at": "x"},
    {"symbol": "USDT-IRT", "buy_price": "106000", "sell_price": "0", "is_up_to_date": True},
    {"symbol": "BTC-USDT", "buy_price": "91000", "sell_price": "90900", "is_up_to_date": True},     # واحد غیر تومان → نادیده
    {"symbol": "DOGE-IRT", "buy_price": "40000", "sell_price": "39000", "is_up_to_date": True},     # نماد ناشناخته → نادیده
    {"symbol": "AED-IRT", "buy_price": "abc", "sell_price": None, "is_up_to_date": True},          # قیمت خراب → نادیده
]


class Fake(BaseHTTPRequestHandler):
    mode: ClassVar[str] = "ok"
    seen: ClassVar[list] = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urlparse(self.path)
        Fake.seen.append({"path": u.path, "q": {k: v[0] for k, v in parse_qs(u.query).items()},
                          "token": self.headers.get("x-api-token")})
        if Fake.mode == "429":
            return self._send(429, b'{"message":"Too Many Attempts."}')
        if Fake.mode == "500":
            return self._send(500, b"oops")
        if Fake.mode == "html":
            return self._send(200, b"<html>maintenance</html>")
        if Fake.mode == "empty":
            return self._send(200, b'{"data": []}')
        self._send(200, json.dumps({"data": ROWS}).encode())

    def _send(self, code, body):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture(scope="module")
def srv():
    s = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_address[1]}"
    s.shutdown()


@pytest.fixture(autouse=True)
def reset():
    Fake.mode = "ok"
    Fake.seen.clear()


def test_parse_toman_to_rial_and_flags():
    p = g.parse_prices({"data": ROWS})
    assert set(p) == {"USD", "EUR", "GOLD_18K", "SEKE", "USDT"}
    assert p["USD"]["rial"] == 1_052_500 and p["USD"]["change"] == -0.77 and p["USD"]["stale"] is False
    assert p["GOLD_18K"]["stale"] is True, "is_up_to_date=false → کهنه علامت بخورد"
    assert p["SEKE"]["change"] is None and p["USDT"]["rial"] == 1_060_000
    assert g.parse_prices({"data": ROWS}, "sell")["USD"]["rial"] == 1_049_000
    assert g.parse_prices({"data": ROWS}, "mid")["USD"]["rial"] == 1_050_750


def test_duplicate_symbol_prefers_fresh():
    rows = [dict(ROWS[0], buy_price="1", is_up_to_date=False), ROWS[0]]
    assert g.parse_prices({"data": rows})["USD"]["rial"] == 1_052_500


@pytest.mark.parametrize("bad", [None, [], {"data": None}, {"data": []}, {"data": [{"symbol": "DOGE-IRT", "buy_price": "1"}]}])
def test_bad_payload_raises(bad):
    with pytest.raises(g.GheymatError):
        g.parse_prices(bad)


def test_fetch_one_request_with_documented_params(srv):
    p = g.fetch_prices_sync(srv)
    assert len(Fake.seen) == 1 and Fake.seen[0]["path"] == "/api/prices"
    assert Fake.seen[0]["q"] == {"quote_currency": "IRT", "price_source": "GHEYMAT"} and Fake.seen[0]["token"] is None
    assert p["EUR"]["rial"] == 1_214_000
    g.fetch_prices_sync(srv, token="plan-token")
    assert Fake.seen[-1]["token"] == "plan-token", "طرح پولی: توکن در x-api-token"


@pytest.mark.parametrize("mode,msg", [("429", "سقف"), ("500", "500"), ("html", "JSON"), ("empty", "قیمت")])
def test_fetch_errors_are_gheymat_errors(srv, mode, msg):
    Fake.mode = mode
    with pytest.raises(g.GheymatError) as e:
        g.fetch_prices_sync(srv)
    assert msg in str(e.value)


def test_unreachable_is_gheymat_error():
    with pytest.raises(g.GheymatError):
        g.fetch_prices_sync("http://127.0.0.1:9", timeout=1)


class MemCache:
    def __init__(self):
        self.d = {}

    async def get(self, k):
        return self.d.get(k)

    async def set(self, k, v, ttl=None):
        self.d[k] = json.loads(json.dumps(v))

    async def delete(self, k):
        self.d.pop(k, None)


@pytest.fixture
def cs(monkeypatch, srv):
    cur = pytest.importorskip("app.services.currency_service")
    from app.core.config import settings
    mem = MemCache()
    monkeypatch.setattr(cur, "_cache", mem)
    for k, v in {"price_provider": "gheymat", "gheymat_api_url": srv, "gheymat_api_token": "",
                 "gheymat_price_source": "GHEYMAT", "gheymat_price_field": "buy", "price_cache_ttl": 900}.items():
        monkeypatch.setattr(settings, k, v, raising=False)
    return cur.CurrencyService(), mem


def test_service_uses_live_prices_caches_and_falls_back(cs):
    svc, mem = cs
    info = asyncio.run(svc.get_rate_info())
    assert info["source"]["fx"] == "gheymat" and info["source"]["name"]
    assert round(info["rates"]["USD"]["rate"]) == 1_052_500 and info["rates"]["GOLD_18K"]["stale"] is True
    assert info["rates"]["SEKE"]["label"] == "سکه امامی"
    n = len(Fake.seen)
    asyncio.run(svc.get_rate_info())
    assert len(Fake.seen) == n, "در بازهٔ کش درخواست دوباره زده نشود (سقف ۲۵۰ در روز)"
    # سرویس قطع شد و کش ۱۵ دقیقه‌ای تمام شد → آخرین نرخ سالم، و ۵ دقیقه تلاش دوباره نمی‌شود
    Fake.mode = "500"
    for k in [k for k in mem.d if k != "gheymat:snapshot:last"]:
        mem.d.pop(k)
    r = asyncio.run(svc.get_rates("IRR"))
    assert round(1 / r["USD"]) == 1_052_500
    n = len(Fake.seen)
    mem.d.pop("rates:IRR", None)
    asyncio.run(svc.get_rates("IRR"))
    assert len(Fake.seen) == n, "پس از شکست، backoff پنج‌دقیقه‌ای"


def test_service_defaults_when_never_reached(cs):
    svc, mem = cs
    Fake.mode = "500"
    info = asyncio.run(svc.get_rate_info())
    assert info["source"]["fx"] == "default" and all(v["stale"] for v in info["rates"].values())
    assert info["rates"]["USD"]["rate"] > 0
