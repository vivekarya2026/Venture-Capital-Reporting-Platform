"""
Report email delivery — confirm before send.

Flow: upload an investor→email sheet and preview the full match list (no-email
rows flagged, nothing sent) → confirm to dispatch → poll progress → retry
failures. Sending uses SMTP (portal.report_email); the Resend magic-link path is
untouched.
"""
from __future__ import annotations

import secrets
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import openpyxl

from ..config import settings
from ..database import AsyncSessionLocal, get_db
from ..models import EmailDelivery, EmailSendJob
from ..report_email import send_report_email, smtp_configured
from ._deps import require_operator

router = APIRouter(dependencies=[Depends(require_operator)])


# ---------------------------------------------------------------------------
# Bodies
# ---------------------------------------------------------------------------

class WorkbookRef(BaseModel):
    workbook_path: str
    deal_columns: dict[str, int] | None = None
    investor_columns: dict[str, int] | None = None
    deal_header_row: int | None = None
    investor_header_row: int | None = None


class DeliveryItem(BaseModel):
    investor_name: str
    email: str | None = None
    pdf_path: str | None = None


class SendBody(BaseModel):
    quarter_label: str
    deliveries: list[DeliveryItem]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _safe_filename(name: str) -> str:
    import re
    return re.sub(r"[^a-z0-9_-]", "_", name.lower()).strip("_")


def _parse_email_sheet(path: str) -> dict[str, str]:
    """Map normalized investor name → email from the uploaded .xlsx (row 1 headers)."""
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    ws = wb[wb.sheetnames[0]]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    if not rows:
        return {}
    headers = [str(c).strip().lower() if c is not None else "" for c in rows[0]]
    name_idx = next((i for i, h in enumerate(headers) if "name" in h or "investor" in h), 0)
    email_idx = next((i for i, h in enumerate(headers) if "email" in h), None)
    if email_idx is None:
        return {}
    out: dict[str, str] = {}
    for r in rows[1:]:
        if name_idx >= len(r) or email_idx >= len(r):
            continue
        name, email = r[name_idx], r[email_idx]
        if name and email:
            out[str(name).strip().lower()] = str(email).strip()
    return out


def _investor_names(ref: WorkbookRef) -> list[str]:
    from engine import workbook
    kw: dict = {}
    if ref.deal_columns:
        kw["deal_columns"] = ref.deal_columns
    if ref.investor_columns:
        kw["investor_columns"] = ref.investor_columns
    if ref.deal_header_row is not None:
        kw["deal_header_row"] = ref.deal_header_row
    if ref.investor_header_row is not None:
        kw["investor_header_row"] = ref.investor_header_row
    data = workbook.load(ref.workbook_path, **kw)
    # Preserve first-seen order.
    seen, names = set(), []
    for c in data.commitments:
        if c.investor_name not in seen:
            seen.add(c.investor_name)
            names.append(c.investor_name)
    return names


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/email/preview")
async def email_preview(
    upload: UploadFile = File(...),
    quarter_label: str = Form(...),
    workbook_path: str = Form(...),
) -> dict:
    """Match each investor's generated PDF to an email. Sends nothing."""
    if not smtp_configured():
        raise HTTPException(status_code=400, detail="SMTP is not configured in Settings.")

    uploads = Path(settings.output_dir) / "_uploads"
    uploads.mkdir(parents=True, exist_ok=True)
    sheet = uploads / f"emails_{secrets.token_hex(4)}.xlsx"
    sheet.write_bytes(await upload.read())

    email_map = await run_in_threadpool(_parse_email_sheet, str(sheet))
    names = await run_in_threadpool(_investor_names, WorkbookRef(workbook_path=workbook_path))
    quarter_dir = Path(settings.output_dir) / _safe_filename(quarter_label)

    matches, no_email = [], []
    for name in names:
        pdf = quarter_dir / f"investor_{_safe_filename(name)}.pdf"
        email = email_map.get(name.strip().lower())
        row = {"investor_name": name, "email": email, "pdf_path": str(pdf) if pdf.exists() else None,
               "pdf_exists": pdf.exists()}
        if email:
            row["status"] = "matched"
            matches.append(row)
        else:
            row["status"] = "no_email, will not send"
            no_email.append(row)
    return {"matches": matches, "no_email": no_email,
            "send_count": len(matches), "missing_count": len(no_email)}


@router.post("/email/send")
async def email_send(body: SendBody, background: BackgroundTasks, db: AsyncSession = Depends(get_db)) -> dict:
    if not smtp_configured():
        raise HTTPException(status_code=400, detail="SMTP is not configured in Settings.")
    sendable = [d for d in body.deliveries if d.email and d.pdf_path]
    if not sendable:
        raise HTTPException(status_code=400, detail="No deliverable reports (need an email and a PDF).")

    job = EmailSendJob(status="queued", total=len(sendable))
    db.add(job)
    await db.commit()
    await db.refresh(job)
    for d in sendable:
        db.add(EmailDelivery(job_id=job.id, investor_name=d.investor_name, email=d.email,
                             pdf_path=d.pdf_path, status="queued"))
    await db.commit()

    background.add_task(_run_send, job.id, body.quarter_label)
    return {"job_id": job.id, "queued": len(sendable)}


@router.get("/email/{job_id}")
async def email_status(job_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    job = await db.get(EmailSendJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    res = await db.execute(select(EmailDelivery).where(EmailDelivery.job_id == job_id))
    rows = res.scalars().all()
    return {
        "status": job.status, "total": job.total, "sent": job.sent, "failed": job.failed,
        "results": [{"investor_name": r.investor_name, "email": r.email,
                     "status": r.status, "error": r.error} for r in rows],
    }


@router.post("/email/{job_id}/retry")
async def email_retry(job_id: str, background: BackgroundTasks, db: AsyncSession = Depends(get_db)) -> dict:
    res = await db.execute(
        select(EmailDelivery).where(EmailDelivery.job_id == job_id, EmailDelivery.status == "failed")
    )
    failed = res.scalars().all()
    if not failed:
        raise HTTPException(status_code=400, detail="No failed deliveries to retry.")
    for r in failed:
        r.status = "queued"
    job = await db.get(EmailSendJob, job_id)
    if job:
        job.status = "queued"
    await db.commit()
    background.add_task(_run_send, job_id, "")
    return {"job_id": job_id, "retrying": len(failed)}


# ---------------------------------------------------------------------------
# Background sender (own session)
# ---------------------------------------------------------------------------

async def _run_send(job_id: str, quarter_label: str) -> None:
    async with AsyncSessionLocal() as db:
        job = await db.get(EmailSendJob, job_id)
        if job is None:
            return
        job.status = "running"
        await db.commit()

        res = await db.execute(
            select(EmailDelivery).where(EmailDelivery.job_id == job_id, EmailDelivery.status.in_(["queued"]))
        )
        for d in res.scalars().all():
            try:
                await run_in_threadpool(
                    send_report_email, to=d.email, investor_name=d.investor_name,
                    quarter=quarter_label or "your", pdf_path=d.pdf_path,
                )
                d.status = "sent"
                job.sent += 1
            except Exception as exc:
                d.status = "failed"
                d.error = str(exc)
                job.failed += 1
            d.attempts += 1
            await db.commit()

        job.status = "done"
        await db.commit()
