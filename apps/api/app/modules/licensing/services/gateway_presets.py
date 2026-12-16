
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

MASK = "••••••••"


@dataclass(frozen=True)
class PresetField:
    key: str
    label: str
    hint: str = ""
    secret: bool = False
    required: bool = True
    placeholder: str = ""


@dataclass(frozen=True)
class Preset:
    key: str
    label: str
    kind: str
    fields: tuple[PresetField, ...]
    build: Callable[[dict[str, str]], dict[str, Any]] = field(repr=False, default=lambda f: {})
    note: str = ""
    docs_url: str = ""

    def as_meta(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "label": self.label,
            "kind": self.kind,
            "note": self.note,
            "docsUrl": self.docs_url,
            "fields": [
                {
                    "key": f.key, "label": f.label, "hint": f.hint,
                    "secret": f.secret, "required": f.required, "placeholder": f.placeholder,
                }
                for f in self.fields
            ],
        }


def _f(key: str, label: str, **kw: Any) -> PresetField:
    return PresetField(key=key, label=label, **kw)


def _zarinpal(v: dict[str, str]) -> dict[str, Any]:
    host = "api.zarinpal.com"
    pay_host = "www.zarinpal.com"
    merchant = v.get("merchant_id", "")
    return {
        "init": {
            "method": "POST",
            "url": f"https://{host}/pg/v4/payment/request.json",
            "headers": {"Content-Type": "application/json", "Accept": "application/json"},
            "body_type": "json",
            "body": {
                "merchant_id": merchant,
                "amount": "{amount}",
                "callback_url": "{callback_url}",
                "description": "{description}",
            },
            "reference_path": "data.authority",
            "success_path": "data.code",
            "success_value": 100,
            "redirect_url_template": f"https://{pay_host}/pg/StartPay/{{reference}}",
        },
        "verify": {
            "method": "POST",
            "url": f"https://{host}/pg/v4/payment/verify.json",
            "headers": {"Content-Type": "application/json", "Accept": "application/json"},
            "body_type": "json",
            "body": {"merchant_id": merchant, "amount": "{amount}", "authority": "{reference}"},
            "success_path": "data.code",
            "success_value": 100,
        },
        "timeout_seconds": 15,
    }


def _zibal(v: dict[str, str]) -> dict[str, Any]:
    merchant = v.get("merchant", "")
    return {
        "init": {
            "method": "POST",
            "url": "https://gateway.zibal.ir/v1/request",
            "headers": {"Content-Type": "application/json"},
            "body_type": "json",
            "body": {
                "merchant": merchant,
                "amount": "{amount}",
                "callbackUrl": "{callback_url}",
                "description": "{description}",
                "orderId": "{order_id}",
            },
            "reference_path": "trackId",
            "success_path": "result",
            "success_value": 100,
            "redirect_url_template": "https://gateway.zibal.ir/start/{reference}",
        },
        "verify": {
            "method": "POST",
            "url": "https://gateway.zibal.ir/v1/verify",
            "headers": {"Content-Type": "application/json"},
            "body_type": "json",
            "body": {"merchant": merchant, "trackId": "{reference}"},
            "success_path": "result",
            "success_value": 100,
        },
        "timeout_seconds": 15,
    }


def _idpay(v: dict[str, str]) -> dict[str, Any]:
    api_key = v.get("api_key", "")
    headers = {
        "Content-Type": "application/json",
        "X-API-KEY": api_key,
        "X-SANDBOX": "0",
    }
    path = "ws"
    return {
        "init": {
            "method": "POST",
            "url": "https://api.idpay.ir/v1.1/payment",
            "headers": headers,
            "body_type": "json",
            "body": {"order_id": "{order_id}", "amount": "{amount}", "callback": "{callback_url}"},
            "reference_path": "id",
            "success_path": "id",
            "redirect_url_template": f"https://idpay.ir/p/{path}/{{reference}}",
        },
        "verify": {
            "method": "POST",
            "url": "https://api.idpay.ir/v1.1/payment/verify",
            "headers": headers,
            "body_type": "json",
            "body": {"id": "{reference}", "order_id": "{order_id}"},
            "success_path": "status",
            "success_value": 100,
        },
        "timeout_seconds": 20,
    }


