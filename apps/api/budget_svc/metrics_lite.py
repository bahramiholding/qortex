"""Budget module metrics (restructure phase 3C).

One implementation, two independent instances: the code of app/kernel/metrics_lite.py runs here in this module's
own namespace, so the budget keeps its own registry, counters and correlation-ID context variable, exactly as
with its former copy. Prometheus scrapes core and the budget service as separate targets
(infra/monitoring/prometheus/prometheus.yml); a shared registry would mix their series.
"""
from pathlib import Path as _Path

_KERNEL = _Path(__file__).resolve().parents[1] / "app" / "kernel" / "metrics_lite.py"
exec(compile(_KERNEL.read_text(encoding="utf-8"), str(_KERNEL), "exec"), globals())  # noqa: S102 - our own source file
