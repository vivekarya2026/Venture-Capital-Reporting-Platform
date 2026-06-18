"""
Workbook parser and input contract.

Reads the two sheets from the K Street reporting workbook and returns typed,
validated data. The contract is expressed as clean canonical field names mapped
to a list of header aliases, so we are decoupled from the source workbook's
verbose, messy headers (e.g. "Entity Type (from Investing Entity) (from Capital
Commitments)"). Matching is whitespace/case tolerant; a missing required field
produces a plain-English error, never a stack trace.

Real workbook shape (verified):
  "IRR by Investment"       — headers on ROW 4; a blank column A; a yearly
                              cash-flow block (integer year headers 2013..2025);
                              15 portfolio companies.
  "Investments by Investor" — headers on ROW 1; 341 commitments; NO email column;
                              messy multi-values like "Inactive_Dropped,Active"
                              and "LLC,Individual".
"""
from __future__ import annotations

from pathlib import Path

import openpyxl
from pydantic import BaseModel, field_validator

# ---------------------------------------------------------------------------
# Sheet names + canonical field contract
# ---------------------------------------------------------------------------

DEAL_SHEET = "IRR by Investment"
INVESTOR_SHEET = "Investments by Investor"

# Default header rows for the real workbook (the deal sheet has 3 junk rows).
DEAL_HEADER_ROW = 4
INVESTOR_HEADER_ROW = 1

# Year-column auto-detection bounds (the cash-flow block widens in later vintages).
MIN_CASHFLOW_YEAR = 1990
MAX_CASHFLOW_YEAR = 2100

# Each canonical field maps to header aliases (first match wins) and whether it
# is required. Aliases are matched after whitespace-collapse + lowercase.
# (canonical_name, [aliases...], required)
DEAL_FIELDS: list[tuple[str, list[str], bool]] = [
    ("company", ["Company Name (Clean)", "Company", "Portfolio Company"], True),
    ("investment_name", ["Investment Name (Clean)", "Investment Name"], False),
    ("stage", ["Investment Stage", "Stage", "Round"], False),
    ("spv_code", ["SPV Code", "SPV"], False),
    ("industry", ["Industry"], False),
    ("company_status", ["Company Status", "Status"], False),
    ("total_invested", ["Investment amount", "Total Invested", "Invested", "Invested ($)"], True),
    ("residual_value", ["Residual Value", "Residual"], True),
    ("irr_provided", ["IRR", "Gross IRR"], False),
    ("moic_provided", ["MOIC", "Gross MOIC"], False),
]

INVESTOR_FIELDS: list[tuple[str, list[str], bool]] = [
    ("investor_name", ["Investor (from Capital Commitments)", "Investor Name", "Investor", "LP Name"], True),
    ("email", ["Email", "Contact Email", "Investor Email"], False),
    ("commitment", ["Investment Amount", "Commitment", "Committed ($)", "Committed"], True),
    ("company", ["Company (from Deal)", "Company", "Deal"], True),
    ("security_type", ["Security Type (from Deal)", "Security Type"], False),
    ("entity_type", ["Entity Type (from Investing Entity) (from Capital Commitments)", "Entity Type"], False),
    ("status", ["Status (from Investing Entity) (from Capital Commitments)", "Status"], False),
    ("deal_fee", ["Deal Fee Amount (from Capital Commitments)", "Deal Fee Amount", "Deal Fee"], False),
    ("deal_total_investment", ["Deal Total Investment Amount (from Deal)", "Deal Total Investment Amount", "Deal Total"], False),
    ("pct_of_entity", ["% of Entity (from Taxes K1s)", "% of Entity", "Ownership %"], False),
    ("industry", ["Industry"], False),
]

# Status / entity tokens that mean the position is live.
ACTIVE_TOKEN = "active"


# ---------------------------------------------------------------------------
# Parsed row models
# ---------------------------------------------------------------------------

class YearCashflow(BaseModel):
    year: int
    amount: float


