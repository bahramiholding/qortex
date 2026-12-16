
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

import requests
from requests.adapters import HTTPAdapter

DEFAULT_TIMEOUT_SECONDS = 15
ALLOWED_METHODS = {"GET", "POST", "PUT"}
ALLOWED_BODY_TYPES = {"json", "form", "soap"}


def _extract_path(data: Any, path: str) -> Any:
    if not path:
        return None
    current = data
    for part in path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return None
    return current


def _substitute(value: Any, placeholders: dict[str, Any]) -> Any:
    if isinstance(value, str):
        for key, val in placeholders.items():
            if value == "{" + key + "}":
                return val
        result = value
        for key, val in placeholders.items():
            result = result.replace("{" + key + "}", str(val))
        return result
    if isinstance(value, dict):
        return {k: _substitute(v, placeholders) for k, v in value.items()}
    if isinstance(value, list):
        return [_substitute(v, placeholders) for v in value]
    return value


def _xml_escape(v: Any) -> str:
    return (
        str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        .replace('"', "&quot;").replace("'", "&apos;")
    )


def _soap_envelope(operation: str, namespace: str, body: dict[str, Any]) -> str:
    fields = "".join(f"<{k}>{_xml_escape(v)}</{k}>" for k, v in body.items())
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<soap:Envelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        'xmlns:xsd="http://www.w3.org/2001/XMLSchema" '
        'xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body>'
        f'<{operation} xmlns="{namespace}">{fields}</{operation}>'
        f"</{operation}></soap:Body></soap:Envelope>"
    )


def _soap_result(xml_text: str, result_element: str, result_is_json: bool) -> Any:
    import json as _json
    import re as _re
    from xml.sax.saxutils import unescape as _unescape

    m = _re.search(rf"<{_re.escape(result_element)}[^>]*>(.*?)</{_re.escape(result_element)}>",
                   xml_text, _re.S)
    if not m:
        fault = _re.search(r"<faultstring[^>]*>(.*?)</faultstring>", xml_text, _re.S)
        return {"_soap_error": _unescape(fault.group(1)) if fault else xml_text[:500]}

    raw = _unescape(m.group(1))
    if not result_is_json:
        return {"_raw_text": raw}
    try:
        return _json.loads(raw)
    except ValueError:
        return {"_raw_text": raw[:2000]}


def _guard_public_host(url: str) -> None:
    import ipaddress
    import socket
    from urllib.parse import urlparse

    try:
        from app.core.config import get_settings

        if get_settings().gateway_allow_private_hosts:
            return
    except Exception:
        pass

    host = urlparse(url).hostname
    if not host:
        raise ValueError("نشانی معتبر نیست.")
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError as exc:
        raise ValueError(f"نام دامنهٔ «{host}» حل نشد.") from exc

    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%", 1)[0])
        if not ip.is_global or ip.is_multicast:
            raise ValueError(
                f"نشانی «{host}» به شبکهٔ داخلی اشاره می‌کند و مجاز نیست."
            )


def _configured_pins() -> dict[str, str]:
    try:
        from app.core.config import get_settings

        raw = getattr(get_settings(), "gateway_cert_pins", "") or ""
    except Exception:
        return {}

    pins: dict[str, str] = {}
    for part in raw.split(","):
        host, sep, fp = part.partition("=")
        host = host.strip().lower()
        fp = fp.replace(":", "").strip().lower()
        if sep and host and fp:
            pins[host] = fp
    return pins


def _pin_for(host: str | None) -> str | None:
    if not host:
        return None
    return _configured_pins().get(host.lower())


class _PinnedAdapter(HTTPAdapter):

    def __init__(self, fingerprint: str, **kwargs: Any) -> None:
        self._fingerprint = fingerprint
        super().__init__(**kwargs)

    def init_poolmanager(self, *args: Any, **kwargs: Any) -> Any:
        kwargs["assert_fingerprint"] = self._fingerprint
        return super().init_poolmanager(*args, **kwargs)


def _request(method: str, url: str, **kwargs: Any) -> requests.Response:
    # v8.3.8 (ممیزی QX-SEC-05): تغییر مسیر دنبال نمی‌شود. _guard_public_host فقط نشانیِ اول را می‌سنجد؛
    # پاسخ 302 از سرویسِ بیرونی (یا نام دامنه‌ای که دوباره حل می‌شود) می‌توانست درخواست را به شبکهٔ داخلی
    # (پایگاه‌داده، Redis، api) ببرد. API درگاه‌ها و پیامک مستقیم پاسخ می‌دهند و تغییر مسیر لازم ندارند.
    kwargs.setdefault("allow_redirects", False)
    host = urlparse(url).hostname
    pin = _pin_for(host)
    if not pin:
        return requests.request(method, url, **kwargs)

    if not url.lower().startswith("https://"):
        raise ValueError(
            f"برای «{host}» پین گواهی تعریف شده ولی نشانی HTTPS نیست — تماس انجام نشد."
        )

    session = requests.Session()
    try:
        session.mount("https://", _PinnedAdapter(pin))
        return session.request(method, url, **kwargs)
    finally:
        session.close()


