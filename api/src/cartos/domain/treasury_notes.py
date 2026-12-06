"""Parsing of the position notes the author keeps on treasury (Letras/Bonos) transactions.

Current format, one line per position:  ``pos=3.1; type=Letras; nominal=3000; term=6m``
Legacy format (older backups):          ``(3.1) 3000€ - 6 meses``  or just  ``(2.0)``
A transaction that touches two positions lists the one that matured first and the new one
second. Dates are never in the note: they are the transaction dates.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from enum import StrEnum


class PositionType(StrEnum):
    LETRA = "letra"
    BONO = "bono"


@dataclass(frozen=True, slots=True)
class PositionRef:
    id: str
    type: PositionType | None
    nominal: Decimal | None
    term_months: int | None


_STRUCTURED = re.compile(r"^\s*pos\s*=\s*(?P<id>\d+(?:\.\d+)?)\s*(?:;(?P<rest>.*))?$", re.I)
_LEGACY = re.compile(
    r"^\s*\((?P<id>\d+(?:\.\d+)?)\)\s*(?:(?P<nominal>\d+(?:[.,]\d+)?)\s*€\s*-\s*"
    r"(?P<n>\d+)\s*(?P<unit>mes(?:es)?|año(?:s)?))?\s*$",
    re.I,
)
_TERM = re.compile(r"^(?P<n>\d+)\s*(?P<unit>[my])$", re.I)


def normalize_id(raw: str) -> str:
    """``2`` and ``2.0`` are the same position."""
    return raw if "." in raw else f"{raw}.0"


def _type(raw: str) -> PositionType | None:
    value = raw.strip().lower()
    if value.startswith("letra"):
        return PositionType.LETRA
    if value.startswith("bono"):
        return PositionType.BONO
    return None


def _decimal(raw: str) -> Decimal | None:
    try:
        return Decimal(raw.strip().replace(",", "."))
    except InvalidOperation:
        return None


def _parse_structured(match: re.Match[str]) -> PositionRef:
    fields: dict[str, str] = {}
    for part in (match.group("rest") or "").split(";"):
        key, sep, value = part.partition("=")
        if sep:
            fields[key.strip().lower()] = value.strip()
    term = _TERM.match(fields.get("term", ""))
    months = None
    if term:
        months = int(term.group("n")) * (12 if term.group("unit").lower() == "y" else 1)
    return PositionRef(
        id=normalize_id(match.group("id")),
        type=_type(fields.get("type", "")),
        nominal=_decimal(fields["nominal"]) if "nominal" in fields else None,
        term_months=months,
    )


def _parse_legacy(match: re.Match[str]) -> PositionRef:
    if match.group("nominal") is None:
        return PositionRef(normalize_id(match.group("id")), None, None, None)
    years = match.group("unit").lower().startswith("a")
    n = int(match.group("n"))
    return PositionRef(
        id=normalize_id(match.group("id")),
        # In the legacy notes only bonds are quoted in years.
        type=PositionType.BONO if years else PositionType.LETRA,
        nominal=_decimal(match.group("nominal")),
        term_months=n * (12 if years else 1),
    )


def parse_notes(notes: str) -> tuple[PositionRef, ...]:
    """Positions referenced by a transaction's notes, in order; other lines are ignored."""
    refs: list[PositionRef] = []
    for line in notes.splitlines():
        if m := _STRUCTURED.match(line):
            refs.append(_parse_structured(m))
        elif m := _LEGACY.match(line):
            refs.append(_parse_legacy(m))
    return tuple(refs)
