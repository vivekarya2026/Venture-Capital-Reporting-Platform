"""
LLM-assisted column mapping.

When a workbook's headers don't match the exact contract in workbook.py, this
module asks an LLM to map the workbook's actual columns onto the required
schema and to detect which row holds the headers. It is the ONLY place an LLM
is used; it returns a proposed mapping that the operator confirms (and may edit)
before any generation runs. Generation itself never calls an LLM.

Provider-agnostic: any OpenAI-compatible Chat Completions endpoint works —
OpenAI, OpenRouter, Google Gemini's OpenAI-compat URL, or a local LLM
(Ollama / LM Studio / vLLM). The base URL, API key, and model are supplied per
call (operator-provided); nothing here reads global config, and the key is
never logged.
"""
from __future__ import annotations

import json
import re

from pydantic import BaseModel, ValidationError

# Human-readable descriptions of each canonical field, keyed by the canonical
# name in workbook.py. These steer the LLM's mapping. The yearly cash-flow block
# (integer year headers) is auto-detected by the parser, not mapped here.
DEAL_FIELD_DESCRIPTIONS: dict[str, str] = {
    "company": "Clean name of the portfolio company (the join key).",
    "investment_name": "Investment / round name, if separate from the company.",
    "stage": "Investment stage or round, e.g. Seed, Series A.",
    "spv_code": "The SPV code or deal code, e.g. PCA-1.",
    "industry": "The company's industry or sector.",
    "company_status": "Company status, e.g. Active or Exit.",
    "total_invested": "Total dollars invested into this company (proration denominator).",
    "residual_value": "Current unrealized / remaining value of the position.",
    "irr_provided": "The sheet's stated IRR for this company — a percentage or decimal.",
    "moic_provided": "The sheet's stated MOIC, e.g. 1.5 or 1.5x.",
}

INVESTOR_FIELD_DESCRIPTIONS: dict[str, str] = {
    "investor_name": "Full name or code of the investor / limited partner.",
    "email": "The investor's email address (may be absent).",
    "commitment": "Dollar amount this investor committed to the deal.",
    "company": "The portfolio company this commitment is for (the join key).",
    "security_type": "Security type, e.g. SAFE, Preferred Equity.",
    "entity_type": "Investing entity type, e.g. Individual, LLC, Trust, SD IRA.",
    "status": "Investor status, e.g. Active or Inactive_Dropped.",
    "deal_fee": "The deal fee charged to this investor (disclosed, not netted).",
    "deal_total_investment": "The deal's total investment amount (cross-check denominator).",
    "pct_of_entity": "This investor's percentage of the entity — percentage or decimal.",
    "industry": "The company's industry, as carried on the investor row.",
}


class ColumnMappingError(Exception):
    """Raised when the LLM mapping cannot be produced (no key, bad key, API error)."""


class FieldMapping(BaseModel):
    field: str                  # the required column name (exact contract key)
    source_column_index: int    # 0-based column index in the sheet; -1 if none fits
    source_header: str          # the actual header text at that column (may be "")
    confidence: float           # 0.0–1.0, the model's confidence in this match


class SheetMapping(BaseModel):
    header_row_index: int           # 1-based row number where the headers live
    mappings: list[FieldMapping]
    unmapped_fields: list[str]      # required fields the model could not place


def _format_grid(rows: list[list]) -> str:
    """Render the peeked rows with explicit 1-based row numbers and 0-based column indices."""
    lines = []
    for r, row in enumerate(rows, start=1):
        cells = " | ".join(f"[{c}]={str(val)[:40]!r}" for c, val in enumerate(row))
        lines.append(f"Row {r}: {cells}")
    return "\n".join(lines)


_SCHEMA_HINT = (
    '{"header_row_index": <int, 1-based>, '
    '"mappings": [{"field": "<required field name>", '
    '"source_column_index": <int 0-based, or -1 if absent>, '
    '"source_header": "<actual header text or empty>", '
    '"confidence": <number 0..1>}], '
    '"unmapped_fields": ["<required field with no column>"]}'
)


