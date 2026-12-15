from __future__ import annotations

import ipaddress
import os
from functools import lru_cache
from typing import Any

_DEFAULT = "127.0.0.0/8,::1/128,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7"


@lru_cache(maxsize=1)
def _trusted() -> tuple[Any, ...]:
    raw = os.environ.get("TRUSTED_PROXY_CIDRS", _DEFAULT)
    nets = []
    for part in raw.split(","):
        part = part.strip()
        if part:
            try:
                nets.append(ipaddress.ip_network(part, strict=False))
            except ValueError:
                continue
    return tuple(nets)


def _is_trusted(ip: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(addr in n for n in _trusted())


def client_ip(request: Any) -> str:
    peer = getattr(getattr(request, "client", None), "host", None) or "unknown"
    if not _is_trusted(peer):
        return peer
    xff = request.headers.get("X-Forwarded-For", "") if getattr(request, "headers", None) is not None else ""
    hops = [h.strip() for h in xff.split(",") if h.strip()]
    for hop in reversed(hops):
        if not _is_trusted(hop):
            return hop
    return peer
