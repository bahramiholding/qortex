
from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

import conftest as C
from test_flow import _build_example


async def main(out: Path) -> None:
    _reset_schema()
    import httpx
    from budget_svc.core_client import CoreClient, set_core
    from budget_svc.main import app

    core = C.FakeCore()
    set_core(CoreClient(base_url="http://core.test", service_key=C.settings.service_key,
                        transport=httpx.MockTransport(core.handler)))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://b") as client:
        oid = core.add_org("شرکت خدماتی شهرک صنعتی نمونه")
        ids = {k: core.add_user(oid, r, n) for k, r, n in (
            ("admin", "org_admin", "مریم احمدی"), ("finance", "analyst", "رضا کریمی"),
            ("expert", "analyst", "سارا نوری"), ("council", "viewer", "دکتر حسین مرادی"),
            ("unit", "analyst", "علی صالحی"), ("viewer", "viewer", "نگار رستمی"))}
        A = {k: C.Actor(client, v) for k, v in ids.items()}
        await A["admin"].req("PUT", "/profile", json={"kind": "estate_service"})
        dep = core.orgs[oid]["departments"][0]["id"]
        for k, role in (("finance", "finance_manager"), ("expert", "budget_expert"),
                        ("council", "council_member"), ("viewer", "viewer")):
            await A["admin"].req("PUT", "/members", json={"user_id": ids[k], "role": role})
        await A["admin"].req("PUT", "/members", json={"user_id": ids["unit"], "role": "unit_owner", "unit_id": dep})
        for code, title in (("4.01.01", "حقوق اداری"), ("4.01.02", "حقوق خدماتی و نگهبانی"),
                            ("1.01.01", "حق شارژ"), ("1.01.09", "وصول معوقات شارژ")):
            await A["finance"].req("POST", "/chart", json={"code": code, "title": title})
        await A["finance"].req("POST", "/activities", json={"program": "خدمات شهرک", "title": "نگهداری زیرساخت",
                                                            "owner_unit_id": dep, "kpi_name": "کیلومتر معبر نگهداری‌شده"})
        org = {"org_id": oid, "ids": ids, "A": A, "unit_dep": dep, "core": core}
        F, CO = A["finance"], A["council"]
        bid = await _build_example(org)
        draft_snapshot = await _snap_budget(F, bid)

        await F.w("POST", f"/budgets/{bid}/submit", bid)
        await CO.w("POST", f"/budgets/{bid}/review", bid, json={"comment": "در کمیسیون بودجه بررسی شد"})
        await CO.w("POST", f"/budgets/{bid}/approve", bid, json={
            "approval_ref": {"number": "۱۴۰۴/۱۲۷", "date": "1404/12/20", "file_ref": "مصوبه-مجمع.pdf"}})
        await F.w("POST", f"/budgets/{bid}/execute", bid)
        b = (await F.req("GET", f"/budgets/{bid}")).json()

        rows = []
        bias = {"1.01.01": 0.78, "1.03": 0.70, "1.02": 0.95, "1.06": 0.9, "1.07": 1.0, "1.01.09": 0.5,
                "4.02": 1.25, "4.04": 1.0, "4.01.01": 1.0, "4.01.02": 1.02, "4.03": 0.6, "4.05": 0.9,
                "5.01": 0.7, "5.02": 0.4, "5.05": 0.85}
        for m in range(1, 8):
            for l in b["lines"]:
                amt = int(l["amount_current"] or 0)
                k = bias.get(l["chart_code"], 0.9) * (1 + 0.04 * ((m * 7 + len(l["chart_code"])) % 5 - 2))
                paid = int(amt / 12 * k)
                row = {"code": l["chart_code"], "period": f"1405-{m:02d}", "paid": paid, "doc_ref": f"S-{m}{l['chart_code']}"}
                if l["kind"] == "use":
                    row["committed"] = int(paid * 1.1)
                rows.append(row)
        r = await F.w("POST", f"/budgets/{bid}/actuals", bid, json={"rows": rows, "source": "api"})
        assert r.status_code == 200, r.text
        lines = {l["chart_code"]: l for l in b["lines"]}
        await F.w("POST", f"/budgets/{bid}/changes", bid, json={"kind": "transfer", "reason": "افزایش مصرف برق ایستگاه پمپاژ", "items": [
            {"line_id": lines["4.03"]["id"], "delta": -900_000_000}, {"line_id": lines["4.02"]["id"], "delta": 900_000_000}]})
        ch = (await F.req("GET", f"/budgets/{bid}/changes")).json()["items"][0]
        await F.w("POST", f"/budgets/{bid}/changes/{ch['id']}/approve", bid, json={"comment": "تأیید مدیر مالی"})
        await F.w("POST", f"/budgets/{bid}/changes", bid, json={"kind": "supplement", "reason": "کمک تازهٔ شرکت استانی برای تصفیه‌خانه", "items": [
            {"line_id": lines["1.07"]["id"], "delta": 15_000_000_000},
            {"new_chart_code": "5.04", "new_title": "بهسازی تصفیه‌خانه", "delta": 15_000_000_000}]})
        prs = (await F.req("GET", f"/budgets/{bid}/projects")).json()["items"]
        for pr, prog in zip(prs, ("0.42", "0.18", "0.30")):
            await F.w("PATCH", f"/budgets/{bid}/projects/{pr['id']}/progress", bid, json={"progress_pct": prog})

        exec_snapshot = await _snap_budget(F, bid)
        exec_snapshot["monitor"] = {str(m): (await F.req("GET", f"/budgets/{bid}/monitor", params={"month": m})).json()
                                    for m in range(1, 8)}
        exec_snapshot["alerts"] = (await F.req("GET", f"/budgets/{bid}/alerts")).json()["items"]
        exec_snapshot["closing"] = (await F.req("GET", f"/budgets/{bid}/closing-report")).json()
        exec_snapshot["allotments"] = (await F.req("GET", f"/budgets/{bid}/allotments")).json()["items"]

        r = await F.req("POST", "/budgets", json={"fiscal_year": 1406, "origin": "copy_approved", "title": "بودجهٔ سال ۱۴۰۶"})
        nb = r.json()["id"]
        await F.w("POST", f"/budgets/{nb}/compute", nb)
        next_snapshot = await _snap_budget(F, nb)
        next_snapshot["compare"] = (await F.req("GET", "/reports/compare", params={"budget_id": nb})).json()
        exec_snapshot["compare"] = (await F.req("GET", "/reports/compare", params={"budget_id": bid})).json()

        data = {
            "generated_from": "services/budget — اجرای واقعی مثال بخش ۱۴٫۱ سند",
            "me": {k: (await A[k].req("GET", "/me")).json() for k in ("admin", "finance", "expert", "council", "unit", "viewer")},
            "profile": (await F.req("GET", "/profile")).json()["profile"],
            "chart": (await F.req("GET", "/chart")).json()["items"],
            "activities": (await F.req("GET", "/activities")).json()["items"],
            "members": (await A["admin"].req("GET", "/members")).json()["items"],
            "departments": core.orgs[oid]["departments"],
            "org_users": [u for u in core.users.values() if u["org_id"] == oid],
            "arrears": (await F.req("GET", "/arrears")).json()["items"],
            "budgets": (await F.req("GET", "/budgets")).json()["items"],
            "snapshots": {bid: exec_snapshot, nb: next_snapshot},
            "draft_example": draft_snapshot,
        }
    out.write_text(
        "/* ⚠️ فایل تولیدشده — دستی ویرایش نکنید.\n"
        "   منبع: services/budget/tools/make_frontend_fixture.py (اجرای واقعی سرویس بودجه)\n"
        "   کاربرد: حالت mock فرانت و پیش‌نمایش. */\n"
        "/* eslint-disable */\n"
        f"export const BUDGET_FIXTURE: any = {json.dumps(data, ensure_ascii=False, indent=1)};\n",
        encoding="utf-8")
    print(f"✓ {out} ({out.stat().st_size // 1024} KB)")


def _reset_schema() -> None:
    import os
    import subprocess

    from sqlalchemy import create_engine, text
    eng = create_engine(C._sync_url(C.TEST_DB))
    with eng.begin() as c:
        c.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        c.execute(text("CREATE SCHEMA public"))
    eng.dispose()
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(ROOT), os.environ.get("PYTHONPATH", "")])}
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, env=env, check=True,
                   capture_output=True)


async def _snap_budget(F, bid: str) -> dict:
    return {
        "budget": (await F.req("GET", f"/budgets/{bid}")).json(),
        "validation": (await F.req("POST", f"/budgets/{bid}/validate")).json(),
        "projects": (await F.req("GET", f"/budgets/{bid}/projects")).json()["items"],
        "changes": (await F.req("GET", f"/budgets/{bid}/changes")).json()["items"],
        "history": (await F.req("GET", f"/budgets/{bid}/history", params={"limit": 60})).json()["items"],
    }


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("fixture.ts")))