def _build_prompt(sheet_name: str, rows: list[list], field_descriptions: dict[str, str]) -> str:
    field_lines = "\n".join(f'  - "{name}": {desc}' for name, desc in field_descriptions.items())
    return (
        "You map spreadsheet columns onto a fixed schema for a financial reporting tool.\n"
        f"The data is in a sheet named {sheet_name!r}. Here are its first rows, with "
        "1-based row numbers and 0-based column indices:\n\n"
        f"{_format_grid(rows)}\n\n"
        "Required fields (exact names you must map TO):\n"
        f"{field_lines}\n\n"
        "Instructions:\n"
        "1. Identify the 1-based row that contains the column headers (there may be a "
        "title or blank rows above it).\n"
        "2. For each required field, choose the 0-based column index whose data best "
        "matches that field's meaning. Match on meaning, not exact spelling "
        "(e.g. 'Invested ($)' maps to 'Total Invested').\n"
        "3. If no column reasonably matches a required field, set source_column_index "
        "to -1 and include the field in unmapped_fields.\n"
        "4. Give a confidence between 0 and 1 for each mapping.\n"
        "Return every required field exactly once.\n\n"
        f"Respond with ONLY a JSON object of this shape (no prose, no code fences):\n{_SCHEMA_HINT}"
    )


def _extract_json(text: str) -> dict:
    """Pull a JSON object out of a model response that may include prose/code fences."""
    if not text:
        raise ColumnMappingError("The model returned an empty response.")
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    candidate = fenced.group(1) if fenced else text
    start, end = candidate.find("{"), candidate.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ColumnMappingError("The model did not return a JSON object.")
    try:
        return json.loads(candidate[start : end + 1])
    except json.JSONDecodeError as exc:
        raise ColumnMappingError("The model's response was not valid JSON.") from exc


def propose_mapping(
    sheet_name: str,
    rows: list[list],
    field_descriptions: dict[str, str],
    *,
    api_key: str | None,
    base_url: str,
    model: str,
    max_tokens: int = 2048,
) -> SheetMapping:
    """
    Ask an OpenAI-compatible LLM to map the sheet's columns onto the required
    fields. Works with OpenAI, OpenRouter, Gemini's compat endpoint, or a local
    server (no key needed there — a placeholder is sent so the client builds).

    Returns a SheetMapping. Raises ColumnMappingError on missing SDK, an
    unaccepted key, an unreachable endpoint, or an unusable response — the caller
    falls back to the plain contract error in that case.
    """
    try:
        import openai
    except ImportError as exc:  # SDK not installed
        raise ColumnMappingError(
            "The openai package is not installed; cannot auto-map columns."
        ) from exc

    client = openai.OpenAI(base_url=base_url, api_key=api_key or "no-key")
    messages = [{"role": "user", "content": _build_prompt(sheet_name, rows, field_descriptions)}]

    def _call(use_json_mode: bool):
        kwargs = {"model": model, "messages": messages, "max_tokens": max_tokens}
        if use_json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        return client.chat.completions.create(**kwargs)

    try:
        try:
            response = _call(use_json_mode=True)
        except openai.BadRequestError:
            # Some providers/models don't support response_format — retry plain.
            response = _call(use_json_mode=False)
    except openai.AuthenticationError as exc:
        raise ColumnMappingError("API key was not accepted by the LLM endpoint.") from exc
    except openai.APIConnectionError as exc:
        raise ColumnMappingError(
            "Couldn't reach the LLM endpoint — check the base URL."
        ) from exc
    except openai.APIError as exc:
        raise ColumnMappingError(f"Column-mapping service error: {exc}") from exc

    content = response.choices[0].message.content if response.choices else ""
    data = _extract_json(content or "")
    try:
        return SheetMapping.model_validate(data)
    except ValidationError as exc:
        raise ColumnMappingError("The model's mapping didn't match the expected shape.") from exc