def _to_float(v: object) -> float:
    """Coerce a cell to float; blanks → 0.0; strip $, commas, %; keep cents."""
    if v is None or v == "":
        return 0.0
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace("$", "").replace(",", "").replace("%", "")
    if s == "" or s == "-":
        return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def _to_optional_float(v: object) -> float | None:
    """Like _to_float but blanks → None, so reconciliation can skip absent values."""
    if v is None or str(v).strip() == "":
        return None
    return _to_float(v)


class DealRow(BaseModel):
    company: str
    investment_name: str = ""
    stage: str = ""
    spv_code: str = ""
    industry: str = ""
    company_status: str = ""
    total_invested: float = 0.0
    residual_value: float = 0.0
    cashflows: list[YearCashflow] = []
    irr_provided: float | None = None
    moic_provided: float | None = None
    review_flags: list[str] = []

    @field_validator("total_invested", "residual_value", mode="before")
    @classmethod
    def _coerce_numeric(cls, v: object) -> float:
        return _to_float(v)

    @property
    def is_exit(self) -> bool:
        return "exit" in (self.company_status or "").lower()


class InvestorCommitmentRow(BaseModel):
    investor_name: str
    email: str | None = None
    company: str
    commitment: float = 0.0
    pct_of_entity: float = 0.0
    security_type: str = ""
    entity_type: str = ""
    entity_type_values: list[str] = []
    status: str = ""
    status_values: list[str] = []
    deal_fee: float = 0.0
    deal_total_investment: float = 0.0
    industry: str = ""
    is_active: bool = True
    review_flags: list[str] = []

    @field_validator("commitment", "pct_of_entity", "deal_fee", "deal_total_investment", mode="before")
    @classmethod
    def _coerce_numeric(cls, v: object) -> float:
        return _to_float(v)


class WorkbookData(BaseModel):
    deals: list[DealRow]
    commitments: list[InvestorCommitmentRow]
    workbook_path: str
    sheet_names: list[str]
    # Non-fatal data-quality flags surfaced for operator review.
    review_flags: list[dict] = []


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

class WorkbookContractError(Exception):
    """Raised when the workbook violates the input contract."""


def load(
    path: str | Path,
    *,
    deal_columns: dict[str, int] | None = None,
    investor_columns: dict[str, int] | None = None,
    deal_header_row: int = DEAL_HEADER_ROW,
    investor_header_row: int = INVESTOR_HEADER_ROW,
) -> WorkbookData:
    """
    Parse the K Street reporting workbook into typed, validated rows.

    Columns are matched by canonical-field aliases on the header row. To apply a
    confirmed LLM column mapping, pass {canonical_field: 0-based col index} per
    sheet (and the 1-based header row); alias matching is then skipped for that
    sheet. Raises WorkbookContractError with a plain-English message on any
    missing sheet or unmappable required field.
    """
    path = Path(path)
    if not path.exists():
        raise WorkbookContractError(f"Workbook not found: {path}")

    try:
        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    except Exception as exc:
        raise WorkbookContractError(f"Could not open workbook: {exc}") from exc

    sheet_names = wb.sheetnames
    _require_sheet(sheet_names, DEAL_SHEET, path)
    _require_sheet(sheet_names, INVESTOR_SHEET, path)

    review_flags: list[dict] = []
    deals = _parse_deals(wb[DEAL_SHEET], explicit=deal_columns, header_row=deal_header_row)
    commitments = _parse_commitments(
        wb[INVESTOR_SHEET], explicit=investor_columns, header_row=investor_header_row, review=review_flags
    )
    wb.close()

    return WorkbookData(
        deals=deals,
        commitments=commitments,
        workbook_path=str(path),
        sheet_names=sheet_names,
        review_flags=review_flags,
    )