def _perform_request(
    step_config: dict[str, Any], placeholders: dict[str, Any], default_timeout: int
) -> tuple[int, Any]:
    method = str(step_config.get("method", "POST")).upper()
    if method not in ALLOWED_METHODS:
        raise ValueError(f"متد HTTP غیرمجاز: {method}")

    url = _substitute(step_config.get("url", ""), placeholders)
    if not url.startswith(("http://", "https://")):
        raise ValueError("url باید با http:// یا https:// شروع شود.")
    _guard_public_host(url)

    headers = _substitute(step_config.get("headers") or {}, placeholders)
    body_type = step_config.get("body_type", "json")
    if body_type not in ALLOWED_BODY_TYPES:
        raise ValueError(f"body_type غیرمجاز: {body_type} (فقط json/form)")
    body = _substitute(step_config.get("body") or {}, placeholders)
    timeout = step_config.get("timeout_seconds", default_timeout)

    kwargs: dict[str, Any] = {"headers": headers, "timeout": timeout}
    if body_type == "soap":
        operation = str(step_config.get("soap_operation", ""))
        namespace = str(step_config.get("soap_namespace", ""))
        if not operation or not namespace:
            raise ValueError("soap_operation و soap_namespace اجباری‌اند.")
        headers.setdefault("Content-Type", "text/xml; charset=utf-8")
        headers["SOAPAction"] = f'"{step_config.get("soap_action", namespace + operation)}"'
        kwargs["headers"] = headers
        kwargs["data"] = _soap_envelope(operation, namespace, body).encode("utf-8")
        resp = _request(method, url, **kwargs)
        parsed = _soap_result(
            resp.text,
            str(step_config.get("result_element", f"{operation}Result")),
            bool(step_config.get("result_is_json", True)),
        )
        return resp.status_code, parsed

    if body_type == "json":
        kwargs["json"] = body
    else:
        kwargs["data"] = body

    resp = _request(method, url, **kwargs)
    try:
        parsed = resp.json()
    except ValueError:
        parsed = {"_raw_text": resp.text[:2000]}
    return resp.status_code, parsed


def _check_success(
    parsed: Any, status_code: int, success_path: str | None, success_value: Any,
    success_values: list[Any] | None = None, success_regex: str | None = None,
) -> bool:
    if success_path:
        actual = _extract_path(parsed, success_path)
        if success_regex:
            # سرویس‌هایی مثل ملی‌پیامک در یک فیلد یا شناسهٔ ارسال (recId بلند) برمی‌گردانند یا کد خطا
            # (−۱۱۰، ۰، ۲، ۳۵…) و RetStatus برای هر دو می‌تواند ۱ باشد؛ فقط شکلِ مقدار، موفقیت را نشان می‌دهد.
            import re as _re
            return actual is not None and _re.fullmatch(success_regex, str(actual).strip()) is not None
        if success_values:
            return str(actual) in {str(v) for v in success_values}
        if success_value is not None:
            return str(actual) == str(success_value)
        return bool(actual)
    return 200 <= status_code < 300


def _ok(parsed: Any, status_code: int, cfg: dict[str, Any]) -> bool:
    if not (200 <= status_code < 300) and cfg.get("success_regex"):
        return False
    return _check_success(
        parsed, status_code, cfg.get("success_path"), cfg.get("success_value"),
        cfg.get("success_values"), cfg.get("success_regex"),
    )


def explain_failure(cfg: dict[str, Any], parsed: Any) -> str:
    """کدِ خطای سرویس را به پیام فارسیِ قابل اقدام تبدیل می‌کند (نقشهٔ error_codes در پیکربندی).

    مثلاً ملی‌پیامک «-109» یعنی IP سرور در پنل مجاز نشده — مدیر باید همین را ببیند، نه «ناموفق»."""
    codes = cfg.get("error_codes") or {}
    if not codes:
        return ""
    paths = cfg.get("error_path") or cfg.get("success_path") or []
    for p in ([paths] if isinstance(paths, str) else list(paths)):
        val = _extract_path(parsed, p)
        if val is None:
            continue
        key = str(val).strip()
        if key in codes:
            return f"کد {key}: {codes[key]}"
    return ""


