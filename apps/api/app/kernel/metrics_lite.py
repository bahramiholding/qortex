from __future__ import annotations

import contextvars
import os
import re
import threading
import time
import uuid
from typing import Any

_CID_OK = re.compile(r"[A-Za-z0-9._-]{1,36}")   # v8.3.10: = app/core/correlation.py (بی وابستگی تا ماژول سبک بماند)
CORRELATION: contextvars.ContextVar[str] = contextvars.ContextVar("qortex_correlation_id", default="")

_UUID_RE = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
_NUM_RE = re.compile(r"/\d+(?=/|$)")
_DEFAULT_BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)


def _esc(v: str) -> str:
    return str(v).replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')


def _worker() -> str:
    # v8.3.10: هر ورکر uvicorn (--workers) شمارنده‌های خودش را دارد و هر بار یکی از آن‌ها به /metrics پاسخ می‌دهد.
    # بی این برچسب، Prometheus عدد ورکرها را یک سری می‌دید که مدام «ریست» می‌شود و rate بی‌معنا بود؛ با آن، هر ورکر
    # سری جدا دارد و sum by (...) جمع درست را می‌دهد (monitoring/prometheus/alerts.yml).
    return f'worker="{os.getpid()}"'


def _labels(names: tuple[str, ...], values: tuple[str, ...], extra: str = "") -> str:
    parts = [f'{n}="{_esc(v)}"' for n, v in zip(names, values)]
    if extra:
        parts.append(extra)
    parts.append(_worker())
    return "{" + ",".join(parts) + "}"


class _Metric:
    kind = "untyped"

    def __init__(self, name: str, help_: str, labels: tuple[str, ...] = ()):
        self.name, self.help, self.label_names = name, help_, tuple(labels)
        self._lock = threading.Lock()
        REGISTRY.append(self)


class Counter(_Metric):
    kind = "counter"

    def __init__(self, name: str, help_: str, labels: tuple[str, ...] = ()):
        super().__init__(name, help_, labels)
        self._v: dict[tuple[str, ...], float] = {}

    def inc(self, *values: str, amount: float = 1.0) -> None:
        key = tuple(str(v) for v in values)
        with self._lock:
            self._v[key] = self._v.get(key, 0.0) + amount

    def value(self, *values: str) -> float:
        return self._v.get(tuple(str(v) for v in values), 0.0)

    def render(self) -> list[str]:
        with self._lock:
            return [f"{self.name}{_labels(self.label_names, k)} {v:g}" for k, v in sorted(self._v.items())]


class Histogram(_Metric):
    kind = "histogram"

    def __init__(self, name: str, help_: str, labels: tuple[str, ...] = (), buckets: tuple[float, ...] = _DEFAULT_BUCKETS):
        super().__init__(name, help_, labels)
        self.buckets = tuple(sorted(buckets))
        self._v: dict[tuple[str, ...], list[float]] = {}

    def observe(self, seconds: float, *values: str) -> None:
        key = tuple(str(v) for v in values)
        with self._lock:
            row = self._v.setdefault(key, [0.0] * (len(self.buckets) + 2))
            for i, b in enumerate(self.buckets):
                if seconds <= b:
                    row[i] += 1
            row[-2] += 1
            row[-1] += seconds

    def count(self, *values: str) -> float:
        row = self._v.get(tuple(str(v) for v in values))
        return row[-2] if row else 0.0

    def render(self) -> list[str]:
        out: list[str] = []
        with self._lock:
            for k, row in sorted(self._v.items()):
                for i, b in enumerate(self.buckets):
                    le = 'le="%g"' % b
                    out.append(f"{self.name}_bucket{_labels(self.label_names, k, le)} {row[i]:g}")
                inf = 'le="+Inf"'
                out.append(f"{self.name}_bucket{_labels(self.label_names, k, inf)} {row[-2]:g}")
                out.append(f"{self.name}_count{_labels(self.label_names, k)} {row[-2]:g}")
                out.append(f"{self.name}_sum{_labels(self.label_names, k)} {row[-1]:.6f}")
        return out


REGISTRY: list[_Metric] = []

