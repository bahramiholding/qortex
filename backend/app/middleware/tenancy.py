
from __future__ import annotations

import re
from dataclasses import dataclass

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.config import settings

SLUG_RE = re.compile(r"^[a-z0-9]([a-z0-9-]{1,28}[a-z0-9])$")

TENANT_EXEMPT_PREFIXES = (
    "/health", "/metrics", "/docs", "/redoc", "/openapi.json",
    "/api/v1/auth", "/api/v1/admin", "/api/v1/licensing/admin",
    "/api/v1/api-access", "/api/v1/deployments",
)


@dataclass(frozen=True)
class ResolvedTenant:
    id: str
    org_id: str
    slug: str
    mode: str
    status: str
    data_residency: str

    @property
    def is_usable(self) -> bool:
        return self.status == "active"


def _strip_port(host: str) -> str:
    return host.split(":", 1)[0].strip().lower()


def extract_slug(host: str, path: str, header_slug: str | None) -> tuple[str | None, str]:
    base = settings.PLATFORM_DOMAIN.lower()
    h = _strip_port(host or "")

    if h and not h.endswith(base) and h not in ("localhost", "127.0.0.1"):
        return h, "custom_domain"

    if h.endswith("." + base):
        label = h[: -len("." + base)]
        if "." not in label and label not in ("app", "www", "api"):
            return label, "subdomain"

    m = re.match(r"^/t/([a-z0-9-]{3,30})(/|$)", path or "")
    if m:
        return m.group(1), "path"

    if header_slug:
        return header_slug.strip().lower(), "header"

    return None, "none"


class TenancyMiddleware(BaseHTTPMiddleware):

    def __init__(self, app, resolver):
        super().__init__(app)
        self._resolve = resolver

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        request.state.tenant = None

        if any(path.startswith(p) for p in TENANT_EXEMPT_PREFIXES):
            return await call_next(request)

        slug, mode = extract_slug(
            request.headers.get("host", ""),
            path,
            request.headers.get("x-qortex-tenant"),
        )
        if slug is None:
            return await call_next(request)

        if mode != "custom_domain" and not SLUG_RE.match(slug):
            return JSONResponse({"detail": "شناسهٔ مستأجر معتبر نیست"}, status_code=400)

        tenant = await self._resolve(slug, mode)
        if tenant is None:
            return JSONResponse({"detail": "مستأجر یافت نشد"}, status_code=404)
        if not tenant.is_usable:
            return JSONResponse(
                {"detail": "دسترسی این مجموعه موقتاً تعلیق شده است. با پشتیبانی تماس بگیرید."},
                status_code=403,
            )

        request.state.tenant = tenant
        response = await call_next(request)
        response.headers["X-Qortex-Tenant"] = tenant.slug
        return response


def require_tenant_match(request: Request, org_id) -> None:
    tenant = getattr(request.state, "tenant", None)
    if tenant is None:
        return
    if str(org_id) != str(tenant.org_id):
        from app.core.exceptions import ForbiddenError

        raise ForbiddenError("این منبع متعلق به مجموعهٔ دیگری است")