def _payping(v: dict[str, str]) -> dict[str, Any]:
    token = v.get("token", "")
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    return {
        "init": {
            "method": "POST",
            "url": "https://api.payping.ir/v3/pay",
            "headers": headers,
            "body_type": "json",
            "body": {
                "amount": "{amount_toman}",
                "returnUrl": "{callback_url}",
                "clientRefId": "{order_id}",
                "description": "{description}",
            },
            "reference_path": "paymentCode",
            "redirect_from_path": "url",
        },
        "verify": {
            "method": "POST",
            "url": "https://api.payping.ir/v3/pay/verify",
            "headers": headers,
            "body_type": "json",
            "body": {"refId": "{cb_paymentRefId}", "paymentCode": "{reference}"},
        },
        "callback": {
            "method": "POST",
            "params_from_json": "data",
            "reference_param": "paymentCode",
            "success_param": "status",
            "success_values": [1, "1"],
        },
        "timeout_seconds": 20,
    }


def _sizpay(v: dict[str, str]) -> dict[str, Any]:
    ns = "https://rt.sizpay.com/"
    creds = {
        "MerchantID": v.get("merchant_id", ""),
        "TerminalID": v.get("terminal_id", ""),
    }
    login = {"UserName": v.get("username", ""), "Password": v.get("password", "")}
    return {
        "init": {
            "method": "POST",
            "url": "https://rt.sizpay.ir/KimiaIPGRouteService.asmx",
            "body_type": "soap",
            "soap_operation": "GetToken2",
            "soap_namespace": ns,
            "soap_action": f"{ns}GetToken2",
            "result_element": "GetToken2Result",
            "result_is_json": True,
            "body": {
                **creds,
                "Amount": "{amount}",
                "DocDate": "{doc_date}",
                "OrderID": "{order_id}",
                "ReturnURL": "{callback_url}",
                "ExtraInf": "{description}",
                "InvoiceNo": "{order_id}",
                "AppExtraInf": "",
                "SignData": "",
                **login,
            },
            "reference_path": "Token",
            "success_path": "ResCod",
            "success_values": ["0", "00"],
            "redirect_post": {
                "url": "https://rt.sizpay.ir/Route/Payment",
                "fields": {**creds, "Token": "{reference}"},
            },
        },
        "verify": {
            "method": "POST",
            "url": "https://rt.sizpay.ir/KimiaIPGRouteService.asmx",
            "body_type": "soap",
            "soap_operation": "Confirm2",
            "soap_namespace": ns,
            "soap_action": f"{ns}Confirm2",
            "result_element": "Confirm2Result",
            "result_is_json": True,
            "body": {**creds, "Token": "{reference}", "SignData": "", **login},
            "success_path": "ResCod",
            "success_values": ["0", "00"],
        },
        "callback": {
            "method": "POST",
            "reference_param": "Token",
            "success_param": "ResCod",
            "success_values": ["0", "00"],
        },
        "timeout_seconds": 25,
    }


