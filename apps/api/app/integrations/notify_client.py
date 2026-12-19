
from __future__ import annotations

from typing import Any

import httpx


class NotifyClient:
    def __init__(self, base_url: str, api_key: str, timeout: float = 10.0):
        self.base_url = base_url.rstrip("/")
        self._headers = {"X-API-Key": api_key, "Content-Type": "application/json"}
        self._timeout = timeout

    async def send(
        self, *, external_user_id: str, title: str, message: str,
        channels: list[str] | None = None, type: str = "user", priority: str = "medium",
        data: dict | None = None, action_url: str | None = None, org_id: str | None = None,
        idempotency_key: str | None = None, contact_email: str | None = None, contact_phone: str | None = None,
        email_template_code: str | None = None, email_template_vars: dict | None = None,
    ) -> dict[str, Any]:
        payload = {
            "external_user_id": external_user_id, "org_id": org_id, "type": type, "priority": priority,
            "title": title, "message": message, "data": data or {}, "action_url": action_url,
            "channels": channels or ["in_app"], "idempotency_key": idempotency_key,
            "contact_email": contact_email, "contact_phone": contact_phone,
            "email_template_code": email_template_code, "email_template_vars": email_template_vars or {},
        }
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(f"{self.base_url}/notifications/send", json=payload, headers=self._headers)
            resp.raise_for_status()
            return resp.json()

    async def broadcast(
        self, *, external_user_ids: list[str], title: str, message: str,
        channels: list[str] | None = None, type: str = "system", priority: str = "medium",
        data: dict | None = None, org_id: str | None = None,
        contact_emails: dict[str, str] | None = None, contact_phones: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        payload = {
            "external_user_ids": external_user_ids, "org_id": org_id, "type": type, "priority": priority,
            "title": title, "message": message, "data": data or {}, "channels": channels or ["in_app"],
            "contact_emails": contact_emails or {}, "contact_phones": contact_phones or {},
        }
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(f"{self.base_url}/notifications/broadcast", json=payload, headers=self._headers)
            resp.raise_for_status()
            return resp.json()

    async def issue_user_token(
        self, *, external_user_id: str, org_id: str | None = None,
        display_name: str | None = None, expires_minutes: int = 60,
    ) -> dict[str, Any]:
        payload = {
            "external_user_id": external_user_id, "org_id": org_id,
            "display_name": display_name, "expires_minutes": expires_minutes,
        }
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(f"{self.base_url}/auth/user-token", json=payload, headers=self._headers)
            resp.raise_for_status()
            return resp.json()

    async def create_scheduled_rule(
        self, *, external_user_id: str, rule_key: str, target_date: str, title_template: str,
        message_template: str, offsets_days: list[int] | None = None, channels: list[str] | None = None,
        org_id: str | None = None, email_template_code: str | None = None,
    ) -> dict[str, Any]:
        payload = {
            "external_user_id": external_user_id, "org_id": org_id, "rule_key": rule_key,
            "target_date": target_date, "offsets_days": offsets_days or [30, 7, 1],
            "title_template": title_template, "message_template": message_template,
            "channels": channels or ["in_app", "email"], "email_template_code": email_template_code,
        }
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.post(f"{self.base_url}/scheduled-rules", json=payload, headers=self._headers)
            resp.raise_for_status()
            return resp.json()
