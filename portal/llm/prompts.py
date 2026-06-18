"""
Loads the single universal system prompt (shared by all five features) and
exposes the TASK labels. The prompt lives in a file so it can be reviewed and
edited without touching code; it is read once at import.
"""
from __future__ import annotations

from pathlib import Path

SYSTEM_PROMPT = (Path(__file__).parent / "universal-llm-system-prompt.md").read_text(encoding="utf-8")

# TASK labels — must match the headings in the system prompt.
INVESTOR_NARRATIVE = "investor_narrative"
SYNDICATE_NARRATIVE = "syndicate_narrative"
RECONCILIATION_EXPLAINER = "reconciliation_explainer"
PORTFOLIO_QA = "portfolio_qa"
REPORT_BUILDER = "report_builder"
WEB_RESEARCH = "web_research"
INVESTOR_EMAIL_DRAFT = "investor_email_draft"
