"""ملی‌پیامک — مسیر واقعیِ کد (gateway_presets → gateway_adapters.send_sms → HTTP) در برابر یک
شبیه‌سازِ محلی که قواعد مستند ملی‌پیامک را اجرا می‌کند:

  • REST: https://rest.payamak-panel.com/api/SendSMS/{SendSMS, BaseServiceNumber}، فرم urlencoded
  • پاسخ: {"Value": recId یا کد خطا, "RetStatus": 1, "StrRetStatus": "Ok"} — موفقیت = recId بیش از ۱۵ رقم
  • خطاها: 0 نام کاربری/رمز، -109 IP مجاز، -110 ApiKey لازم، -4 کد الگو نادرست/تأییدنشده،
    -5 تعداد متغیر، 15 نبودِ «لغو11»، 35 لیست سیاه (فقط پیامک متنی؛ الگو از خط خدماتی به لیست سیاه می‌رسد)

بدون شبکه و بدون FastAPI اجرا می‌شود."""
from __future__ import annotations

import json
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import ClassVar

import pytest

from app.services import gateway_adapters as ga
from app.services import gateway_presets as gp

USER, APIKEY, BODY_ID = "qortex", "apikey-0f1e2d3c4b5a69788796a5b4c3d2e1f0", "389214"
BLACKLISTED = "09350000035"