def peek_sheets(path: str | Path, n_rows: int = 12) -> dict[str, list[list]]:
    """
    Return the first `n_rows` rows of each required sheet WITHOUT enforcing the
    column contract. Feeds the LLM column mapper when alias matching fails. A
    missing required sheet is still a hard error.
    """
    path = Path(path)
    if not path.exists():
        raise WorkbookContractError(f"Workbook not found: {path}")
    try:
        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    except Exception as exc:
        raise WorkbookContractError(f"Could not open workbook: {exc}") from exc

    sheet_names = wb.sheetnames
    _require_sheet(sheet_names, DEAL_SHEET, path)
    _require_sheet(sheet_names, INVESTOR_SHEET, path)

    result: dict[str, list[list]] = {}
    for sheet in (DEAL_SHEET, INVESTOR_SHEET):
        ws = wb[sheet]
        rows: list[list] = []
        for row in ws.iter_rows(min_row=1, max_row=n_rows, values_only=True):
            rows.append(["" if cell is None else cell for cell in row])
        result[sheet] = rows
    wb.close()
    return result


# ---------------------------------------------------------------------------
# Header matching
# ---------------------------------------------------------------------------

def _norm(s: object) -> str:
    return " ".join(str(s).strip().lower().split())


def _require_sheet(sheet_names: list[str], name: str, path: Path) -> None:
    if name not in sheet_names:
        raise WorkbookContractError(
            f"Required sheet '{name}' not found in {path.name}. "
            f"Found sheets: {', '.join(sheet_names)}."
        )


def _header_cells(ws, header_row: int) -> list:
    for row in ws.iter_rows(min_row=header_row, max_row=header_row, values_only=True):
        return list(row)
    return []


def _match_columns(
    header_cells: list,
    fields: list[tuple[str, list[str], bool]],
    sheet_title: str,
) -> dict[str, int]:
    """Map canonical field → column index via alias matching. Raises on a missing
    required field."""
    normalized = {idx: _norm(c) for idx, c in enumerate(header_cells) if c not in (None, "")}
    col: dict[str, int] = {}
    missing_required: list[str] = []
    for canonical, aliases, required in fields:
        found = None
        for alias in aliases:
            na = _norm(alias)
            for idx, h in normalized.items():
                if h == na:
                    found = idx
                    break
            if found is not None:
                break
        if found is not None:
            col[canonical] = found
        elif required:
            missing_required.append(canonical)
    if missing_required:
        raise WorkbookContractError(
            f"Sheet '{sheet_title}' is missing required columns: "
            + ", ".join(f"'{c}'" for c in missing_required)
            + ". Confirm the column mapping and try again."
        )
    return col


def _apply_explicit(
    explicit: dict[str, int],
    fields: list[tuple[str, list[str], bool]],
    sheet_title: str,
) -> dict[str, int]:
    """Validate + use a confirmed LLM mapping (canonical field → col index)."""
    required = {c for c, _, req in fields if req}
    missing = {c for c in required if explicit.get(c, -1) is None or explicit.get(c, -1) < 0}
    if missing:
        raise WorkbookContractError(
            f"Sheet '{sheet_title}' column mapping is incomplete: "
            + ", ".join(f"'{c}'" for c in sorted(missing))
            + " not assigned to a column."
        )
    return {c: i for c, i in explicit.items() if i is not None and i >= 0}


def _locate_year_columns(header_cells: list) -> dict[int, int]:
    """Return {year: col_index} for integer-valued year headers in range."""
    years: dict[int, int] = {}
    for idx, cell in enumerate(header_cells):
        if cell is None:
            continue
        try:
            y = int(str(cell).strip())
        except (ValueError, TypeError):
            continue
        if MIN_CASHFLOW_YEAR <= y <= MAX_CASHFLOW_YEAR:
            years[y] = idx
    return dict(sorted(years.items()))


# ---------------------------------------------------------------------------
# Messy multi-value handling
# ---------------------------------------------------------------------------

def _split_multi(raw: object) -> list[str]:
    """Split a comma-joined messy cell into clean tokens. '' → []."""
    if raw is None:
        return []
    return [t.strip() for t in str(raw).split(",") if t.strip()]


