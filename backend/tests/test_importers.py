import io
from datetime import date
from decimal import Decimal as X
import pytest
from openpyxl import Workbook
from app.engines.ledger import Txn
from app.importers import build_preview, Mapping

CSV = b"Date,Description,Debit,Credit,ID\n2024-05-01,Coffee,5.00,,A1\n2024-05-02,Pay,,\"3,000.00\",A2\n2024-05-03,Bad,xx,,A3\n"
M = Mapping(date="Date", description="Description", debit="Debit", credit="Credit", external_id="ID")


def test_csv_preview_parses_decimals_and_flags_errors():
    p = build_preview(CSV, "s.csv", "chq", M, [])
    assert p.summary == {"total": 3, "importable": 2, "duplicates": 0, "errors": 1}
    assert p.rows[0].txn.amount == X("-5.00") and p.rows[1].txn.amount == X("3000.00")
    assert p.rows[0].raw["Debit"] == "5.00"          # original preserved


def test_duplicates_flagged_against_existing():
    ex = [Txn("old", "chq", date(2024, 5, 1), X("-5.00"), "x", external_id="A1")]
    p = build_preview(CSV, "s.csv", "chq", M, ex)
    assert p.rows[0].duplicate_of == "old" and p.summary["importable"] == 1


def test_xlsx_import_and_ambiguous_date_needs_format():
    wb = Workbook(); ws = wb.active
    ws.append(["Date", "Description", "Amount"]); ws.append(["03/04/2024", "Rent", "-1,200.10"])
    buf = io.BytesIO(); wb.save(buf)
    m = Mapping(date="Date", description="Description", amount="Amount", date_format="%d/%m/%Y")
    p = build_preview(buf.getvalue(), "s.xlsx", "chq", m, [])
    assert p.rows[0].txn.day == date(2024, 4, 3) and p.rows[0].txn.amount == X("-1200.10")


def test_rejects_other_extensions():
    with pytest.raises(ValueError):
        build_preview(b"x", "a.exe", "chq", M, [])
