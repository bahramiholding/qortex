
from __future__ import annotations

import httpx

from ..config import settings
from ..engine.cost import BoqProvider, _item
from ..engine.money import dec
from ..engine.revenue import DriverError


class HttpBoqProvider(BoqProvider):
    def __init__(self, url: str, timeout: float = 5.0):
        self.url = url.rstrip("/")
        self.timeout = timeout

    def items(self, pattern: str, inputs: dict) -> list[dict]:
        try:
            r = httpx.post(f"{self.url}/boq", json={"pattern": pattern, "inputs": inputs}, timeout=self.timeout)
            r.raise_for_status()
            raw = r.json().get("items") or []
        except (httpx.HTTPError, ValueError) as exc:
            raise DriverError("سرویس متره‌ٔ بیرونی در دسترس نیست") from exc
        return [_item(x.get("title") or "قلم", dec(x["qty"]), x.get("unit") or "", dec(x["price"])) for x in raw]


def get_boq_provider() -> BoqProvider:
    if settings.boq_provider_url:
        return HttpBoqProvider(settings.boq_provider_url)
    return BoqProvider()
