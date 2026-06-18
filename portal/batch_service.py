"""
Batch generation: compute → (optional) narrate → render each PDF → zip, updating
a durable BatchJob row so the SPA can poll "47 of 81". Per-report failures are
isolated: one bad report names itself and the rest still ship. Runs in a
FastAPI BackgroundTask with its own DB session.
"""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

from fastapi.concurrency import run_in_threadpool

from .config import settings
from .database import AsyncSessionLocal
from .llm import get_provider
from .llm import features
from .models import BatchJob, ReportArtifact


async def run_batch(
    job_id: str,
    *,
    quarter_label: str,
    workbook_path: str,
    deal_columns: dict | None = None,
    investor_columns: dict | None = None,
    deal_header_row: int | None = None,
    investor_header_row: int | None = None,
    residual_convention: str = "year_end",
    include_narratives: bool = True,
) -> None:
    # Lazy imports keep WeasyPrint out of the import path until a batch runs.
    from engine import calculator, renderer, workbook

    async with AsyncSessionLocal() as db:
        job = await db.get(BatchJob, job_id)
        if job is None:
            return
        job.status = "running"
        await db.commit()

        try:
            load_kw = dict(deal_columns=deal_columns, investor_columns=investor_columns)
            if deal_header_row is not None:
                load_kw["deal_header_row"] = deal_header_row
            if investor_header_row is not None:
                load_kw["investor_header_row"] = investor_header_row
            data = await run_in_threadpool(lambda: workbook.load(workbook_path, **load_kw))
            calc = calculator.compute(data, residual_convention=residual_convention)
        except Exception as exc:
            job.status = "failed"
            job.failures_json = json.dumps([{"report": "ingest", "error": str(exc)}])
            await db.commit()
            return

        provider = await get_provider(db) if include_narratives else None
        job.total = len(calc.investors) + 1
        await db.commit()

        output_dir = Path(settings.output_dir)
        env = renderer.make_env()
        failures: list[dict] = []
        ai_skipped = False
        pdf_paths: list[Path] = []

        for inv in calc.investors:
            try:
                narrative = None
                skipped = False
                if include_narratives and provider is not None:
                    r = await run_in_threadpool(features.narrate_investor, provider, inv, calc.portfolio)
                    narrative, skipped = r["narrative"], r["ai_skipped"]
                    ai_skipped = ai_skipped or skipped
                pdf = await run_in_threadpool(
                    renderer.render_investor_pdf, inv, output_dir, quarter_label,
                    narrative=narrative, narrative_ai_skipped=skipped,
                    residual_convention=residual_convention, env=env,
                )
                pdf_paths.append(pdf)
                db.add(ReportArtifact(
                    run_id=job.id, quarter_id=job.quarter_id, investor_id=None,
                    artifact_type="investor", pdf_path=str(pdf), narrative_text=narrative,
                ))
            except Exception as exc:  # isolate: one bad report never sinks the batch
                failures.append({"report": inv.investor_name, "error": str(exc)})
                job.failed_count = len(failures)
            job.completed += 1
            job.failures_json = json.dumps(failures)
            job.ai_skipped = ai_skipped
            await db.commit()

        # Syndicate report
        try:
            sn = None
            sn_skipped = False
            if include_narratives and provider is not None:
                r = await run_in_threadpool(features.narrate_syndicate, provider, calc.portfolio, len(calc.investors))
                sn, sn_skipped = r["narrative"], r["ai_skipped"]
                ai_skipped = ai_skipped or sn_skipped
            spdf = await run_in_threadpool(
                renderer.render_syndicate_pdf, calc.portfolio, output_dir, quarter_label,
                narrative=sn, narrative_ai_skipped=sn_skipped,
                residual_convention=residual_convention, env=env,
            )
            pdf_paths.append(spdf)
            db.add(ReportArtifact(
                run_id=job.id, quarter_id=job.quarter_id, artifact_type="syndicate",
                pdf_path=str(spdf), narrative_text=sn,
            ))
        except Exception as exc:
            failures.append({"report": "SYNDICATE_REPORT", "error": str(exc)})
        job.completed += 1

        # Package the zip
        try:
            zip_path = renderer.quarter_dir_for(output_dir, quarter_label) / f"batch_{job.id}.zip"
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
                for p in pdf_paths:
                    z.write(p, arcname=Path(p).name)
            job.zip_path = str(zip_path)
            job.status = "done"
        except Exception as exc:
            failures.append({"report": "ZIP", "error": str(exc)})
            job.status = "failed"

        job.failures_json = json.dumps(failures)
        job.failed_count = len(failures)
        job.ai_skipped = ai_skipped
        await db.commit()