def validate_sms_config(config: dict[str, Any]) -> list[str]:
    errors = []
    if not config.get("url"):
        errors.append("url اجباری است.")
    elif not str(config["url"]).startswith(("http://", "https://")):
        errors.append("url باید با http:// یا https:// شروع شود.")
    if str(config.get("method", "POST")).upper() not in ALLOWED_METHODS:
        errors.append(f"method باید یکی از {sorted(ALLOWED_METHODS)} باشد.")
    if config.get("body_type", "json") not in ALLOWED_BODY_TYPES:
        errors.append("body_type باید 'json' یا 'form' باشد.")
    body = config.get("body") or {}
    body_str = str(body)
    if "{phone}" not in body_str and "{phone}" not in str(config.get("url", "")):
        errors.append("هیچ‌جا از {phone} استفاده نشده — پیامک به کجا ارسال می‌شود؟")
    if "{message}" not in body_str:
        errors.append("هیچ‌جا از {message} در body استفاده نشده.")
    return errors


def validate_payment_config(config: dict[str, Any]) -> list[str]:
    errors = []
    init_cfg = config.get("init")
    verify_cfg = config.get("verify")
    if not init_cfg:
        errors.append("بخش init اجباری است.")
    else:
        if not str(init_cfg.get("url", "")).startswith(("http://", "https://")):
            errors.append("init.url باید با http:// یا https:// شروع شود.")
        if not init_cfg.get("reference_path"):
            errors.append("init.reference_path اجباری است (کجای پاسخ authority/token است؟).")

        template = init_cfg.get("redirect_url_template")
        from_path = init_cfg.get("redirect_from_path")
        post_cfg = init_cfg.get("redirect_post")
        if not (template or from_path or post_cfg):
            errors.append(
                "کاربر به کجا هدایت شود؟ یکی از init.redirect_url_template، "
                "init.redirect_from_path یا init.redirect_post لازم است."
            )
        if template and "{reference}" not in template:
            errors.append("init.redirect_url_template باید شامل {reference} باشد.")
        if post_cfg and not str((post_cfg or {}).get("url", "")).startswith(("http://", "https://")):
            errors.append("init.redirect_post.url باید با http:// یا https:// شروع شود.")
    if not verify_cfg:
        errors.append("بخش verify اجباری است.")
    elif not str(verify_cfg.get("url", "")).startswith(("http://", "https://")):
        errors.append("verify.url باید با http:// یا https:// شروع شود.")
    return errors


def send_sms(
    config: dict[str, Any], phone: str, message: str, otp_code: str | None = None,
) -> dict[str, Any]:
    otp_cfg = config.get("otp") if otp_code else None
    step = otp_cfg or config
    suffix = str(config.get("text_suffix") or "")
    if not otp_cfg and suffix.strip() and not message.rstrip().endswith(suffix.strip()):
        # مخابرات «لغو11» را در انتهای پیامکِ متنیِ خط تبلیغاتی الزامی کرده (ملی‌پیامک خطای ۱۵ می‌دهد)
        message = message.rstrip() + suffix
    placeholders = {"phone": phone, "message": message, "code": otp_code or ""}

    # v8.3: حالت آزمایشی حذف شد. پیش‌تر با test_mode=True (پیش‌فرضِ فرم و پایگاه داده) هیچ درخواستی به سرویس
    # نمی‌رفت ولی «موفق» برمی‌گشت — پنل «فعال» سبز نشان می‌داد و هیچ پیامکی نمی‌رسید. حالا هر فراخوانی واقعی است.
    try:
        status_code, parsed = _perform_request(step, placeholders, DEFAULT_TIMEOUT_SECONDS)
    except (requests.RequestException, ValueError) as e:
        return {"success": False, "status_code": None,
                "via_template": bool(otp_cfg), "raw": {"error": str(e)}, "reason": str(e)[:300]}

    success = _ok(parsed, status_code, step)
    out = {
        "success": success, "status_code": status_code,
        "via_template": bool(otp_cfg), "raw": parsed,
    }
    if not success:
        out["reason"] = explain_failure(step, parsed) or (f"پاسخ HTTP {status_code}" if status_code >= 400 else "")
    return out


def _money(amount_rial: float) -> dict[str, Any]:
    rial = int(amount_rial) if float(amount_rial).is_integer() else amount_rial
    toman_raw = amount_rial / 10
    toman = int(toman_raw) if float(toman_raw).is_integer() else round(toman_raw, 2)
    return {"amount": rial, "amount_toman": toman}


