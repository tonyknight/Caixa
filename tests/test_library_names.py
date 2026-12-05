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


# --- Authors, tags, the subject and the identities (T02) ----------------------------------------------------------


def test_the_author_in_brackets_the_tags_and_the_subject() -> None:
    found = read("Tax Return 2022 (Tony Knight) [Taxes] [Family].pdf", IDENTITIES)
    assert found.author == "Tony Knight" and found.tags == ["Taxes", "Family"] and found.subject == "Tax Return"
    assert {"part": "author", "value": "Tony Knight", "from": "(Tony Knight)", "how": "in brackets, an identity"} in found.sources
    assert {"part": "tag", "value": "Taxes", "from": "[Taxes]", "how": "in square brackets"} in found.sources


def test_an_author_in_brackets_is_read_whether_or_not_an_identity_is_that_name() -> None:
    found = read("2024-03-12 Checking Statement (Banco Misterioso).pdf", IDENTITIES)
    assert found.author == "Banco Misterioso" and found.authors == [{"value": "Banco Misterioso", "identity": None, "how": "in brackets"}]
    assert found.subject == "Checking Statement"


def test_an_identity_by_alias_or_by_accents_gives_the_identitys_own_name() -> None:
    assert read("Statement (Zé).pdf", IDENTITIES).author == "José Costa"
    assert read("Extrato (banco atlantico).pdf", IDENTITIES).author == "Banco Atlântico"


def test_an_identity_is_preferred_to_a_last_bracket_and_a_note_in_brackets_stays_in_the_subject() -> None:
    found = read("Lease (signed copy) (Rui Pereira) 2020.pdf", IDENTITIES)
    assert found.author == "Rui Pereira" and found.subject == "Lease (signed copy)"
    only = read("Lease (signed copy) (Some Landlord) 2020.pdf", IDENTITIES)  # (no identity: the last is the author)
    assert only.author == "Some Landlord" and [a["value"] for a in only.authors] == ["signed copy", "Some Landlord"]
    assert only.subject == "Lease (signed copy)"
    both = read("Lease (Rui Pereira) (Some Landlord).pdf", IDENTITIES)
    assert both.author == "Rui Pereira"  # (the identity, though not the last)


def test_months_numbers_and_copies_are_not_authors() -> None:
    assert read("Statement (March) 2024.pdf", IDENTITIES).author is None
    assert read("Receipt (2).pdf", IDENTITIES).author is None and read("Receipt (2).pdf", IDENTITIES).copy == "(2)"
    assert read("Receipt (12345).pdf", IDENTITIES).author is None


def test_an_identity_named_anywhere_in_the_name_is_the_author_even_with_dashes_and_underscores() -> None:
    found = read("20240312-lease-rui-pereira.pdf", IDENTITIES)
    assert (found.date, found.author) == ("2024-03-12", "Rui Pereira") and found.subject == "lease"
    assert {s["how"] for s in found.sources if s["part"] == "author"} == {"an identity named in the name"}
    assert read("Contrato_Rui_Pereira_2021.pdf", IDENTITIES).author == "Rui Pereira"


def test_an_author_after_a_dash_is_a_weak_reading_and_only_when_nothing_better() -> None:
    found = read("Checking Statement 2024-03 - Banco Misterioso.pdf", IDENTITIES)
    assert found.author == "Banco Misterioso" and found.authors[0]["how"] == "after a dash" and found.subject == "Checking Statement"
    assert read("Statement - 2024.pdf", IDENTITIES).author is None  # (a year is no author)
    assert read("Checking Statement 2024-03 - Banco Atlântico.pdf", IDENTITIES).authors[0]["identity"] == "Banco Atlântico"


def test_a_name_with_nothing_but_a_subject() -> None:
    found = read("Insurance_2023-05_Seguradora.pdf", IDENTITIES)
    assert (found.date, found.author, found.tags) == ("2023-05", None, []) and found.subject == "Insurance Seguradora"
    scan = read("IMG_2024-03-12.pdf", IDENTITIES)
    assert scan.subject == "IMG" and scan.author is None


def test_the_organized_form_is_read_the_same_way() -> None:
    found = read("(2024-03-12) Water bill (Águas do Vale) [Utilities].pdf", IDENTITIES)
    assert (found.date, found.author, found.tags, found.subject) == ("2024-03-12", "Águas do Vale", ["Utilities"], "Water bill")


def test_a_tag_in_brackets_of_its_own_is_the_name_and_each_tag_once() -> None:
    assert read("Card [(Ana Costa)] [Family] [Family].pdf", IDENTITIES).tags == ["Ana Costa", "Family"]


# --- The identities (T02) ----------------------------------------------------------------------------------------


def test_identity_names_map_every_name_and_alias_to_the_identitys_own_name(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from caixa.box import Box
    from caixa.library.names import identity_names

    box = Box.create(tmp_path / "Box", name="Our box")
    with box.master() as master:
        jose = master.add_person("José Costa")
        master.add_alias(jose, "Zé", "name", service="test")
        rui = master.add_person("Rui Pereira")
        other = master.add_person("Aurora SA")
        master.add_alias(rui, "Aurora", "name", service="a")
        master.add_alias(other, "Aurora", "name", service="b")  # (two identities share it)
        master.commit()
    found = identity_names(box)
    assert found["jose costa"] == "José Costa" and found["ze"] == "José Costa" and found["rui pereira"] == "Rui Pereira"
    assert "aurora" not in found  # (a name two identities share names neither)


# --- The strict import is unchanged (T03) ---------------------------------------------------------------------------


def test_the_strict_import_still_refuses_what_the_kind_reader_reads() -> None:
    """The reader proposes; only a name in the owner's own form is imported as the owner's word."""
    from caixa.documents.organized import read_strict

    for name in ("2024-03-12 Checking Statement (Banco Atlântico).pdf", "Lease 2024 (Rui Pereira).pdf",
                 "12.03.2024 Electric Bill.pdf", "(2024-03) Statement (Banco Atlântico).pdf"):  # fmt: skip
        assert read_strict(name)[0] is None, name
    assert read("2024-03-12 Checking Statement (Banco Atlântico).pdf", IDENTITIES).author == "Banco Atlântico"
    assert read_strict("(2024-03-12) Checking Statement (Banco Atlântico).pdf")[0] is not None
