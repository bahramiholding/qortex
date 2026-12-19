"""Restructure phase 4 - site module (new test): writing and rolling back site content behaves the same after the
layer split. Runs with real SQLAlchemy (api image / CI); skipped in the stub environment."""
from __future__ import annotations

import asyncio
import uuid

import pytest

pytest.importorskip("sqlalchemy")


class FakeDB:
    def __init__(self):
        self.added, self.flushed = [], 0

    def add(self, row):
        self.added.append(row)

    async def flush(self):
        self.flushed += 1


def _run(coro):
    return asyncio.run(coro)


def test_first_write_creates_version_1_and_reports_default_terms(monkeypatch):
    from app.modules.site.services import site_content_service as svc
    from app.modules.site.repositories import site_content_repository as repo

    async def none(db):
        return None
    monkeypatch.setattr(repo, "get", none)
    db, uid = FakeDB(), uuid.uuid4()
    row, before = _run(svc.save_new_version(db, {"hero": {"t": "x"}}, uid))
    assert db.added == [row] and db.flushed == 1
    assert row.version == 1 and row.content == {"hero": {"t": "x"}} and row.updated_by == uid
    assert before == "default"


def test_next_write_keeps_previous_and_bumps_version(monkeypatch):
    from app.modules.site.models.site_content import SiteContent
    from app.modules.site.repositories import site_content_repository as repo
    from app.modules.site.services import site_content_service as svc

    existing = SiteContent(content={"a": 1}, version=4)

    async def get(db):
        return existing
    monkeypatch.setattr(repo, "get", get)
    db = FakeDB()
    row, _ = _run(svc.save_new_version(db, {"a": 2}, uuid.uuid4()))
    assert row is existing and db.added == [] and row.version == 5
    assert row.content == {"a": 2} and row.previous_content == {"a": 1}
    svc.swap_to_previous(row)
    assert row.content == {"a": 1} and row.previous_content == {"a": 2} and row.version == 6


def test_controller_keeps_authorization_and_audit_in_place():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "app/modules/site/api/site_content.py").read_text(encoding="utf-8")
    for fn in ("async def write_site_content", "async def rollback_site_content"):
        body = src.split(fn)[1].split("\n@router")[0]
        assert 'user.role != "super_admin"' in body and "AuditService" in body and "await db.commit()" in body, fn