def initiate_payment(
    config: dict[str, Any], amount_rial: float, description: str, callback_url: str,
    order_id: str = "",
) -> dict[str, Any]:
    # v8.3: بدون حالت آزمایشی — پیش‌تر مرجع ساختگی و بازگشت «Status=OK» می‌ساخت.
    init_cfg = config.get("init") or {}
    placeholders = {
        **_money(amount_rial),
        "description": description, "callback_url": callback_url, "order_id": order_id,
        "doc_date": datetime.now(UTC).strftime("%Y/%m/%d %H:%M:%S"),
    }
    try:
        status_code, parsed = _perform_request(init_cfg, placeholders, config.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS))
    except (requests.RequestException, ValueError) as e:
        return {"success": False, "redirect_url": None, "redirect_method": "GET",
                "redirect_fields": {}, "reference": None,
                "raw": {"error": str(e)}}

    reference = _extract_path(parsed, init_cfg.get("reference_path", ""))
    success = _ok(parsed, status_code, init_cfg)

    """سه شکلِ هدایت، چون درگاه‌های واقعی هر سه را دارند:

       ۱) قالب نشانی  — زرین‌پال، زیبال، آیدی‌پی: `.../StartPay/{reference}`
       ۲) نشانی در پاسخ — پی‌پینگ نسخهٔ ۳ خودش `url` کامل را برمی‌گرداند
       ۳) فرم POST     — سیزپی: باید فرم پنهان به `Route/Payment` ارسال شود

       حالت سوم با یک نشانی ساده اصلاً ممکن نیست، و همین بود که باعث شد
       سیزپی با آداپتور قبلی قابل پشتیبانی نباشد."""
    redirect_url = None
    redirect_method = "GET"
    redirect_fields: dict[str, Any] = {}

    if success:
        if init_cfg.get("redirect_from_path"):
            got = _extract_path(parsed, init_cfg["redirect_from_path"])
            redirect_url = str(got) if got else None
        elif init_cfg.get("redirect_post"):
            post_cfg = init_cfg["redirect_post"]
            redirect_url = _substitute(post_cfg.get("url", ""), {"reference": reference})
            redirect_fields = _substitute(post_cfg.get("fields") or {}, {**placeholders, "reference": reference})
            redirect_method = "POST"
        elif reference and init_cfg.get("redirect_url_template"):
            redirect_url = _substitute(init_cfg["redirect_url_template"], {"reference": reference})

    return {
        "success": bool(success and redirect_url), "redirect_url": redirect_url,
        "redirect_method": redirect_method, "redirect_fields": redirect_fields,
        "reference": reference, "raw": parsed,
    }


def verify_payment(
    config: dict[str, Any], reference: str, amount_rial: float, order_id: str = "",
    callback_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    # v8.3: بدون حالت آزمایشی — پیش‌تر هر پرداختی بدون تماس با درگاه «موفق» می‌شد و لایسنس آزاد می‌شد.
    verify_cfg = config.get("verify") or {}
    placeholders: dict[str, Any] = {
        **_money(amount_rial), "reference": reference, "order_id": order_id,
    }
    for key, value in (callback_params or {}).items():
        placeholders[f"cb_{key}"] = value

    try:
        status_code, parsed = _perform_request(verify_cfg, placeholders, config.get("timeout_seconds", DEFAULT_TIMEOUT_SECONDS))
    except (requests.RequestException, ValueError) as e:
        return {"success": False, "raw": {"error": str(e)}}

    return {"success": _ok(parsed, status_code, verify_cfg), "raw": parsed}


def read_callback(config: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
    import json as _json

    cb = (config.get("callback") or {}) if isinstance(config.get("callback"), dict) else {}
    flat: dict[str, Any] = dict(params)

    nested_key = cb.get("params_from_json")
    if nested_key and isinstance(flat.get(nested_key), str):
        try:
            inner = _json.loads(flat[nested_key])
            if isinstance(inner, dict):
                flat.update(inner)
        except ValueError:
            pass

    reference = None
    ref_param = cb.get("reference_param")
    if ref_param:
        reference = flat.get(ref_param)
    if reference is None:
        for key in ("Authority", "authority", "Token", "token", "trackId", "track_id", "id"):
            if flat.get(key):
                reference = flat[key]
                break

    cancelled = False
    ok_param = cb.get("success_param")
    if ok_param and ok_param in flat:
        values = cb.get("success_values") or ([cb["success_value"]] if "success_value" in cb else [])
        if values:
            cancelled = str(flat[ok_param]) not in {str(v) for v in values}
    elif "Status" in flat:
        cancelled = str(flat["Status"]).upper() not in ("OK", "SUCCESS", "1")

    return {"reference": str(reference) if reference is not None else "",
            "cancelled": cancelled, "params": flat}