PAYMENT_PRESETS: tuple[Preset, ...] = (
    Preset(
        key="zarinpal", label="زرین‌پال", kind="payment", build=_zarinpal,
        docs_url="https://www.zarinpal.com/docs/",
        note="مبلغ به ریال ارسال می‌شود.",
        fields=(
            _f("merchant_id", "شناسهٔ پذیرنده (Merchant ID)", secret=True,
               hint="کد ۳۶ کاراکتری که زرین‌پال در پنل به شما می‌دهد",
               placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"),
        ),
    ),
    Preset(
        key="zibal", label="زیبال", kind="payment", build=_zibal,
        docs_url="https://docs.zibal.ir/",
        fields=(
            _f("merchant", "شناسهٔ پذیرنده (Merchant)", secret=True,
               hint="شناسهٔ پذیرندهٔ واقعی از پنل زیبال"),
        ),
    ),
    Preset(
        key="idpay", label="آیدی‌پی", kind="payment", build=_idpay,
        docs_url="https://idpay.ir/web-service/v1.1/",
        note="مبلغ به ریال ارسال می‌شود.",
        fields=(
            _f("api_key", "کلید API", secret=True,
               hint="از بخش «وب‌سرویس» پنل آیدی‌پی", placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"),
        ),
    ),
    Preset(
        key="payping", label="پی‌پینگ", kind="payment", build=_payping,
        docs_url="https://docs.payping.ir/",
        note="نسخهٔ ۳ سرویس. ⚠️ پی‌پینگ مبلغ را به تومان می‌گیرد؛ تبدیل ریال به تومان خودکار انجام می‌شود.",
        fields=(
            _f("token", "توکن دسترسی", secret=True,
               hint="از بخش «توکن‌ها» در پنل پی‌پینگ", placeholder="xxxxxxxxxxxxxxxx"),
        ),
    ),
    Preset(
        key="sizpay", label="سیزپی", kind="payment", build=_sizpay,
        docs_url="https://merchant.sizpay.ir/",
        note="مبلغ به ریال. سیزپی فقط SOAP دارد و هدایت کاربر با فرم POST انجام می‌شود؛ "
             "هر چهار مقدار را از پنل پذیرندگی سیزپی بردارید.",
        fields=(
            _f("merchant_id", "شناسهٔ پذیرنده (MerchantID)", secret=True),
            _f("terminal_id", "شناسهٔ ترمینال (TerminalID)"),
            _f("username", "نام کاربری وب‌سرویس"),
            _f("password", "رمز وب‌سرویس", secret=True),
        ),
    ),
)


def _kavenegar(v: dict[str, str]) -> dict[str, Any]:
    api_key = v.get("api_key", "")
    body: dict[str, Any] = {"receptor": "{phone}", "message": "{message}"}
    if v.get("sender"):
        body["sender"] = v["sender"]

    config: dict[str, Any] = {
        "method": "POST",
        "url": f"https://api.kavenegar.com/v1/{api_key}/sms/send.json",
        "headers": {"Content-Type": "application/x-www-form-urlencoded"},
        "body_type": "form",
        "body": body,
        "success_path": "return.status",
        "success_value": 200,
        "timeout_seconds": 15,
    }

    template = (v.get("otp_template") or "").strip()
    if template:
        config["otp"] = {
            "method": "POST",
            "url": f"https://api.kavenegar.com/v1/{api_key}/verify/lookup.json",
            "headers": {"Content-Type": "application/x-www-form-urlencoded"},
            "body_type": "form",
            "body": {"receptor": "{phone}", "token": "{code}", "template": template},
            "success_path": "return.status",
            "success_value": 200,
            "timeout_seconds": 15,
        }
    return config


def _sms_ir(v: dict[str, str]) -> dict[str, Any]:
    return {
        "method": "POST",
        "url": "https://api.sms.ir/v1/send/bulk",
        "headers": {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "x-api-key": v.get("api_key", ""),
        },
        "body_type": "json",
        "body": {
            "lineNumber": v.get("line_number", ""),
            "messageText": "{message}",
            "mobiles": ["{phone}"],
        },
        "success_path": "status",
        "success_value": 1,
        "timeout_seconds": 15,
    }


# کدهای بازگشتی وب‌سرویس ملی‌پیامک (melipayamak.com/api — SendSMS، BaseServiceNumber؛ به‌روز ۱۴۰۴)
MELIPAYAMAK_ERRORS: dict[str, str] = {
    "-111": "IP درخواست‌کننده نامعتبر است.",
    "-110": "پنل استفادهٔ ApiKey را به‌جای رمز عبور الزامی کرده؛ ApiKey را در همین فیلد بگذارید.",
    "-109": "IP مجاز تعریف نشده یا IP عمومی این سرور در «آی‌پی‌های مجاز» پنل ملی‌پیامک نیست.",
    "-108": "IP سرور به‌خاطر تلاش‌های ناموفق مسدود شده؛ با پشتیبانی ملی‌پیامک تماس بگیرید.",
    "-10": "در متغیرهای الگو لینک وجود دارد (مجاز نیست).",
    "-7": "خطا در شمارهٔ فرستنده؛ با پشتیبانی ملی‌پیامک تماس بگیرید.",
    "-6": "خطای داخلی ملی‌پیامک؛ با پشتیبانی تماس بگیرید.",
    "-5": "تعداد متغیرها با متن الگو نمی‌خواند — الگوی کد تأیید باید فقط یک متغیر {0} داشته باشد.",
    "-4": "کد الگو (bodyId) نادرست است یا هنوز به‌دست ملی‌پیامک تأیید نشده.",
    "-1": "خطای نامشخص ملی‌پیامک؛ با پشتیبانی تماس بگیرید.",
    "0": "نام کاربری یا ApiKey/رمز عبور نادرست است.",
    "2": "اعتبار پنل پیامک کافی نیست.",
    "3": "به سقف ارسال روزانه رسیده‌اید.",
    "7": "متن حاوی کلمهٔ فیلترشده است.",
    "15": "«لغو11» در انتهای پیامک متنی نیست (الزام مخابرات برای خط تبلیغاتی).",
    "17": "متن پیامک خالی است.",
    "18": "شمارهٔ گیرنده نامعتبر است.",
    "19": "از سقف محدودیت ارسال وب‌سرویس فراتر رفته‌اید.",
    "35": "شمارهٔ گیرنده در لیست سیاه مخابرات است — پیامک متنی به آن نمی‌رسد؛ کد تأیید باید از الگو برود.",
}


def _melipayamak(v: dict[str, str]) -> dict[str, Any]:
    """کد تأیید با «پیامک الگو» (BaseServiceNumber) از خط خدماتی اشتراکی — به لیست سیاه مخابرات هم می‌رسد.

    قبلاً کد از SendOtp با خط خودِ حساب می‌رفت: متن ثابت و بی‌نام برند داشت و به شماره‌های لیست سیاه
    (بخش بزرگی از مشترکان) نمی‌رسید (کد ۳۵). موفقیت هم با RetStatus=1 سنجیده می‌شد، در حالی که
    ملی‌پیامک شناسهٔ ارسال (recId، عددی بیش از ۱۵ رقم) یا کد خطا را در Value برمی‌گرداند."""
    username, password = v.get("username", ""), v.get("password", "")
    sender, body_id = v.get("sender", ""), v.get("otp_body_id", "").strip()
    common: dict[str, Any] = {
        "method": "POST",
        "headers": {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
        "body_type": "form",
        "success_path": "Value",
        "success_regex": r"\d{10,}",            # recId؛ کدهای خطا حداکثر سه رقم‌اند
        "error_path": ["Value", "RetStatus"],
        "error_codes": MELIPAYAMAK_ERRORS,
        "timeout_seconds": 15,
    }
    config: dict[str, Any] = {
        **common,
        "url": "https://rest.payamak-panel.com/api/SendSMS/SendSMS",
        "body": {"username": username, "password": password, "to": "{phone}", "from": sender,
                 "text": "{message}", "isFlash": "false"},
        "text_suffix": "\nلغو11",
    }
    if body_id:
        config["otp"] = {
            **common,
            "url": "https://rest.payamak-panel.com/api/SendSMS/BaseServiceNumber",
            "body": {"username": username, "password": password, "text": "{code}", "to": "{phone}",
                     "bodyId": body_id},
        }
    return config


def _ghasedak(v: dict[str, str]) -> dict[str, Any]:
    return {
        "method": "POST",
        "url": "https://api.ghasedak.me/v2/sms/send/simple",
        "headers": {
            "apikey": v.get("api_key", ""),
            "Content-Type": "application/x-www-form-urlencoded",
        },
        "body_type": "form",
        "body": {"receptor": "{phone}", "message": "{message}", "linenumber": v.get("line_number", "")},
        "success_path": "result.code",
        "success_value": 200,
        "timeout_seconds": 15,
    }


SMS_PRESETS: tuple[Preset, ...] = (
    Preset(
        key="kavenegar", label="کاوه‌نگار", kind="sms", build=_kavenegar,
        docs_url="https://kavenegar.com/rest.html",
        note="کلید API در خودِ نشانی سرویس قرار می‌گیرد. برای کد ورود حتماً «نام الگو» را پر کنید — وگرنه پیامک کد روی خط اشتراکی فیلتر می‌شود بدون اینکه خطایی ببینید.",
        fields=(
            _f("api_key", "کلید API", secret=True, hint="از بخش «حساب کاربری» پنل کاوه‌نگار"),
            _f("sender", "شمارهٔ فرستنده", required=False,
               hint="خالی بگذارید تا خط پیش‌فرض حساب استفاده شود", placeholder="10004346"),
            _f("otp_template", "نام الگوی کد ورود", required=False,
               hint="الگوی تأییدشده در بخش «ارسال با الگو». بدون آن، کد ورود روی خط اشتراکی فیلتر می‌شود.",
               placeholder="qortex-otp"),
        ),
    ),
    Preset(
        key="sms_ir", label="اس‌ام‌اس دات آی‌آر", kind="sms", build=_sms_ir,
        docs_url="https://app.sms.ir/developer/help",
        fields=(
            _f("api_key", "کلید API", secret=True, hint="از بخش «توسعه‌دهندگان» پنل"),
            _f("line_number", "شمارهٔ خط", hint="خط اختصاصی یا اشتراکی حساب شما", placeholder="30007732"),
        ),
    ),
    Preset(
        key="melipayamak", label="ملی‌پیامک", kind="sms", build=_melipayamak,
        docs_url="https://www.melipayamak.com/api/sendbybasenumber2/",
        note="کد تأیید (ثبت‌نام و بازیابی رمز) با «پیامک الگو» از خط خدماتی اشتراکی می‌رود و به شماره‌های "
             "لیست سیاه مخابرات هم می‌رسد. در پنل ملی‌پیامک: ۱) در «تنظیمات»، APIKey وب‌سرویس را کپی کنید؛ "
             "۲) IP عمومی این سرور را در «آی‌پی‌های مجاز» بگذارید؛ ۳) یک متن الگو با یک متغیر {0} برای کد بسازید "
             "و پس از تأیید، «کد متن» (bodyId) را اینجا بنویسید. پیام‌های متنیِ دیگر (دعوت ناظر) از خط شما می‌روند "
             "و «لغو11» خودکار به انتهایشان افزوده می‌شود.",
        fields=(
            _f("username", "نام کاربری پنل", hint="همان نام کاربری ورود به پنل ملی‌پیامک"),
            _f("password", "APIKey (یا رمز عبور)", secret=True,
               hint="پنل ← تنظیمات ← «APIKey جهت استفاده از وب‌سرویس» (آیکون کپی). ApiKey امن‌تر از رمز ورود پنل است."),
            _f("otp_body_id", "کد الگوی کد تأیید (bodyId)", placeholder="123456",
               hint="عدد «کد متن» الگوی تأییدشده با فقط یک متغیر {0}؛ نمونهٔ متن: «کورتکس پلاس — کد تأیید شما: {0} — این کد را به کسی ندهید»"),
            _f("sender", "شمارهٔ خط (برای پیامک متنی)", required=False, placeholder="5000…",
               hint="اختیاری — فقط برای پیامک دعوت ناظر و آزمون متنی. کد تأیید بدون این شماره هم می‌رود."),
        ),
    ),
    Preset(
        key="ghasedak", label="قاصدک", kind="sms", build=_ghasedak,
        docs_url="https://ghasedak.me/docs",
        fields=(
            _f("api_key", "کلید API", secret=True),
            _f("line_number", "شمارهٔ خط", placeholder="10008566"),
        ),
    ),
)

CUSTOM = "custom"

PAYMENT_BY_KEY: dict[str, Preset] = {p.key: p for p in PAYMENT_PRESETS}
SMS_BY_KEY: dict[str, Preset] = {p.key: p for p in SMS_PRESETS}


def presets_for(kind: str) -> tuple[Preset, ...]:
    return PAYMENT_PRESETS if kind == "payment" else SMS_PRESETS


def preset_by_key(kind: str, key: str) -> Preset | None:
    return (PAYMENT_BY_KEY if kind == "payment" else SMS_BY_KEY).get(key)


class PresetError(ValueError):
    pass


def build_config(kind: str, preset_key: str, values: dict[str, str]) -> dict[str, Any]:
    """تنظیمات «واقعی» سرویس — v8.3: حالت آزمایشی حذف شد.

    پیش‌تر با حالت آزمایشی فیلدهای اجباری رها می‌شدند و نشانی‌های sandbox (زرین‌پال، زیبال، آیدی‌پی)
    داخل همین تنظیمات رمزنگاری و ذخیره می‌شد؛ حالا هر تنظیم فقط به سرویس واقعی اشاره می‌کند."""
    preset = preset_by_key(kind, preset_key)
    if preset is None:
        raise PresetError(f"پیش‌تنظیم «{preset_key}» شناخته نشد.")

    clean: dict[str, str] = {}
    missing: list[str] = []
    for f in preset.fields:
        val = str(values.get(f.key, "") or "").strip()
        if f.required and not val:
            missing.append(f.label)
        clean[f.key] = val
    if missing:
        raise PresetError("این فیلدها لازم‌اند: " + "، ".join(missing))

    config = preset.build(clean)
    config["_preset"] = preset.key
    config["_fields"] = clean
    return config


def mask_config(config: dict[str, Any], kind: str) -> dict[str, Any]:
    preset_key = str(config.get("_preset") or CUSTOM)
    preset = preset_by_key(kind, preset_key)
    raw = config.get("_fields") or {}
    fields: dict[str, str] = {}
    if preset:
        for f in preset.fields:
            val = str(raw.get(f.key, "") or "")
            fields[f.key] = (MASK if val else "") if f.secret else val
    return {"preset": preset_key, "fields": fields, "hasCustomConfig": preset_key == CUSTOM}


def live_config(config: dict[str, Any], kind: str) -> dict[str, Any]:
    """تنظیمات ذخیره‌شده → تنظیمات قابل‌اجرا، همیشه واقعی (v8.3).

    تنظیمِ ساخته‌شده از پیش‌تنظیم دوباره از فیلدهای خودش ساخته می‌شود؛ پس ردیفی که پیش از v8.3 با حالت
    آزمایشی ذخیره شده (نشانی sandbox یا پذیرندهٔ «zibal») هم به سرویس واقعی می‌رود — یا اگر فیلد اجباری‌اش
    خالی مانده، PresetError می‌دهد و هیچ درخواستی «موفقِ ساختگی» نمی‌شود. کلید test_mode هرگز باقی نمی‌ماند."""
    cfg = dict(config or {})
    cfg.pop("test_mode", None)
    preset_key = str(cfg.get("_preset") or CUSTOM)
    if preset_key != CUSTOM and preset_by_key(kind, preset_key) is not None:
        return build_config(kind, preset_key, dict(cfg.get("_fields") or {}))
    return cfg


def merge_secrets(new_values: dict[str, str], old_config: dict[str, Any], kind: str, preset_key: str) -> dict[str, str]:
    preset = preset_by_key(kind, preset_key)
    if preset is None:
        return dict(new_values)
    old = (old_config or {}).get("_fields") or {}
    same_preset = str((old_config or {}).get("_preset") or "") == preset_key
    out: dict[str, str] = {}
    for f in preset.fields:
        val = str(new_values.get(f.key, "") or "")
        if f.secret and (val == MASK or (not val and same_preset)):
            out[f.key] = str(old.get(f.key, "") or "")
        else:
            out[f.key] = val
    return out
