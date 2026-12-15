from __future__ import annotations

from typing import Any

MUTATING = {"POST", "PUT", "PATCH", "DELETE"}
SKIP_PREFIXES = ("/api/v1/auth/login", "/api/v1/auth/refresh", "/api/v1/auth/logout", "/api/v1/workspace/",
                 "/api/v1/internal/")


def _actor(request: Any) -> dict | None:
    st = getattr(request, "state", None)
    return getattr(st, "actor", None) if st is not None else None


def build_activity(request: Any) -> dict | None:
    if request is None or getattr(request, "method", "GET") not in MUTATING:
        return None
    path = request.url.path
    if not path.startswith("/api/v1/") or path.startswith(SKIP_PREFIXES):
        return None
    actor = _actor(request)
    if not actor:
        return None
    route = request.scope.get("route")
    template = getattr(route, "path_format", None) or getattr(route, "path", None) or path
    params = request.scope.get("path_params") or {}
    rid = next((str(v) for k, v in params.items() if k.endswith("id")), None)
    return {
        "action": "api.activity",
        "user_id": actor.get("user_id"),
        "org_id": actor.get("org_id"),
        "resource_type": template[:100],
        "resource_id": rid,
        "details": {"method": request.method, "path": path[:300]},
    }


async def record_activity(session: Any, request: Any) -> None:
    row = build_activity(request)
    if row is None:
        return
    from app.core.audit import AuditLog
    from app.core.client_ip import client_ip
    from app.core.logging import get_correlation_id
    session.add(AuditLog(
        user_id=row["user_id"], org_id=row["org_id"], action=row["action"], severity="low",
        resource_type=row["resource_type"], resource_id=row["resource_id"], success=True,
        ip_address=client_ip(request), user_agent=(request.headers.get("user-agent") or "")[:500],
        correlation_id=get_correlation_id(), details=row["details"],
    ))
