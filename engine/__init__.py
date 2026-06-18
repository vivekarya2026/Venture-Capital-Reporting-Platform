"""
K Street reporting engine.

Entry point: engine.run(workbook_path, output_dir) → RunResult

`run`/`RunResult` are imported lazily so that the pure-Python numbers spine
(engine.workbook, engine.calculator, engine.validator, engine.charts) can be
imported and tested without pulling in WeasyPrint's native libraries, which the
renderer needs but compute does not.
"""
from __future__ import annotations

__all__ = ["run", "RunResult"]


def __getattr__(name: str):
    if name in ("run", "RunResult"):
        from .runner import RunResult, run
        return {"run": run, "RunResult": RunResult}[name]
    raise AttributeError(f"module 'engine' has no attribute {name!r}")
