"""The kinder name reader for proposals (PDF-Maintenance ticket 20261205-06, R9): the dates, authors and tags a
person writes into a name in the ways the strict import does not read. It reads; it applies nothing."""

from __future__ import annotations

import pytest

from caixa.library.names import read

IDENTITIES = {"rui pereira": "Rui Pereira", "tony knight": "Tony Knight", "ze": "José Costa", "banco atlantico": "Banco Atlântico"}


def _date(name: str) -> tuple[str | None, str | None]:
    found = read(name, IDENTITIES)
    return found.date, found.precision


# --- Dates (T01) -------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "date", "precision"),
    [
        ("2024-03-12 Checking Statement.pdf", "2024-03-12", "day"),
        ("2024_03_12_receipt.pdf", "2024-03-12", "day"),
        ("Statement_20240312.pdf", "2024-03-12", "day"),
        ("IMG_2024-03-12.pdf", "2024-03-12", "day"),
        ("13.03.2024 Electric Bill.pdf", "2024-03-13", "day"),  # (13 cannot be a month: day first)
        ("03-25-2024 Card.pdf", "2024-03-25", "day"),  # (25 cannot be a month: month first)
        ("25-12-2024 Card.pdf", "2024-12-25", "day"),
        ("05-05-2024 Card.pdf", "2024-05-05", "day"),  # (the same either way)
        ("March 12, 2024 Lease.pdf", "2024-03-12", "day"),
        ("12 March 2024 Lease.pdf", "2024-03-12", "day"),
        ("12th March 2024 Lease.pdf", "2024-03-12", "day"),
        ("Mar 12 2024 Lease.pdf", "2024-03-12", "day"),
        ("12 de março de 2024 Contrato.pdf", "2024-03-12", "day"),
        ("Contrato 12 Março 2024.pdf", "2024-03-12", "day"),
        ("Insurance_2023-05_Seguradora.pdf", "2023-05", "month"),
        ("Checking Statement 2024-03 - Banco Atlântico.pdf", "2024-03", "month"),
        ("March 2024 Statement.pdf", "2024-03", "month"),
        ("Lease 2024 (Rui Pereira).pdf", "2024", "year"),
        ("Tax Return 2022 (Tony Knight) [Taxes] [Family].pdf", "2022", "year"),
        ("(2024-03-12) Water bill (Águas do Vale) [Utilities].pdf", "2024-03-12", "day"),
        ("Statement.pdf", None, None),
        ("Invoice 4500.pdf", None, None),  # (an amount is no year)
    ],
)
def test_dates_are_read_in_the_forms_people_write_them(name: str, date: str | None, precision: str | None) -> None:
    assert _date(name) == (date, precision)


def test_a_day_that_cannot_be_told_from_a_month_is_flagged_not_guessed() -> None:
    for name in ("12.03.2024 Electric Bill.pdf", "03-12-2024 Electric Bill.pdf", "12-03-2024 Electric Bill.pdf"):
        found = read(name, IDENTITIES)
        assert (found.date, found.precision) == ("2024", "year")  # (the year is certain)
        assert found.ambiguous == ["2024-03-12", "2024-12-03"], name  # (both are offered, for a person to settle)
    assert read("2024-03-12 Statement.pdf", IDENTITIES).ambiguous == []


def test_an_impossible_date_is_not_read() -> None:
    assert _date("2024-02-30 Statement.pdf") == ("2024", "year")  # (only the year stands)
    assert _date("31.04.2024 Statement.pdf") == ("2024", "year")


def test_the_most_precise_date_wins_and_each_says_where_it_came_from() -> None:
    found = read("Statement 2024 (issued 2024-03-12).pdf", IDENTITIES)
    assert (found.date, found.precision) == ("2024-03-12", "day")
    assert {d["value"] for d in found.dates} == {"2024-03-12", "2024"} or {d["value"] for d in found.dates} == {"2024-03-12"}
    assert any(s["part"] == "date" and s["from"] == "2024-03-12" for s in found.sources)
