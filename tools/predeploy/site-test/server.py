#!/usr/bin/env python3
"""بک‌اند آزمایشیِ سایت معرفی برای آزمون سرتاسری مرورگر — با کدِ واقعی نگهبان محتوا (ContentGuardMiddleware)
و منبع نسخهٔ قوانین (terms_source)؛ رفتار و شکل پاسخ‌ها همان مسیرهای apps/api/app/routers/{site_content,public}.py.

  python3 server.py <پوشهٔ dist> [پورت]       (پیش‌فرض 8765)

مسیرها: /api/v1/site/content (GET/PUT، PUT فقط با توکن سوپرادمین)، /site/content/rollback، /site/terms/current،
/public/{stats,plans,rates,site-content}، /auth/{refresh,me}، و همتای مسیرهای Next: /api/public/{stats,rates},
/api/revalidate-site. هر درخواست در /__log ثبت می‌شود."""
import copy
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "apps" / "api"))

import uvicorn  # noqa: E402
from starlette.applications import Starlette  # noqa: E402
from starlette.requests import Request  # noqa: E402
from starlette.responses import FileResponse, JSONResponse  # noqa: E402
from starlette.routing import Route  # noqa: E402

from app.core.content_guard import ContentGuardMiddleware  # noqa: E402
from app.services.terms_source import current_terms, validate_terms_version  # noqa: E402

DIST = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "dist")
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 8765
TOKEN = "sa-token"

STATE = {
    "row": {"content": {"hero": {"title": "عنوانِ ذخیره‌شده روی سرور"}, "seo": {"title": "کورتکس — عنوان سئوی سرور"}},
            "previous": None, "version": 4, "updated_at": datetime.now(UTC).isoformat()},
    "stats": {"orgs": 37, "users": 1234, "licenses": 21, "proposals": 456},
    "plans": [
        {"id": "p1", "name": "پلن پایه (از سرور)", "price": 120_000_000, "durationDays": 365, "maxProposals": 10, "maxUsers": 3,
         "freeProposals": 1, "subjectType": "organization", "description": "برای شروع", "features": ["خروجی اکسل"], "isPopular": False},
        {"id": "p2", "name": "پلن حرفه‌ای (از سرور)", "price": 480_000_000, "durationDays": 365, "maxProposals": 100, "maxUsers": 20,
         "freeProposals": 0, "subjectType": "organization", "description": "برای تیم‌ها", "features": ["گردش‌کار تأیید", "خروجی PDF"], "isPopular": True},
    ],
    "rates": [{"code": "USD", "name": "دلار آمریکا", "rialRate": 1_234_567}, {"code": "EUR", "name": "یورو", "rialRate": 1_345_678},
              {"code": "AED", "name": "درهم امارات", "rialRate": 336_000}, {"code": "GOLD18", "name": "طلای ۱۸ عیار", "rialRate": 98_765_432}],
}
LOG: list[dict] = []


def _out():
    r = STATE["row"]
    return {"content": r["content"], "version": r["version"], "updated_at": r["updated_at"]}


async def site_content(req: Request):
    if req.method == "GET":
        return JSONResponse(_out())
    if req.headers.get("authorization") != f"Bearer {TOKEN}":
        return JSONResponse({"detail": "احراز هویت لازم است"}, 401)
    body = await req.json()
    # همان قرارداد SiteContentIn: { content: dict } — بدنهٔ بی‌پوشش ۴۲۲ می‌گیرد (مثل FastAPI)
    if not isinstance(body, dict) or not isinstance(body.get("content"), dict):
        return JSONResponse({"detail": [{"loc": ["body", "content"], "msg": "Field required", "type": "missing"}]}, 422)
    if (err := validate_terms_version(body["content"])):
        return JSONResponse({"detail": err}, 422)
    r = STATE["row"]
    r["previous"], r["content"] = r["content"], body["content"]
    r["version"] += 1
    r["updated_at"] = datetime.now(UTC).isoformat()
    return JSONResponse(_out())


async def rollback(req: Request):
    r = STATE["row"]
    if not r["previous"]:
        return JSONResponse({"detail": "نسخهٔ قبلی برای بازگشت وجود ندارد."}, 404)
    r["content"], r["previous"] = r["previous"], r["content"]
    r["version"] += 1
    return JSONResponse(_out())


async def terms_current(req: Request):
    t = current_terms(STATE["row"]["content"], None)
    return JSONResponse(t)


async def refresh(req: Request):
    return JSONResponse({"access_token": TOKEN, "refresh_token": ""})


async def me(req: Request):
    return JSONResponse({"user_id": "sa-1", "email": "owner@qortex.ir", "full_name": "سوپرادمین", "role": "super_admin",
                         "org_id": None, "is_2fa_enabled": True, "recovery_codes_remaining": 10})


async def public(req: Request):
    k = req.path_params["k"]
    if k == "site-content":
        return JSONResponse({"content": STATE["row"]["content"], "version": STATE["row"]["version"]})
    if k == "rates":
        return JSONResponse({"rates": STATE["rates"], "source": "panel", "updatedAt": datetime.now(UTC).isoformat()})
    return JSONResponse(copy.deepcopy(STATE[k]))


async def next_public(req: Request):
    """همتای مسیرهای Next (app/api/public/*) — همان رفتار حالت api: پراکسی به بک‌اند."""
    k = req.path_params["k"]
    if k == "stats":
        return JSONResponse(STATE["stats"])
    codes = [c for c in (req.query_params.get("codes") or "").split(",") if c]
    rates = [r for r in STATE["rates"] if not codes or r["code"] in codes]
    return JSONResponse({"rates": rates, "source": "panel", "updatedAt": datetime.now(UTC).isoformat()})


async def revalidate(req: Request):
    return JSONResponse({"ok": True})


async def log(req: Request):
    return JSONResponse(LOG)


async def static(req: Request):
    p = req.path_params.get("p") or "index.html"
    f = (DIST / p).resolve()
    if not str(f).startswith(str(DIST.resolve())) or not f.is_file():
        f = DIST / "index.html"
    return FileResponse(f)


routes = [
    Route("/api/v1/site/content", site_content, methods=["GET", "PUT"]),
    Route("/api/v1/site/content/rollback", rollback, methods=["POST"]),
    Route("/api/v1/site/terms/current", terms_current),
    Route("/api/v1/auth/refresh", refresh, methods=["POST"]),
    Route("/api/v1/auth/me", me),
    Route("/api/v1/public/{k}", public),
    Route("/api/public/{k}", next_public),
    Route("/api/revalidate-site", revalidate, methods=["POST"]),
    Route("/__log", log),
    Route("/{p:path}", static),
]


class Log:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].startswith("/api"):
            entry = {"method": scope["method"], "path": scope["path"], "status": None}
            LOG.append(entry)

            async def s(msg):
                if msg["type"] == "http.response.start":
                    entry["status"] = msg["status"]
                await send(msg)
            return await self.app(scope, receive, s)
        return await self.app(scope, receive, send)


app = Starlette(routes=routes)
app = ContentGuardMiddleware(app)        # همان میان‌افزار واقعی سرور: بدنهٔ مخرب یا بیش از حد بلند → ۴۲۲
app = Log(app)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
