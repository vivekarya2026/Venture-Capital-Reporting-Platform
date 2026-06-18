"""
Tests for LLM column mapping — all offline (the openai client is mocked).

Covers:
  - the engine parses renamed headers + a title row when given an explicit
    canonical-field → column-index mapping (what a confirmed mapping applies);
  - column_mapper.propose_mapping assembles the request and parses the result;
  - services.analyze_workbook returns 'ready' for an alias-matchable workbook and
    'unmappable' when headers mismatch and no provider is configured.
"""
from __future__ import annotations

import json
import sys
from types import ModuleType, SimpleNamespace

import openpyxl
import pytest

from engine import column_mapper, workbook

from .conftest import write_real_shape_workbook

# Compact messy sheets: title row on row 1, renamed headers on row 2.
MESSY_DEAL_HEADERS = ["Portfolio Company", "Stage", "Code", "Sector", "State",
                      "Invested ($)", "Residual", "IRR", "MOIC"]
DEAL_MAP = {"company": 0, "stage": 1, "spv_code": 2, "industry": 3, "company_status": 4,
            "total_invested": 5, "residual_value": 6, "irr_provided": 7, "moic_provided": 8}

MESSY_INV_HEADERS = ["LP", "Committed ($)", "Deal", "Security", "Entity", "Status",
                     "Fee", "Deal Total", "Pct", "Sector"]
INV_MAP = {"investor_name": 0, "commitment": 1, "company": 2, "security_type": 3,
           "entity_type": 4, "status": 5, "deal_fee": 6, "deal_total_investment": 7,
           "pct_of_entity": 8, "industry": 9}


def _write_messy(path) -> None:
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    ws = wb.create_sheet(workbook.DEAL_SHEET)
    ws.append(["Quarterly report — title row"])  # headers on row 2
    ws.append(MESSY_DEAL_HEADERS)
    ws.append(["Helios", "Series A", "HEL-1", "Fintech", "Active",
               500000.0, 700000.0, 0.5, 1.5])
    wsi = wb.create_sheet(workbook.INVESTOR_SHEET)
    wsi.append(["title"])
    wsi.append(MESSY_INV_HEADERS)
    wsi.append(["Alice", 500000.0, "Helios", "SAFE", "LLC,Individual",
                "Inactive_Dropped,Active", 250.0, 500000.0, 1.0, "Fintech"])
    wb.save(path)


# --- Engine: explicit mapping applies a confirmed mapping deterministically ---

def test_explicit_mapping_parses_renamed_headers(tmp_path):
    p = tmp_path / "messy.xlsx"
    _write_messy(p)

    # Default load can't alias-match these renamed headers.
    with pytest.raises(workbook.WorkbookContractError):
        workbook.load(p)

    data = workbook.load(
        p, deal_columns=DEAL_MAP, investor_columns=INV_MAP,
        deal_header_row=2, investor_header_row=2,
    )
    assert data.deals[0].company == "Helios"
    assert data.deals[0].total_invested == 500000.0
    assert data.deals[0].moic_provided == 1.5
    inv = data.commitments[0]
    assert inv.investor_name == "Alice"
    assert inv.email is None
    # Messy multi-values still split + flagged through the explicit path.
    assert inv.status_values == ["Inactive_Dropped", "Active"]
    assert inv.entity_type_values == ["LLC", "Individual"]


def test_incomplete_mapping_raises(tmp_path):
    p = tmp_path / "messy.xlsx"
    _write_messy(p)
    bad = dict(DEAL_MAP)
    bad["company"] = -1  # required field unassigned
    with pytest.raises(workbook.WorkbookContractError):
        workbook.load(p, deal_columns=bad, investor_columns=INV_MAP,
                      deal_header_row=2, investor_header_row=2)


def test_peek_sheets_returns_rows(tmp_path):
    p = tmp_path / "messy.xlsx"
    _write_messy(p)
    peek = workbook.peek_sheets(p)
    assert workbook.DEAL_SHEET in peek and workbook.INVESTOR_SHEET in peek
    assert peek[workbook.DEAL_SHEET][1] == MESSY_DEAL_HEADERS  # row 2 = headers


# --- column_mapper: request assembly + parsing (openai client mocked) ---

def _fake_openai_module():
    fake = ModuleType("openai")
    fake.APIError = type("APIError", (Exception,), {})
    fake.AuthenticationError = type("AuthenticationError", (fake.APIError,), {})
    fake.APIConnectionError = type("APIConnectionError", (fake.APIError,), {})
    fake.APITimeoutError = type("APITimeoutError", (fake.APIError,), {})
    fake.BadRequestError = type("BadRequestError", (fake.APIError,), {})
    return fake


def _install_fake_openai(monkeypatch, *, content=None, raise_exc=None):
    fake = _fake_openai_module()

    def _create(**kwargs):
        assert kwargs["model"]
        if raise_exc is not None:
            raise raise_exc
        msg = SimpleNamespace(content=content)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])

    class _Client:
        def __init__(self, base_url=None, api_key=None):
            assert base_url
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=_create))

    fake.OpenAI = _Client
    monkeypatch.setitem(sys.modules, "openai", fake)
    return fake


def test_propose_mapping_parses_result(monkeypatch):
    payload = {
        "header_row_index": 2,
        "mappings": [
            {"field": f, "source_column_index": i, "source_header": h, "confidence": 0.9}
            for (f, i), h in zip(DEAL_MAP.items(), MESSY_DEAL_HEADERS)
        ],
        "unmapped_fields": [],
    }
    _install_fake_openai(monkeypatch, content=f"Here:\n```json\n{json.dumps(payload)}\n```")
    rows = [["title"], MESSY_DEAL_HEADERS, ["Helios", "Series A", "HEL-1", "Fintech",
            "Active", 1, 1, 1, 1]]
    sm = column_mapper.propose_mapping(
        workbook.DEAL_SHEET, rows, column_mapper.DEAL_FIELD_DESCRIPTIONS,
        api_key="sk-test", base_url="https://api.openai.com/v1", model="gpt-4o-mini",
    )
    assert sm.header_row_index == 2
    assert {m.field for m in sm.mappings} == set(DEAL_MAP)


def test_propose_mapping_auth_error(monkeypatch):
    fake = _fake_openai_module()
    fake.OpenAI = lambda base_url=None, api_key=None: SimpleNamespace(
        chat=SimpleNamespace(completions=SimpleNamespace(
            create=lambda **k: (_ for _ in ()).throw(fake.AuthenticationError("nope"))
        ))
    )
    monkeypatch.setitem(sys.modules, "openai", fake)
    with pytest.raises(column_mapper.ColumnMappingError):
        column_mapper.propose_mapping(
            workbook.DEAL_SHEET, [["x"]], column_mapper.DEAL_FIELD_DESCRIPTIONS,
            api_key="k", base_url="https://api.openai.com/v1", model="gpt-4o-mini",
        )


# --- service: analyze_workbook routing ---

async def test_analyze_ready_for_aliasable_headers(tmp_path):
    from portal.services import analyze_workbook
    p = tmp_path / "real.xlsx"
    write_real_shape_workbook(p)
    result = await analyze_workbook(str(p), api_key=None, base_url=None, model="gpt-4o-mini")
    assert result.status == "ready"


async def test_analyze_unmappable_without_provider(tmp_path):
    from portal.services import analyze_workbook
    p = tmp_path / "messy.xlsx"
    _write_messy(p)
    result = await analyze_workbook(str(p), api_key=None, base_url=None, model="gpt-4o-mini")
    assert result.status == "unmappable"