HTTP_REQUESTS = Counter("qortex_http_requests_total", "HTTP requests", ("service", "method", "route", "status"))
HTTP_LATENCY = Histogram("qortex_http_request_duration_seconds", "HTTP request duration", ("service", "method", "route"))
EVENTS = Counter("qortex_events_total", "Domain events (quota use, exports, AI, scheduled reports …)", ("service", "event", "outcome"))
DURATION = Histogram("qortex_operation_duration_seconds", "Domain operation duration (calc, pdf, xlsx, ai …)",
                     ("service", "operation"), buckets=(0.01, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10, 30, 60))
_STARTED = time.time()


def render() -> bytes:
    lines = ["# HELP qortex_process_start_time_seconds Process start time", "# TYPE qortex_process_start_time_seconds gauge",
             f"qortex_process_start_time_seconds{{{_worker()}}} {_STARTED:.0f}"]
    for m in REGISTRY:
        lines += [f"# HELP {m.name} {m.help}", f"# TYPE {m.name} {m.kind}", *m.render()]
    return ("\n".join(lines) + "\n").encode("utf-8")


UNMATCHED = "{unmatched}"


def route_label(scope: dict) -> str:
    """v8.3.10: برچسب مسیر = الگوی مسیرِ FastAPI (مثل /api/v1/proposals/{proposal_id})، نه نشانیِ خام.

    پیش‌تر نشانیِ خام (فقط شناسه‌های uuid و عددی جایگزین می‌شد) کلید شمارنده بود؛ هر نشانیِ ساختگیِ تازه (ربات‌های
    اسکن، توکن‌ها و نام‌های تصادفی در مسیر) یک ردیف همیشگی در حافظهٔ هر ورکر می‌ساخت و حافظه بی‌سقف بالا می‌رفت.
    حالا مسیرِ نیافته («۴۰۴ بی مسیر») همه یک برچسب‌اند و تعداد ردیف‌ها به تعداد مسیرهای واقعی محدود است."""
    tpl = getattr(scope.get("route"), "path", None)   # APIRoute.matches → scope["route"]
    if isinstance(tpl, str) and tpl:
        return tpl[:120]
    return UNMATCHED


def normalize_route(path: str) -> str:
    p = _UUID_RE.sub("{id}", path.split("?")[0])
    p = _NUM_RE.sub("/{n}", p)
    return p[:120]


def event(service: str, name: str, outcome: str = "ok") -> None:
    EVENTS.inc(service, name, outcome)


class timed:

    def __init__(self, service: str, operation: str):
        self.service, self.operation = service, operation

    def __enter__(self) -> "timed":
        self.t0 = time.perf_counter()
        return self

    def __exit__(self, *exc: Any) -> None:
        DURATION.observe(time.perf_counter() - self.t0, self.service, self.operation)


def metrics_allowed(headers: Any) -> bool:
    token = os.environ.get("METRICS_TOKEN", "")
    if not token:
        return True
    auth = headers.get("authorization") or ""
    return auth == f"Bearer {token}"


class MetricsMiddleware:

    def __init__(self, app: Any, service: str) -> None:
        self.app, self.service = app, service

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return
        path = scope.get("path") or ""
        cid = ""
        for k, v in scope.get("headers") or []:
            if k.lower() == b"x-correlation-id":
                cid = v.decode("latin-1")[:64]
                break
        # v8.3.10: همان قاعدهٔ app/core/correlation.py — ۱ تا ۳۶ نویسهٔ امن، وگرنه شناسهٔ تازه
        if not _CID_OK.fullmatch(cid):
            cid = uuid.uuid4().hex
        token = CORRELATION.set(cid)
        status = {"code": 500}

        async def _send(msg: dict) -> None:
            if msg["type"] == "http.response.start":
                status["code"] = msg.get("status", 200)
                hs = list(msg.get("headers") or [])
                if not any(k.lower() == b"x-correlation-id" for k, _ in hs):
                    hs.append((b"x-correlation-id", cid.encode("latin-1")))
                msg = {**msg, "headers": hs}
            await send(msg)

        t0 = time.perf_counter()
        try:
            await self.app(scope, receive, _send)
        finally:
            CORRELATION.reset(token)
            if not path.endswith("/metrics"):
                route = route_label(scope)
                HTTP_REQUESTS.inc(self.service, scope.get("method", ""), route, str(status["code"]))
                HTTP_LATENCY.observe(time.perf_counter() - t0, self.service, scope.get("method", ""), route)
