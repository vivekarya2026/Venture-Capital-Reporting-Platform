"""Shared route dependencies.

Operator auth was removed (this is a local single-operator tool). `require_operator`
is kept as a no-op so existing `Depends(require_operator)` wiring still resolves —
every operator route now allows the request through, with no Bearer token required.
"""
from __future__ import annotations


def require_operator() -> None:
    """No-op: operator authentication has been removed."""
    return None
