"""Compare the app's fund metrics with the author's spreadsheet (local check, reads sync/).

Usage (from api/): uv run python scripts/verify_spreadsheet.py BACKUP.fydb DINEROS.xlsx

Only rows whose cells are typed (not projected by a formula) are compared. Nothing from the
spreadsheet is stored; run it whenever the metric definitions or the data change.
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import asdict
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from cartos.domain.classification import Classifier
from cartos.domain.funds import PeriodRow, monthly_series, reference_date
from cartos.domain.loans import amortize, monthly_payment
from cartos.domain.treasury import build_treasury
from cartos.ingest.bluecoins.reader import BluecoinsReader

NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
MONEY_TOL = Decimal("0.02")
RATE_TOL = Decimal("0.0002")

Cell = tuple[str | None, bool]  # value, has_formula


def read_sheets(path: Path) -> dict[str, list[dict[str, Cell]]]:
    z = zipfile.ZipFile(path)
    shared = [
        "".join(t.text or "" for t in si.iter(f"{{{NS['m']}}}t"))
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS)
    ]
    rels = {
        r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    }
    book = ET.fromstring(z.read("xl/workbook.xml"))
    sheets: dict[str, list[dict[str, Cell]]] = {}
    for sheet in book.find("m:sheets", NS):  # type: ignore[union-attr]
        target = str(rels[sheet.get(f"{{{NS['r']}}}id")]).lstrip("/").removeprefix("xl/")
        root = ET.fromstring(z.read(f"xl/{target}"))
        rows: list[dict[str, Cell]] = []
        for row in root.findall(".//m:sheetData/m:row", NS):
            cells: dict[str, Cell] = {}
            for c in row.findall("m:c", NS):
                v, f = c.find("m:v", NS), c.find("m:f", NS)
                value = (
                    None
                    if v is None
                    else (shared[int(v.text or 0)] if c.get("t") == "s" else v.text)
                )
                col = "".join(ch for ch in c.get("r", "") if ch.isalpha())
                cells[col] = (value, f is not None)
            rows.append(cells)
        sheets[str(sheet.get("name"))] = rows
    return sheets


def num(cell: Cell | None) -> Decimal | None:
    if cell is None or cell[0] in (None, ""):
        return None
    try:
        return Decimal(str(cell[0]))
    except ArithmeticError:
        return None


def compare(
    name: str,
    sheet_rows: list[dict[str, Cell]],
    app: dict[date, Any],
    columns: dict[str, tuple[str, str]],
    typed_col: str,
) -> None:
    ok = bad = skipped = 0
    for cells in sheet_rows[1:]:
        month, year = num(cells.get("A")), num(cells.get("B"))
        if month is None or year is None:
            continue
        key = date(int(year), int(month), 1)
        typed = cells.get(typed_col)
        if typed is None or typed[1] or key not in app:
            skipped += 1  # projected by a formula, or not in the ledger
            continue
        row = app[key]
        for col, (attr, kind) in columns.items():
            expected = num(cells.get(col))
            actual = getattr(row, attr)
            if expected is None or actual is None:
                continue
            tol = MONEY_TOL if kind == "money" else RATE_TOL
            if abs(Decimal(actual) - expected) <= tol:
                ok += 1
            else:
                bad += 1
                got = f"{Decimal(actual):.6f}"
                print(f"  DIFF {name} {key:%Y-%m} {attr}: app {got} sheet {expected:.6f}")
    print(f"{name}: {ok} values match, {bad} differ, {skipped} sheet rows skipped (projected)")


def verify_treasury(ledger: Any, sheet_rows: list[dict[str, Cell]], today: date) -> None:
    """Position costs, total profit and peak invested against the Tesoro sheet."""
    ids = {a.id for a in ledger.accounts if a.name == "Banco de España"}
    summary = build_treasury(ledger, ids, Classifier(), today)

    costs: dict[str, Decimal] = {}
    for cells in sheet_rows[1:]:
        item, cost = cells.get("C", (None, False))[0], num(cells.get("E"))
        if item and item.count(".") == 1 and cost is not None and cost > 0:
            costs[item] = cost
    ok = bad = 0
    for p in summary.positions:
        expected = costs.get(p.id)
        if expected is None:
            continue
        if abs(p.cost - expected) <= MONEY_TOL:
            ok += 1
        else:
            bad += 1
            print(f"  DIFF Treasury {p.id} cost: app {p.cost:.2f} sheet {expected:.2f}")
    print(f"Treasury: {ok} position costs match, {bad} differ")

    # The sheet's totals row has no operation (column B) but sums cash flow (J) and peak (L).
    totals = next(
        (
            c
            for c in reversed(sheet_rows)
            if c.get("B", (None, False))[0] is None
            and num(c.get("J")) is not None
            and num(c.get("L")) is not None
        ),
        None,
    )
    if totals is not None:
        for label, got, col in (
            ("projected profit", summary.summary.projected_profit, "J"),
            ("peak invested", summary.summary.peak_nominal, "L"),
        ):
            want = num(totals.get(col))
            verdict = "match" if want is not None and abs(got - want) <= MONEY_TOL else "DIFF"
            print(f"  {label}: app {got:.2f}, sheet {want}  -> {verdict}")


def verify_mortgage(ledger: Any, sheet_rows: list[dict[str, Cell]]) -> None:
    """Payment, real payments month by month, and total interest against the Hipoteca sheet."""
    labelled = {
        (cells.get("A", (None, False))[0] or "").strip(): num(cells.get("B"))
        for cells in sheet_rows
    }
    principal, years = labelled.get("Cantidad"), labelled.get("Años")
    rate, sheet_payment = labelled.get("TIN bonificado"), labelled.get("Mensualidad (12 meses)")
    sheet_total = labelled.get("Total hipoteca")
    if None in (principal, years, rate, sheet_payment):
        print("Mortgage: sheet cells not found")
        return
    assert principal and years and rate and sheet_payment
    computed = monthly_payment(principal, rate, int(years) * 12)
    verdict = "match" if abs(computed - sheet_payment) <= MONEY_TOL else "DIFF"
    print(f"Mortgage: payment formula {computed} vs sheet {sheet_payment} -> {verdict}")

    mortgage = next((a for a in ledger.accounts if a.kind.value == "mortgage"), None)
    if mortgage is None:
        return
    real = [t for t in ledger.transfers() if t.to_account_id == mortgage.id and not t.scheduled]
    if not real:
        return
    schedule = amortize(
        balance=principal,
        annual_rate=rate,
        payment=sheet_payment,
        first_date=real[0].date.date(),
    )
    ok = bad = 0
    for transfer, row in zip(real, schedule.rows, strict=False):
        interest = sum((-e.amount for e in transfer.linked_expenses), Decimal(0))
        if (
            abs(transfer.amount - row.principal) <= MONEY_TOL
            and abs(interest - row.interest) <= MONEY_TOL
        ):
            ok += 1
        else:
            bad += 1
            print(
                f"  DIFF payment {row.number}: app {row.principal}/{row.interest} "
                f"bluecoins {transfer.amount}/{interest}"
            )
    print(f"  {ok} real payments reproduced to the cent, {bad} differ")
    if sheet_total is not None:
        gap = schedule.total_paid - sheet_total
        print(
            f"  total paid over the term: app {schedule.total_paid} vs sheet {sheet_total} "
            f"(difference {gap}, from rounding the last payment)"
        )


def main() -> int:
    backup, xlsx = Path(sys.argv[1]), Path(sys.argv[2])
    ledger = BluecoinsReader(backup).read().ledger
    sheets = read_sheets(xlsx)
    classifier, today = Classifier(), reference_date(ledger)
    accounts = {a.name: a.id for a in ledger.accounts}

    def series(account: str) -> dict[date, Any]:
        """App rows plus ``sheet_return``: the spreadsheet's formula (change / previous value)."""
        rows = monthly_series(ledger, accounts[account], classifier, as_of=today)
        out: dict[date, Any] = {}
        previous: PeriodRow | None = None
        for r in rows:
            sheet = (
                r.gain_change / previous.value
                if previous and previous.value > 0
                else r.market_return
            )
            out[r.period_start] = SimpleNamespace(**asdict(r), sheet_return=sheet)
            previous = r
        return out

    def show_dietz(name: str, rows: dict[date, Any]) -> None:
        print(f"{name}: monthly return, sheet formula vs Modified Dietz (the app's)")
        for key, r in rows.items():
            if r.sheet_return is None or r.period_return is None:
                continue
            print(
                f"  {key:%Y-%m}  sheet-style {r.sheet_return:>9.4%}  dietz {r.period_return:>9.4%}"
            )

    santander, vanguard = series("MiCartera Moderada"), series("Vanguard")
    compare(
        "Santander",
        sheets["Santander"],
        santander,
        {
            "C": ("contributions", "money"),
            "E": ("value", "money"),
            "F": ("invested", "money"),
            "G": ("market_gain", "money"),
            "H": ("market_return", "rate"),
            "I": ("gain_change", "money"),
            "J": ("sheet_return", "rate"),
            "L": ("ytd_gain", "money"),
        },
        typed_col="E",
    )
    compare(
        "Vanguard",
        sheets["Vanguard"],
        vanguard,
        {
            "C": ("contributions", "money"),
            "D": ("saveback", "money"),
            "F": ("value", "money"),
            "G": ("market_gain", "money"),
            "H": ("market_return", "rate"),
            "I": ("investor_gain", "money"),
            "J": ("investor_return", "rate"),
            "K": ("gain_change", "money"),
            "L": ("sheet_return", "rate"),
            "N": ("ytd_gain", "money"),
            "P": ("invested", "money"),
        },
        typed_col="F",
    )
    verify_treasury(ledger, sheets["Tesoro"], today)
    verify_mortgage(ledger, sheets["Hipoteca"])
    show_dietz("Vanguard", vanguard)
    show_dietz("Santander (last 6 months)", dict(list(santander.items())[-6:]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
