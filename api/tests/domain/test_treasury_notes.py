from decimal import Decimal

from cartos.domain.treasury_notes import PositionType, normalize_id, parse_notes


def test_structured_note() -> None:
    (ref,) = parse_notes("pos=3.1; type=Letras; nominal=3000; term=6m")
    assert (ref.id, ref.type, ref.nominal, ref.term_months) == (
        "3.1",
        PositionType.LETRA,
        Decimal(3000),
        6,
    )


def test_structured_note_with_years_and_bono() -> None:
    (ref,) = parse_notes("pos=2.0; type=Bonos; nominal=2000; term=3y")
    assert (ref.type, ref.term_months) == (PositionType.BONO, 36)


def test_minimal_structured_note() -> None:
    (ref,) = parse_notes("pos=2")
    assert (ref.id, ref.type, ref.nominal, ref.term_months) == ("2.0", None, None, None)


def test_two_positions_keep_their_order() -> None:
    refs = parse_notes(
        "pos=3.1; type=Letras; nominal=3000; term=6m\npos=3.2; type=Letras; nominal=2000; term=6m"
    )
    assert [r.id for r in refs] == ["3.1", "3.2"]
    assert [r.nominal for r in refs] == [Decimal(3000), Decimal(2000)]


def test_legacy_notes() -> None:
    (letra,) = parse_notes("(3.1) 3000€ - 6 meses")
    assert (letra.id, letra.type, letra.nominal, letra.term_months) == (
        "3.1",
        PositionType.LETRA,
        Decimal(3000),
        6,
    )
    (bono,) = parse_notes("(2.0) 2000€ - 3 años")
    assert (bono.type, bono.term_months) == (PositionType.BONO, 36)
    (bare,) = parse_notes("(2.0)")
    assert (bare.id, bare.type, bare.nominal) == ("2.0", None, None)


def test_legacy_two_lines_with_trailing_spaces() -> None:
    refs = parse_notes("(3.0) 3000€ - 6 meses  \n(3.1) 3000€ - 6 meses")
    assert [r.id for r in refs] == ["3.0", "3.1"]


def test_unrelated_notes_are_ignored() -> None:
    assert parse_notes("") == ()
    assert parse_notes("Rey León") == ()
    assert parse_notes('"Gladiolos" para alguien') == ()


def test_id_normalisation() -> None:
    assert normalize_id("2") == "2.0"
    assert normalize_id("3.1") == "3.1"
