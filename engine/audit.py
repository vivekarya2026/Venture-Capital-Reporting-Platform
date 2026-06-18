"""
Run summary and audit log.

After each generation run, writes a structured summary to:
  {output_dir}/runs/{timestamp}_run_summary.json

Records workbook path, timestamp, quarter label, counts, the advisory
reconciliation flags, data-quality review flags, and the residual-value
convention used. Reconciliation is advisory, so a run with flags is still a
successful run.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .renderer import RendererResult
from .validator import ReconciliationResult


@dataclass
class RunSummary:
    run_id: str
    timestamp_utc: str
    workbook_path: str
    quarter_label: str
    investors_generated: int
    investors_failed: list[tuple[str, str]]
    syndicate_report_generated: bool
    reconciliation_all_clear: bool
    reconciliation_flags: list[dict]
    review_flags: list[dict]
    residual_convention: str
    output_dir: str

    # Back-compat fields derived from reconciliation, so older callers that read
    # validation_passed / validation_failures keep working during the pivot.
    validation_passed: bool = field(default=True)
    validation_failures: list[dict] = field(default_factory=list)

    @classmethod
    def build(
        cls,
        run_id: str,
        workbook_path: str,
        quarter_label: str,
        reconciliation: ReconciliationResult,
        render: RendererResult,
        output_dir: Path,
        review_flags: list[dict],
        residual_convention: str,
    ) -> "RunSummary":
        flags = reconciliation.to_dicts()
        warns = [f for f in flags if f.get("severity") == "warn"]
        return cls(
            run_id=run_id,
            timestamp_utc=datetime.now(timezone.utc).isoformat(),
            workbook_path=workbook_path,
            quarter_label=quarter_label,
            investors_generated=len(render.investor_pdfs),
            investors_failed=render.failed_investors,
            syndicate_report_generated=render.syndicate_pdf is not None,
            reconciliation_all_clear=reconciliation.all_clear,
            reconciliation_flags=flags,
            review_flags=review_flags,
            residual_convention=residual_convention,
            output_dir=str(output_dir),
            validation_passed=reconciliation.all_clear,
            validation_failures=warns,
        )

    def to_plain_english(self) -> str:
        lines = [
            f"Run {self.run_id} — {self.quarter_label}",
            f"  Workbook: {self.workbook_path}",
            f"  Timestamp: {self.timestamp_utc}",
            f"  Investors generated: {self.investors_generated}",
            f"  Residual convention: {self.residual_convention}",
        ]
        if self.investors_failed:
            lines.append(f"  Failed: {len(self.investors_failed)}")
            for name, err in self.investors_failed:
                lines.append(f"    - {name}: {err}")
        lines.append(f"  Syndicate report: {'generated' if self.syndicate_report_generated else 'FAILED'}")
        if self.reconciliation_all_clear:
            lines.append("  Reconciliation: all checks passed")
        else:
            lines.append(f"  Reconciliation: {len(self.reconciliation_flags)} flag(s)")
            for f in self.reconciliation_flags:
                lines.append(f"    - [{f['deal']}] ({f['severity']}) {f['message']}")
        if self.review_flags:
            lines.append(f"  Data review: {len(self.review_flags)} item(s) flagged")
        return "\n".join(lines)


def write(summary: RunSummary, output_dir: Path) -> Path:
    runs_dir = output_dir / "runs"
    runs_dir.mkdir(parents=True, exist_ok=True)
    ts = summary.timestamp_utc.replace(":", "-").replace(".", "-")
    out_path = runs_dir / f"{ts}_{summary.run_id}_run_summary.json"
    out_path.write_text(json.dumps(asdict(summary), indent=2))
    return out_path
