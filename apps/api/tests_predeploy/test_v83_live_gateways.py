"""v8.3 — هیچ حالت آزمایشی روی سامانهٔ واقعی: نه پیامک، نه درگاه پرداخت.

ریشهٔ «پنل پیامک فعال و سبز است ولی هیچ پیامکی نمی‌آید»: test_mode پیش‌فرضِ فرم و ستون پایگاه داده «true» بود و
send_sms در آن حالت بدون هیچ درخواستی «موفق» برمی‌گرداند. همان پرچم در درگاه پرداخت هر پرداخت را بی‌تماس با بانک
«موفق» می‌کرد (لایسنس رایگان). این آزمون‌ها با شبیه‌ساز محلی HTTP مسیر واقعی کد را می‌سنجند (بدون شبکه و FastAPI)."""
from __future__ import annotations

from _src import source  # v8.4.0: فایل تکی یا بستهٔ تفکیک‌شده
import inspect
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

import pytest

from app.services import gateway_adapters as ga
from app.services import gateway_presets as gp

APP = Path(__file__).resolve().parents[1] / "app"
VERS = Path(__file__).resolve().parents[1] / "alembic" / "versions"


class FakeZarinpal(BaseHTTPRequestHandler):
    """قواعد مستند زرین‌پال v4: request → data.code=100 و authority؛ verify → data.code=100 فقط برای پرداخت واقعی."""
    calls: ClassVar[list[dict]] = []
    paid: ClassVar[set[str]] = set()

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
        FakeZarinpal.calls.append({"path": self.path, "body": body})
        if self.path.endswith("/payment/request.json"):
            out = {"data": {"code": 100, "authority": "A0000000000000000000000000000123456"}, "errors": []}
        elif self.path.endswith("/payment/verify.json"):
            ok = body.get("authority") in FakeZarinpal.paid
            out = {"data": {"code": 100 if ok else -51}, "errors": []}
        else:
            self.send_response(404)
            self.end_headers()
            return
        raw = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


@pytest.fixture(scope="module")
def zp():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeZarinpal)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    FakeZarinpal.calls.clear()
    FakeZarinpal.paid.clear()
    monkeypatch.setattr(ga, "_guard_public_host", lambda url: None)   # فقط برای شبیه‌ساز 127.0.0.1


def _local(cfg: dict, base: str) -> dict:
    raw = json.dumps(cfg)
    for host in ("https://api.zarinpal.com", "https://www.zarinpal.com"):
        raw = raw.replace(host, base)
    return json.loads(raw)


# ── پیش‌تنظیم‌ها: فقط سرویس واقعی ─────────────────────────────
def test_build_config_has_no_test_mode_and_no_sandbox():
    assert "test_mode" not in inspect.signature(gp.build_config).parameters
    src = source((APP / "services" / "gateway_presets.py"))
    code = re.sub(r'"""[\s\S]*?"""', "", src)          # توضیح‌ها مجازند؛ کد نه
    # «X-SANDBOX: 0» به آیدی‌پی صریحاً می‌گوید سرویس واقعی؛ نشانی یا مسیر sandbox نباید باشد
    assert not re.search(r"sandbox\.|ws-sandbox|\"X-SANDBOX\":\s*\"1\"", code), "نشانی sandbox در پیش‌تنظیم‌ها"
    assert '"X-SANDBOX": "0"' in code
    for p in (*gp.PAYMENT_PRESETS, *gp.SMS_PRESETS):
        assert "test_mode" not in inspect.signature(p.build).parameters, p.key
        assert "آزمایشی" not in (p.note + "".join(f.hint for f in p.fields)), p.key


@pytest.mark.parametrize("kind, key", [(p.kind, p.key) for p in (*gp.PAYMENT_PRESETS, *gp.SMS_PRESETS)])
def test_required_fields_are_always_enforced(kind, key):
    preset = gp.preset_by_key(kind, key)
    if not any(f.required for f in preset.fields):
        pytest.skip("بدون فیلد اجباری")
    with pytest.raises(gp.PresetError):
        gp.build_config(kind, key, {})


def test_zibal_needs_real_merchant():
    assert gp.preset_by_key("payment", "zibal").fields[0].required
    cfg = gp.build_config("payment", "zibal", {"merchant": "m-123"})
    assert cfg["init"]["body"]["merchant"] == "m-123"


