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
                 "12.03.2024 Electric Bill.pdf"):  # fmt: skip
        assert read_strict(name)[0] is None, name
    assert read("2024-03-12 Checking Statement (Banco Atlântico).pdf", IDENTITIES).author == "Banco Atlântico"
    assert read_strict("(2024-03-12) Checking Statement (Banco Atlântico).pdf")[0] is not None
    assert read_strict("(2024-03) Statement (Banco Atlântico).pdf")[0] is not None  # (a month is a date: D10)


# --- A second pass over real-world names (ticket 20261207-03) --------------------------------------------------------
# The shapes below were taken from a library of leftovers; the providers, numbers and people are invented.


def _parts(name: str, **kwargs) -> tuple:
    found = read(name, IDENTITIES, **kwargs)
    return found.date, found.precision, found.author, found.subject


@pytest.mark.parametrize(
    ("name", "date", "precision", "subject"),
    [
        ("DetailedBillSep2022 (Acme Mobile) [Statement].pdf", "2022-09", "month", "Detailed Bill"),  # (a month glued to a word, and a year)
        ("SummaryBillMay2026 (Acme Mobile) [Statement].pdf", "2026-05", "month", "Summary Bill"),
        ("DetailedBillJul2026 - (Acme Mobile) - [Statement].pdf", "2026-07", "month", "Detailed Bill"),
        ("Oct-2022 (Pay Co) [Statement].pdf", "2022-10", "month", ""),  # (a month and a year with a dash)
        ("Feb_2022 (Pay Co) [Statement].pdf", "2022-02", "month", ""),
        ("April 22, 2026BillSummary (Acme Mobile) [Statement].pdf", "2026-04-22", "day", "Bill Summary"),  # (a year glued to the next word)
        ("(7731custbi)ll04182024 (Bluebird Energy) [Statement].pdf", "2024-04-18", "day", "7731custbill"),  # (a month, day and year with no separators)
        ("(7731custbi)ll07132024 (Bluebird Energy) [Statement].pdf", "2024-07-13", "day", "7731custbill"),
        ("(AB_2024_10)99-CONS_XYZ_LLC_1111_20250204 (Acme Bank) [Statement].pdf", "2025-02-04", "day", "AB 2024 1099-CONS XYZ LLC 1111"),  # (a bracket cut through a word)
        ("(AB_2024_Ma)iling_Group_2_1099_Letter_1111_20250127 (Acme Bank) [Statement].pdf", "2025-01-27", "day", "AB 2024 Mailing Group 2 1099 Letter 1111"),
    ],
)
def test_the_forms_found_in_a_real_folder_are_read(name: str, date: str, precision: str, subject: str) -> None:
    found = read(name, IDENTITIES)
    assert (found.date, found.precision, found.subject) == (date, precision, subject), found.sources


def test_a_bracket_cut_through_a_word_is_not_an_author_or_a_tag() -> None:
    found = read("(AB_2024_10)99-CONS_XYZ_LLC_1111_20250204 (Acme Bank) [Statement].pdf", IDENTITIES)
    assert found.author == "Acme Bank" and found.tags == ["Statement"]
    assert [a["value"] for a in found.authors] == ["Acme Bank"]


def test_the_same_author_written_twice_in_different_case_is_one_and_leaves_no_trace_in_the_subject() -> None:
    found = read("(ShopCo)-275779 (Shopco) [Invoice].pdf", IDENTITIES)
    assert found.author == "Shopco" and [a["value"] for a in found.authors] == ["ShopCo"] or found.author.casefold() == "shopco"
    assert len({a["value"].casefold() for a in found.authors}) == 1
    assert found.subject == "275779" and found.tags == ["Invoice"]


def test_a_bracket_with_a_year_is_a_label_not_an_author() -> None:
    found = read("Hotel booking confirmation Ref XY123 (Lisbon 2006).pdf", IDENTITIES)
    assert found.author is None and found.date == "2006" and "Lisbon" in found.subject
    assert read("(2020) Resume.pdf", IDENTITIES).date == "2020"  # (a date in brackets is still a date)


