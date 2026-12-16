# -*- coding: utf-8 -*-
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.exceptions import ValidationError
from app.core.security import CurrentUser, get_current_user
from app.services.finance_engine import compute_detailed_kpis

router = APIRouter(prefix="/calc", tags=["محاسبات مالی"])

TOLERANCE = 0.01


class CalcIn(BaseModel):
    draft: dict[str, Any]
    client_npv: float | None = None


@router.post("/proposals")
async def calculate(payload: CalcIn, user: CurrentUser = Depends(get_current_user)) -> dict[str, Any]:
    kpis = compute_detailed_kpis(payload.draft)

    if payload.client_npv is not None:
        server_npv = kpis["npv"]
        denom = max(abs(server_npv), 1.0)
        if abs(server_npv - payload.client_npv) / denom > TOLERANCE:
            raise ValidationError(
                f"نتیجهٔ محاسبهٔ مرورگر با سرور نمی‌خواند "
                f"(سرور: {server_npv}، مرورگر: {payload.client_npv}). صفحه را تازه کنید."
            )
    return kpis