# ── تنظیمات ذخیره‌شدهٔ قدیمی (پیش از v8.3) ───────────────────────
def test_old_sandbox_zarinpal_row_becomes_live():
    old = {"init": {"url": "https://sandbox.zarinpal.com/pg/v4/payment/request.json"},
           "_preset": "zarinpal", "_fields": {"merchant_id": "real-merchant"}, "test_mode": True}
    live = gp.live_config(old, "payment")
    assert "test_mode" not in live
    assert live["init"]["url"].startswith("https://api.zarinpal.com/")
    assert live["init"]["redirect_url_template"].startswith("https://www.zarinpal.com/")
    assert "sandbox" not in json.dumps(live)


def test_old_test_zibal_row_without_merchant_refuses_instead_of_faking():
    old = {"init": {"body": {"merchant": "zibal"}}, "_preset": "zibal", "_fields": {"merchant": ""}, "test_mode": True}
    with pytest.raises(gp.PresetError):
        gp.live_config(old, "payment")


def test_old_sms_row_saved_in_test_mode_with_missing_pattern_refuses():
    old = {"_preset": "melipayamak", "_fields": {"username": "u", "password": "k"}, "test_mode": True}
    with pytest.raises(gp.PresetError) as e:
        gp.live_config(old, "sms")
    assert "کد الگو" in str(e.value)


def test_custom_config_keeps_body_but_drops_test_flag():
    live = gp.live_config({"url": "https://x.example/send", "_preset": "custom", "test_mode": True}, "sms")
    assert live == {"url": "https://x.example/send", "_preset": "custom"}


def test_validators_have_no_test_mode_bypass():
    assert ga.validate_sms_config({"test_mode": True}), "پیکربندی خالیِ پیامک با پرچم آزمایشی پذیرفته شد"
    assert ga.validate_payment_config({"test_mode": True}), "پیکربندی خالیِ درگاه با پرچم آزمایشی پذیرفته شد"


# ── پرداخت: پرچم آزمایشی هیچ اثری ندارد ─────────────────────────
def test_payment_with_test_flag_still_calls_real_gateway(zp):
    cfg = _local(gp.build_config("payment", "zarinpal", {"merchant_id": "m-1"}), zp)
    cfg["test_mode"] = True
    out = ga.initiate_payment(cfg, 100_000, "خرید پلن", "https://qortexai.ir/api/v1/licensing/payments/callback?txn_id=t", "o1")
    assert FakeZarinpal.calls and FakeZarinpal.calls[0]["path"].endswith("/payment/request.json")
    assert out["success"] and "test_mode=1" not in (out.get("redirect_url") or "") and "TEST-" not in str(out.get("reference"))


def test_unpaid_transaction_is_never_verified_even_with_test_flag(zp):
    """باگ v8.2: verify_payment با test_mode بدون تماس با درگاه «موفق» می‌داد → لایسنس بی‌پرداخت."""
    cfg = _local(gp.build_config("payment", "zarinpal", {"merchant_id": "m-1"}), zp)
    cfg["test_mode"] = True
    out = ga.verify_payment(cfg, "A-unpaid", 100_000, "o1")
    assert out["success"] is False
    assert FakeZarinpal.calls and FakeZarinpal.calls[-1]["path"].endswith("/payment/verify.json")
    FakeZarinpal.paid.add("A-paid")
    assert ga.verify_payment(cfg, "A-paid", 100_000, "o1")["success"] is True


# ── هیچ مسیری ستون test_mode را نمی‌خواند و هیچ کدی در پاسخ نمی‌آید ──────
def test_no_code_path_reads_test_mode_or_returns_codes():
    offenders = []
    for f in APP.rglob("*.py"):
        if f.parent.name == "models":
            continue
        for i, line in enumerate(source(f).splitlines(), 1):
            code = line.split("#", 1)[0]
            if re.search(r"\.test_mode\b(?!\s*=\s*False)|\[\"test_mode\"\]\s*=|get\(\"test_mode\"\)|body\.test_mode", code):
                offenders.append(f"{f.relative_to(APP)}:{i}: {line.strip()}")
            if "debug_code" in code:
                offenders.append(f"{f.relative_to(APP)}:{i}: {line.strip()}")
    assert not offenders, "\n".join(offenders)


def test_gateway_input_model_has_no_test_mode_field():
    src = source((APP / "routers" / "licensing.py"))
    block = src.split("class GatewayConfigIn(BaseModel):", 1)[1].split("\ndef ", 1)[0]
    assert not re.search(r"^\s*test_mode\s*:", block, re.MULTILINE)


def test_models_default_false():
    src = source((APP / "models" / "licensing.py"))
    assert src.count('test_mode: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")') == 2


def test_migration_032_follows_031():
    txt = source((VERS / "032_plus_live_gateways.py"))
    assert 'down_revision = "031_plus_budget_count_quota"' in txt