def test_a_part_after_a_dash_that_is_an_identifier_is_not_an_author() -> None:
    assert read("Izzy - abcd6-116_japan_unlimited_7days_8981300055421970447.pdf", IDENTITIES).author is None
    assert read("Lease - Rui Pereira.pdf", IDENTITIES).author == "Rui Pereira"  # (a name still is)
    assert read("Statement - Acme Bank.pdf", IDENTITIES).author == "Acme Bank"


def test_a_time_stamp_is_a_date_that_says_when_the_file_was_made() -> None:
    for name in ("2025_07_02_22_25_01.pdf", "2025-07-02 22.25.01.pdf", "20250702_222501.pdf", "Scan 2025-07-02T22-25-01.pdf"):
        found = read(name, IDENTITIES)
        assert (found.date, found.precision) == ("2025-07-02", "day"), name
        assert found.date_weak is True and "22" not in found.subject.replace("2025", ""), (name, found.subject)
    assert read("2025-07-02 Lease.pdf", IDENTITIES).date_weak is False
    assert read("Lease 2025_07_02.pdf", IDENTITIES).date_weak is False  # (no time of day: a date somebody wrote)


def test_an_all_digit_date_with_the_year_last_is_read_both_ways_and_settled_by_what_cannot_be_otherwise() -> None:
    assert _parts("Receipt-online-12182025-5337 (County Tax) [Payment].pdf")[:2] == ("2025-12-18", "day")  # (18 cannot be a month)
    assert _parts("Receipt 25122025.pdf")[:2] == ("2025-12-25", "day")  # (25 cannot be a month: day first)
    found = read("Receipt-online-12072025-5337 (County Tax) [Payment].pdf", IDENTITIES)
    assert (found.date, found.precision) == ("2025", "year") and found.ambiguous == ["2025-07-12", "2025-12-07"]  # (it could be either: nothing is guessed)
    assert _parts("Receipt-online-12072025-5337 (County Tax) [Payment].pdf", order="mdy")[:2] == ("2025-12-07", "day")
    assert _parts("Receipt-online-12072025-5337 (County Tax) [Payment].pdf", order="dmy")[:2] == ("2025-07-12", "day")
    assert _parts("Receipt-online-13072025-5337.pdf", order="mdy")[:2] == ("2025-07-13", "day")  # (an order never overrules what the numbers say)
    assert read("Account 1234567890.pdf", IDENTITIES).date is None  # (ten digits are not a date)
    assert read("Part 55556666.pdf", IDENTITIES).date is None  # (a year that cannot be)


def test_the_order_a_folder_writes_its_dates_is_learned_from_the_names_that_cannot_be_read_otherwise() -> None:
    from caixa.library.names import date_order

    us = [f"(7731custbi)ll{m:02d}{d:02d}2024 (Bluebird) [Statement].pdf" for m, d in ((4, 18), (7, 13), (10, 11), (2, 14), (5, 11))]
    assert date_order(us) == "mdy"  # (18, 13 and 14 are days, in the second place)
    assert date_order([f"Fatura {d:02d}{m:02d}2024.pdf" for d, m in ((18, 4), (13, 7), (14, 2))]) == "dmy"
    assert date_order(["Receipt 12072025.pdf", "Receipt 04012025.pdf"]) is None  # (nothing to learn from)
    assert date_order(["A 18042024.pdf", "B 04182024.pdf", "C 05052024.pdf"]) is None  # (both: no one order)
    assert date_order([]) is None
    assert date_order(us[:2]) is None  # (two are too few to say)
    found = read(us[2], IDENTITIES, order=date_order(us))
    assert (found.date, found.precision) == ("2024-10-11", "day")  # (settled by its neighbours)
    assert any("as the other names" in s["how"] for s in found.sources if s["part"] == "date")