def _cell(row: tuple, col: dict[str, int], field: str):
    """Safely read a mapped cell; None if the field is unmapped or out of range."""
    idx = col.get(field)
    if idx is None or idx >= len(row):
        return None
    return row[idx]


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def _parse_deals(ws, *, explicit, header_row) -> list[DealRow]:
    header_cells = _header_cells(ws, header_row)
    col = (
        _apply_explicit(explicit, DEAL_FIELDS, ws.title)
        if explicit is not None
        else _match_columns(header_cells, DEAL_FIELDS, ws.title)
    )
    year_cols = _locate_year_columns(header_cells)

    deals: list[DealRow] = []
    for i, row in enumerate(ws.iter_rows(min_row=header_row + 1, values_only=True), start=header_row + 1):
        company = _cell(row, col, "company")
        if company is None or str(company).strip() == "":
            continue
        try:
            cashflows = [
                YearCashflow(year=y, amount=_to_float(row[idx] if idx < len(row) else 0.0))
                for y, idx in year_cols.items()
            ]
            deals.append(DealRow(
                company=str(company).strip(),
                investment_name=str(_cell(row, col, "investment_name") or "").strip(),
                stage=str(_cell(row, col, "stage") or "").strip(),
                spv_code=str(_cell(row, col, "spv_code") or "").strip(),
                industry=str(_cell(row, col, "industry") or "").strip(),
                company_status=str(_cell(row, col, "company_status") or "").strip(),
                total_invested=_cell(row, col, "total_invested"),
                residual_value=_cell(row, col, "residual_value"),
                cashflows=cashflows,
                irr_provided=_to_optional_float(_cell(row, col, "irr_provided")),
                moic_provided=_to_optional_float(_cell(row, col, "moic_provided")),
            ))
        except Exception as exc:
            raise WorkbookContractError(
                f"Row {i} in '{DEAL_SHEET}' could not be parsed: {exc}"
            ) from exc
    return deals


def _parse_commitments(ws, *, explicit, header_row, review) -> list[InvestorCommitmentRow]:
    header_cells = _header_cells(ws, header_row)
    col = (
        _apply_explicit(explicit, INVESTOR_FIELDS, ws.title)
        if explicit is not None
        else _match_columns(header_cells, INVESTOR_FIELDS, ws.title)
    )

    rows: list[InvestorCommitmentRow] = []
    for i, row in enumerate(ws.iter_rows(min_row=header_row + 1, values_only=True), start=header_row + 1):
        name = _cell(row, col, "investor_name")
        if name is None or str(name).strip() == "":
            continue

        status_raw = _cell(row, col, "status")
        entity_raw = _cell(row, col, "entity_type")
        status_values = _split_multi(status_raw)
        entity_values = _split_multi(entity_raw)
        is_active = (not status_values) or any(t.lower() == ACTIVE_TOKEN for t in status_values)

        row_flags: list[str] = []
        if len(status_values) > 1:
            msg = f"status has multiple values: {status_raw}"
            row_flags.append(msg)
            review.append({"sheet": INVESTOR_SHEET, "row": i, "field": "status",
                           "raw": str(status_raw), "message": msg})
        if len(entity_values) > 1:
            msg = f"entity type has multiple values: {entity_raw}"
            row_flags.append(msg)
            review.append({"sheet": INVESTOR_SHEET, "row": i, "field": "entity_type",
                           "raw": str(entity_raw), "message": msg})

        email_raw = _cell(row, col, "email")
        email = str(email_raw).strip() if email_raw not in (None, "") else None

        try:
            rows.append(InvestorCommitmentRow(
                investor_name=str(name).strip(),
                email=email,
                company=str(_cell(row, col, "company") or "").strip(),
                commitment=_cell(row, col, "commitment"),
                pct_of_entity=_cell(row, col, "pct_of_entity"),
                security_type=str(_cell(row, col, "security_type") or "").strip(),
                entity_type=str(entity_raw or "").strip(),
                entity_type_values=entity_values,
                status=str(status_raw or "").strip(),
                status_values=status_values,
                deal_fee=_cell(row, col, "deal_fee"),
                deal_total_investment=_cell(row, col, "deal_total_investment"),
                industry=str(_cell(row, col, "industry") or "").strip(),
                is_active=is_active,
                review_flags=row_flags,
            ))
        except Exception as exc:
            raise WorkbookContractError(
                f"Row {i} in '{INVESTOR_SHEET}' could not be parsed: {exc}"
            ) from exc
    return rows
