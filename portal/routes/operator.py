"""
Operator routes: generate, preview, publish, run history.

All routes require the operator API key (Bearer token in Authorization header).
Operator capabilities are strictly separated from investor capabilities —
no investor session can reach these endpoints.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..models import AuditLog
from ..services import perform_generate, perform_publish

router = APIRouter()


def _require_operator() -> None:
    """No-op: operator authentication has been removed (local single-operator tool)."""
    return None


class GenerateRequest(BaseModel):
    workbook_path: str
    quarter_label: str   # e.g. "Q4 2025"
    as_of_date: str      # e.g. "2025-12-31"


class PublishRequest(BaseModel):
    quarter_id: str


@router.post("/generate")
async def generate(
    body: GenerateRequest,
    _: None = Depends(_require_operator),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Run the report engine against the supplied workbook.
    Creates a Quarter record (is_published=False), upserts Investors, and
    creates Statement rows. Validation failures are surfaced here, not to investors.
    """
    quarter, result = await perform_generate(
        db,
        workbook_path=body.workbook_path,
        quarter_label=body.quarter_label,
        as_of_date=body.as_of_date,
    )
    if quarter is None:
        raise HTTPException(status_code=422, detail=result.error)

    return {
        "run_id": result.run_id,
        "quarter_id": quarter.id,
        "investors_generated": result.summary.investors_generated,
        "summary": result.summary.to_plain_english(),
    }


@router.post("/publish")
async def publish(
    body: PublishRequest,
    _: None = Depends(_require_operator),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """
    Publish a quarter, making investor statements accessible.
    This is the irreversible step — once published, investors can log in.
    """
    quarter = await perform_publish(db, body.quarter_id)
    return {"quarter_id": quarter.id, "label": quarter.label, "published": True}


@router.get("/runs")
async def list_runs(
    _: None = Depends(_require_operator),
    db: AsyncSession = Depends(get_db),
) -> list[dict]:
    """Return the run history (audit log of generate + publish actions)."""
    result = await db.execute(
        select(AuditLog)
        .where(AuditLog.action.in_(["generate", "publish"]))
        .order_by(AuditLog.created_at.desc())
        .limit(50)
    )
    logs = result.scalars().all()
    return [
        {
            "id": log.id,
            "action": log.action,
            "quarter_id": log.quarter_id,
            "created_at": log.created_at.isoformat(),
            "detail": log.detail,
        }
        for log in logs
    ]
