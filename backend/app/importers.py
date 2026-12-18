"""CSV/XLSX transaction import with preview. Pure: no DB, no network.
Parses to Txn rows (Decimal amounts, original text preserved in `raw`), flags duplicates against
existing rows, and never commits anything: the caller applies rows only after user approval.
Imported files are untrusted: only cell values are read; formulas are not evaluated."""
import csv, io, hashlib
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from app.engines.ledger import Txn, find_duplicates

MAX_ROWS = 50_000
DATE_FORMATS = ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d")


@dataclass
class Mapping:
    date: str
    description: str
    amount: str | None = None      # single signed column, or
    debit: str | None = None       # separate columns (positive numbers)
    credit: str | None = None
    external_id: str | None = None
    date_format: str | None = None  # explicit format avoids dd/mm vs mm/dd ambiguity


@dataclass
class Row:
    line: int
    txn: Txn | None
    raw: dict
    errors: list[str] = field(default_factory=list)
    duplicate_of: str | None = None


@dataclass
class Preview:
    file_sha256: str
    rows: list[Row]

    @property
    def ok_rows(self): return [r for r in self.rows if r.txn and not r.errors and not r.duplicate_of]
    @property
    def summary(self):
        return {"total": len(self.rows), "importable": len(self.ok_rows),
                "duplicates": sum(1 for r in self.rows if r.duplicate_of),
                "errors": sum(1 for r in self.rows if r.errors)}


def _money(s) -> Decimal:
    if isinstance(s, float):  # xlsx numeric cells: go through repr text, never binary arithmetic
        s = repr(s)
    t = str(s).strip().replace("$", "").replace(",", "").replace(" ", "")
    neg = t.startswith("(") and t.endswith(")")
    t = t.strip("()")
    try:
        v = Decimal(t)
    except InvalidOperation:
        raise ValueError(f"bad amount {s!r}")
    return -v if neg else v


def _date(s, fmt) -> date:
    if isinstance(s, datetime): return s.date()
    if isinstance(s, date): return s
    for f in ([fmt] if fmt else DATE_FORMATS):
        try: return datetime.strptime(str(s).strip(), f).date()
        except ValueError: pass
    raise ValueError(f"bad date {s!r}" + ("" if fmt else "; set date_format to disambiguate"))


def read_csv(data: bytes) -> list[dict]:
    text = data.decode("utf-8-sig")
    return list(csv.DictReader(io.StringIO(text)))


def read_xlsx(data: bytes) -> list[dict]:
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    ws = wb.worksheets[0]
    it = ws.iter_rows(values_only=True)
    head = [str(h).strip() if h is not None else "" for h in next(it)]
    return [dict(zip(head, r)) for r in it]


def build_preview(data: bytes, filename: str, account_id: str, mapping: Mapping, existing: list[Txn]) -> Preview:
    name = filename.lower()
    if name.endswith(".csv"): records = read_csv(data)
    elif name.endswith(".xlsx"): records = read_xlsx(data)
    else: raise ValueError("only .csv and .xlsx are accepted")
    if len(records) > MAX_ROWS: raise ValueError(f"too many rows (max {MAX_ROWS})")
    sha = hashlib.sha256(data).hexdigest()
    rows: list[Row] = []
    for i, rec in enumerate(records, start=2):
        errs = []
        try:
            d = _date(rec.get(mapping.date), mapping.date_format)
            if mapping.amount:
                amt = _money(rec.get(mapping.amount))
            else:
                deb = _money(rec.get(mapping.debit) or 0); cre = _money(rec.get(mapping.credit) or 0)
                amt = cre - deb
            desc = str(rec.get(mapping.description) or "").strip()
            ext = str(rec.get(mapping.external_id)).strip() if mapping.external_id and rec.get(mapping.external_id) else None
            txn = Txn(f"{sha[:12]}:{i}", account_id, d, amt, desc, ext)
        except (ValueError, TypeError) as exc:
            txn, errs = None, [str(exc)]
        rows.append(Row(i, txn, {k: ("" if v is None else str(v)) for k, v in rec.items()}, errs))
    dups = find_duplicates(existing, [r.txn for r in rows if r.txn])
    for r in rows:
        if r.txn and r.txn.id in dups: r.duplicate_of = dups[r.txn.id]
    return Preview(sha, rows)