class FakeMeli(BaseHTTPRequestHandler):
    calls: ClassVar[list[dict]] = []
    require_ip = False            # «IP مجاز» در پنل تنظیم شده ولی IP سرور در آن نیست
    approved: ClassVar[dict[str, int]] = {BODY_ID: 1}       # bodyId → تعداد متغیرهای الگو

    def log_message(self, *a):  # بی‌صدا
        pass

    def _reply(self, value, ret=1):
        raw = json.dumps({"Value": value, "RetStatus": ret, "StrRetStatus": "Ok" if ret == 1 else "Failed"}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        form = {k: v[0] for k, v in urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8"), keep_blank_values=True).items()}
        FakeMeli.calls.append({"path": self.path, "form": form, "ctype": self.headers.get("Content-Type", "")})
        if "x-www-form-urlencoded" not in self.headers.get("Content-Type", ""):
            return self._reply("-1")
        if FakeMeli.require_ip:
            return self._reply("-109")
        if form.get("username") != USER:
            return self._reply(None, ret=0)
        if form.get("password") == "panel-login-password":
            return self._reply("-110")
        if form.get("password") != APIKEY:
            return self._reply("0")
        if self.path == "/api/SendSMS/BaseServiceNumber":
            nvars = FakeMeli.approved.get(form.get("bodyId", ""))
            if nvars is None:
                return self._reply("-4")
            if len(form.get("text", "").split(";")) != nvars:
                return self._reply("-5")
            return self._reply("2093431203760101560")       # recId — ۱۹ رقم
        if self.path == "/api/SendSMS/SendSMS":
            if not form.get("text", "").rstrip().endswith("لغو11"):
                return self._reply("15")
            if form.get("to") == BLACKLISTED:
                return self._reply("35")
            return self._reply("4815162342001234567")
        self.send_response(404)
        self.end_headers()


@pytest.fixture(scope="module")
def meli():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeMeli)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture(autouse=True)
def _reset(monkeypatch):
    FakeMeli.calls.clear()
    FakeMeli.require_ip = False
    # نگهبان SSRF نشانیِ 127.0.0.1 را رد می‌کند (درست است)؛ اینجا فقط برای شبیه‌ساز کنار می‌رود
    monkeypatch.setattr(ga, "_guard_public_host", lambda url: None)


def _config(base: str, **over) -> dict:
    vals = {"username": USER, "password": APIKEY, "otp_body_id": BODY_ID, "sender": "50002710012345", **over}
    cfg = gp.build_config("sms", "melipayamak", vals)
    raw = json.dumps(cfg).replace("https://rest.payamak-panel.com", base)
    return json.loads(raw)


def test_otp_goes_through_pattern_on_shared_service_line(meli):
    cfg = _config(meli)
    out = ga.send_sms(cfg, "09121234567", "کد تایید شما: 123456", "123456")
    assert out["success"] and out["via_template"], out
    call = FakeMeli.calls[-1]
    assert call["path"] == "/api/SendSMS/BaseServiceNumber"
    assert call["form"] == {"username": USER, "password": APIKEY, "text": "123456", "to": "09121234567", "bodyId": BODY_ID}


def test_otp_reaches_blacklisted_number_via_pattern(meli):
    out = ga.send_sms(_config(meli), BLACKLISTED, "کد", "654321")
    assert out["success"], "الگو از خط خدماتی به لیست سیاه هم می‌رسد"


@pytest.mark.parametrize("over, setup, code, words", [
    ({"otp_body_id": "999999"}, None, "-4", "کد الگو"),
    ({}, "ip", "-109", "IP"),
    ({"password": "panel-login-password"}, None, "-110", "ApiKey"),
    ({"password": "wrong-key"}, None, "0", "نادرست"),
])
def test_failures_are_detected_and_explained(meli, over, setup, code, words):
    FakeMeli.require_ip = setup == "ip"
    out = ga.send_sms(_config(meli, **over), "09121234567", "کد", "111222")
    assert out["success"] is False, "RetStatus=1 با کد خطا نباید «موفق» دیده شود (باگ نسخهٔ قبل)"
    assert out["reason"].startswith(f"کد {code}") and words in out["reason"], out["reason"]


def test_wrong_username_retstatus_zero_explained(meli):
    out = ga.send_sms(_config(meli, username="someone"), "09121234567", "کد", "111222")
    assert out["success"] is False and "نام کاربری" in out["reason"]


def test_pattern_with_two_variables_reports_mismatch(meli):
    FakeMeli.approved["777"] = 2
    out = ga.send_sms(_config(meli, otp_body_id="777"), "09121234567", "کد", "111222")
    assert not out["success"] and "-5" in out["reason"] and "{0}" in out["reason"]


def test_text_message_gets_cancel_suffix(meli):
    out = ga.send_sms(_config(meli), "09121234567", "دعوت به نظارت بر طرح")
    assert out["success"] and not out["via_template"], out
    call = FakeMeli.calls[-1]
    assert call["path"] == "/api/SendSMS/SendSMS" and call["form"]["text"].endswith("\nلغو11")
    assert call["form"]["from"] == "50002710012345"
    ga.send_sms(_config(meli), "09121234567", "متن\nلغو11")
    assert FakeMeli.calls[-1]["form"]["text"].count("لغو11") == 1, "پسوند دوباره افزوده نشود"


def test_text_to_blacklist_is_explained(meli):
    out = ga.send_sms(_config(meli), BLACKLISTED, "دعوت")
    assert not out["success"] and out["reason"].startswith("کد 35") and "لیست سیاه" in out["reason"]


def test_preset_requires_pattern_code_and_masks_key():
    with pytest.raises(gp.PresetError) as e:
        gp.build_config("sms", "melipayamak", {"username": USER, "password": APIKEY})
    assert "کد الگو" in str(e.value)
    cfg = gp.build_config("sms", "melipayamak", {"username": USER, "password": APIKEY, "otp_body_id": BODY_ID})
    assert ga.validate_sms_config(cfg) == []
    masked = gp.mask_config(cfg, "sms")
    assert masked["fields"]["password"] == gp.MASK and masked["fields"]["otp_body_id"] == BODY_ID
    assert "apikey" not in json.dumps(masked)
    kept = gp.merge_secrets({"username": USER, "password": gp.MASK, "otp_body_id": "1"}, cfg, "sms", "melipayamak")
    assert kept["password"] == APIKEY, "ویرایش بدون ورود دوبارهٔ کلید، کلید قبلی را نگه می‌دارد"


def test_test_mode_flag_is_ignored_and_sms_really_goes(meli):
    """v8.3: پیش‌تر test_mode=True (پیش‌فرض فرم) هیچ درخواستی نمی‌فرستاد ولی «موفق» برمی‌گرداند —
    پنل «فعال» سبز بود و هیچ پیامکی نمی‌رسید. حالا پرچم بی‌اثر است و درخواست واقعاً به سرویس می‌رود."""
    cfg = _config(meli)
    cfg["test_mode"] = True
    out = ga.send_sms(cfg, "09121234567", "x", "123456")
    assert out["success"] and FakeMeli.calls, "درخواست واقعی به سرویس پیامک نرفت"
    assert "test_mode" not in out
    assert FakeMeli.calls[-1]["path"] == "/api/SendSMS/BaseServiceNumber"


def test_success_regex_does_not_affect_other_gateways():
    assert ga._check_success({"data": {"code": 100}}, 200, "data.code", 100)
    assert not ga._check_success({"Value": "-4"}, 200, "Value", None, None, r"\d{10,}")
    assert ga._check_success({"Value": 2093431203760101560}, 200, "Value", None, None, r"\d{10,}")
