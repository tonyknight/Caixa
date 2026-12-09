"""Composing a proposed name for a leftover (PDF-Maintenance ticket 20261205-07, R10): from what the file name says,
what the pages say and, optionally, what a local model said that was checked on its page. Nothing is applied."""

from __future__ import annotations

import pytest

from caixa.documents.evidence import TextDate
from caixa.documents.organized import read_strict
from caixa.library.names import read
from caixa.library.propose import compose

IDENTITIES = {"banco atlantico": "Banco Atlântico", "rui pereira": "Rui Pereira"}
KNOWN = frozenset(IDENTITIES.values())


def _compose(name: str, days: tuple[TextDate, ...] = (), model: dict | None = None, title: str | None = None, properties: dict | None = None):
    return compose(read(name, IDENTITIES), days, model, title, KNOWN, properties)


def _evidence(proposal, part: str) -> list[dict]:
    return [row for row in proposal.evidence if row["part"] == part]


def test_a_dated_name_with_an_identity_is_proposed_whole() -> None:
    proposal = _compose("2024-03-12 Checking Statement [bank] (Banco Atlântico).pdf")
    assert proposal.name == "(2024-03-12) Checking Statement (Banco Atlântico) [bank]"
    assert proposal.missing == []
    assert proposal.confidence == 0.9  # 0.5, a full day +0.2, an identity of the box +0.2
    assert {row["source"] for row in proposal.evidence} == {"name"}


def test_a_proposal_that_is_complete_is_one_the_strict_import_takes() -> None:
    for name in ("2024-03-12 Statement (Banco Atlântico).pdf", "Lease 2023 - Rui Pereira.pdf"):
        proposal = _compose(name)
        assert not proposal.missing
        taken, why = read_strict(proposal.name + ".pdf")
        assert taken is not None, (proposal.name, why)


def test_a_year_alone_stays_a_year_and_earns_no_day() -> None:
    proposal = _compose("Lease 2023 - Rui Pereira.pdf")
    assert proposal.name.startswith("(2023) Lease")
    assert proposal.confidence == 0.7  # 0.5 and an identity of the box


@pytest.mark.parametrize(
    ("name", "proposed"),
    [
        ("DetailedBillSep2022 (Tmobile) [Statement].pdf", "(2022-09-01) Detailed Bill (Tmobile) [Statement]"),
        ("DetailedBillNov2022 (Tmobile) [Statement].pdf", "(2022-11-01) Detailed Bill (Tmobile) [Statement]"),
        ("SummaryBillMay2026 (Tmobile) [Statement].pdf", "(2026-05-01) Summary Bill (Tmobile) [Statement]"),
        ("Statement Oct-2022 (PayCo).pdf", "(2022-10-01) Statement (PayCo)"),
        ("Insurance_2023-05_Banco Atlântico.pdf", "(2023-05-01) Insurance (Banco Atlântico)"),
    ],
)  # fmt: skip
def test_a_month_in_the_name_is_proposed_as_its_first_day(name: str, proposed: str) -> None:
    """A maintainer's decision (D10, 2026-12-07): a month named in a file name completes to the 1st."""
    proposal = _compose(name)
    assert proposal.name == proposed and not proposal.missing
    taken, why = read_strict(proposal.name + ".pdf")
    assert taken is not None and taken.precision == "day", why
    assert proposal.parts["date_from"] == "name"


def test_the_proposal_says_the_first_stands_for_the_day_and_counts_it_a_full_day() -> None:
    proposal = _compose("Insurance_2023-05_Banco Atlântico.pdf")
    notes = [row["note"] for row in _evidence(proposal, "date")]
    assert any("month" in note and "1st" in note for note in notes), notes
    assert proposal.confidence == 0.9  # 0.5, a full day +0.2, an identity of the box +0.2
    assert _compose("DetailedBillSep2022 (Tmobile) [Statement].pdf").confidence == 0.7  # (no identity of the box)


def test_a_day_written_on_the_pages_does_not_replace_the_first_of_a_named_month() -> None:
    days = (TextDate("2023-05-17", 2, "17 May 2023", "pdf"),)
    proposal = _compose("Insurance_2023-05_Banco Atlântico.pdf", days)
    assert proposal.name.startswith("(2023-05-01) ")
    assert all(row["source"] != "page" for row in _evidence(proposal, "date"))


def test_one_full_day_written_in_that_year_completes_a_year_with_its_page() -> None:
    days = (TextDate("2023-05-17", 2, "17 May 2023", "pdf"),)
    proposal = _compose("Insurance 2023 Banco Atlântico.pdf", days)
    assert proposal.name.startswith("(2023-05-17) ")
    row = _evidence(proposal, "date")[-1]
    assert row["source"] == "page" and row["page"] == 2 and row["quote"] == "17 May 2023"
    assert proposal.confidence == 0.9  # 0.5, a full day +0.2, an identity +0.2 (the page gave the day, so no second source)


def test_two_different_days_in_that_year_leave_it_a_year() -> None:
    days = (TextDate("2023-05-17", 2, "17 May 2023", "pdf"), TextDate("2023-06-30", 3, "30 Jun 2023", "pdf"))
    assert _compose("Insurance 2023 Banco Atlântico.pdf", days).name.startswith("(2023) ")


def test_a_day_from_another_year_is_not_taken() -> None:
    days = (TextDate("2019-05-17", 1, "17 May 2019", "pdf"),)
    assert _compose("Insurance 2023 Banco Atlântico.pdf", days).name.startswith("(2023) ")


def test_a_name_that_could_be_two_days_stands_as_its_year_and_says_so() -> None:
    proposal = _compose("03-12-2024 Card (Banco Atlântico).pdf")
    assert proposal.name.startswith("(2024) ")
    assert any("ambiguous" in row["note"] for row in _evidence(proposal, "date"))


def test_a_name_without_an_author_is_proposed_partly_and_says_what_is_missing() -> None:
    proposal = _compose("2024-03-12 Receipt.pdf")
    assert proposal.name == "(2024-03-12) Receipt"
    assert proposal.missing == ["author"]
    assert proposal.confidence == 0.0


def test_a_name_without_a_date_is_proposed_partly_too() -> None:
    proposal = _compose("Receipt (Banco Atlântico).pdf")
    assert proposal.name == "Receipt (Banco Atlântico)"
    assert proposal.missing == ["date"]
    assert proposal.confidence == 0.0


def test_the_model_supplies_what_the_name_lacks_only_when_its_quote_was_found() -> None:
    model = {
        "author": {"name": "Rui Pereira", "evidence": "Rui Pereira", "page": 1, "verified": True},
        "date": {"value": "2022-11-03", "precision": "day", "evidence": "3 Nov 2022", "page": 1, "verified": True},
    }
    proposal = _compose("Lease.pdf", model=model)
    assert proposal.name == "(2022-11-03) Lease (Rui Pereira)"
    assert {row["source"] for row in proposal.evidence if row["part"] in ("date", "author")} == {"model"}
    assert _evidence(proposal, "author")[0]["quote"] == "Rui Pereira" and _evidence(proposal, "author")[0]["page"] == 1
    unverified = {k: {**v, "verified": False} for k, v in model.items()}
    proposal = _compose("Lease.pdf", model=unverified)
    assert proposal.missing == ["date", "author"] and proposal.confidence == 0.0


def test_the_model_does_not_override_the_name_and_a_second_source_adds_a_little() -> None:
    model = {
        "author": {"name": "Rui Pereira", "evidence": "Rui Pereira", "page": 1, "verified": True},
        "date": {"value": "2024-03-12", "precision": "day", "evidence": "12 March 2024", "page": 1, "verified": True},
    }
    proposal = _compose("2024-03-12 Lease (Banco Atlântico).pdf", model=model)
    assert proposal.name == "(2024-03-12) Lease (Banco Atlântico)"  # (the name's author stands)
    assert proposal.confidence == 1.0  # 0.5 + 0.2 + 0.2, and the model agrees about the date +0.1


def test_a_model_author_who_is_no_identity_is_used_but_earns_no_bonus() -> None:
    model = {"author": {"name": "Water Co", "evidence": "Water Co", "page": 1, "verified": True}, "date": None}
    proposal = _compose("2024-03-12 Bill.pdf", model=model)
    assert proposal.name == "(2024-03-12) Bill (Water Co)"
    assert proposal.confidence == 0.7


def test_tags_come_only_from_the_name() -> None:
    model = {"tags": ["utilities"], "author": None, "date": None}
    proposal = _compose("2024-03-12 Bill (Banco Atlântico) [water].pdf", model=model)
    assert proposal.parts["tags"] == ["water"]
    assert "utilities" not in proposal.name


def test_the_subject_falls_back_to_the_title_then_the_model_then_a_word() -> None:
    assert _compose("2024-03-12 (Banco Atlântico).pdf", title="Quarterly Statement").name.startswith(
        "(2024-03-12) Quarterly Statement"
    )
    assert _compose("2024-03-12 (Banco Atlântico).pdf", model={"title": "Bill"}).name.startswith("(2024-03-12) Bill")
    assert _compose("2024-03-12 (Banco Atlântico).pdf").name.startswith("(2024-03-12) Document")


def test_a_quote_is_short_and_a_name_is_safe_to_write() -> None:
    long = "x" * 300
    model = {"author": {"name": "A/B: Co", "evidence": long, "page": 1, "verified": True}, "date": None}
    proposal = _compose("2024-03-12 Bill.pdf", model=model)
    assert all(len(row["quote"] or "") <= 80 for row in proposal.evidence)
    assert not set("/\\:*?\"<>|") & set(proposal.name)


# --- The PDF's own properties are weak evidence (PDF-Maintenance R22, D8) ------------------------------------------


def test_an_author_property_that_names_an_identity_is_an_author_when_nothing_better_does() -> None:
    proposal = _compose("2024-03-12 Statement.pdf", properties={"author": "banco atlântico", "created": None})
    assert proposal.name == "(2024-03-12) Statement (Banco Atlântico)"
    row = _evidence(proposal, "author")[0]
    assert row["source"] == "properties" and "Author property" in row["note"]
    assert proposal.parts["author_from"] == "properties" and proposal.confidence == 0.9


def test_an_author_property_that_names_no_identity_is_ignored() -> None:
    proposal = _compose("2024-03-12 Statement.pdf", properties={"author": "Microsoft Word", "created": None})
    assert proposal.missing == ["author"] and proposal.parts["author_from"] is None


def test_the_name_and_the_model_come_before_the_property() -> None:
    by_name = _compose("2024-03-12 Statement (Rui Pereira).pdf", properties={"author": "Banco Atlântico", "created": None})
    assert by_name.name.endswith("(Rui Pereira)") and by_name.parts["author_from"] == "name"
    model = {"author": {"name": "Rui Pereira", "evidence": "Rui Pereira", "page": 1, "verified": True}, "date": None}
    by_model = _compose("2024-03-12 Statement.pdf", model=model, properties={"author": "Banco Atlântico", "created": None})
    assert by_model.name.endswith("(Rui Pereira)") and by_model.parts["author_from"] == "model"


def test_a_creation_date_is_used_only_when_nothing_else_gives_a_date_and_is_never_confident() -> None:
    proposal = _compose("Statement (Banco Atlântico).pdf", properties={"author": None, "created": "2023-05-17"})
    assert proposal.name == "(2023-05-17) Statement (Banco Atlântico)" and not proposal.missing
    row = _evidence(proposal, "date")[0]
    assert row["source"] == "properties" and "when the PDF was made" in row["note"]
    assert proposal.parts["date_from"] == "properties" and proposal.confidence <= 0.6  # (below "confident", 0.9)
    named = _compose("2024-03-12 Statement (Banco Atlântico).pdf", properties={"author": None, "created": "2023-05-17"})
    assert named.name.startswith("(2024-03-12)") and named.parts["date_from"] == "name"
    year = _compose("Statement 2022 (Banco Atlântico).pdf", properties={"author": None, "created": "2023-05-17"})
    assert year.name.startswith("(2022)")  # (a year the name gives is not replaced by when the file was made)
    page = _compose("Statement (Banco Atlântico).pdf", days=(TextDate("2021-01-02", 1, "2 January 2021", "pdf"),), properties={"author": None, "created": "2023-05-17"})
    assert page.parts["date_from"] == "properties" and page.parts["date"] == "2023-05-17"  # (the pages alone never give one)


def test_the_sources_of_the_parts_are_told() -> None:
    proposal = _compose("2024-03-12 Statement (Banco Atlântico).pdf")
    assert proposal.parts["date_from"] == "name" and proposal.parts["author_from"] == "name"


# --- A time stamp says when the file was made (ticket 20261207-03) ---------------------------------------------------


def test_a_time_stamp_in_the_name_is_a_date_that_is_never_confident() -> None:
    proposal = _compose("2025_07_02_22_25_01 (Banco Atlântico).pdf")
    assert proposal.name == "(2025-07-02) Document (Banco Atlântico)" and proposal.missing == []
    assert proposal.parts["date_from"] == "timestamp" and proposal.confidence <= 0.6
    row = _evidence(proposal, "date")[0]
    assert row["source"] == "name" and "when the file was made" in row["note"]
    written = _compose("2025-07-02 Lease (Banco Atlântico).pdf")
    assert written.parts["date_from"] == "name" and written.confidence == 0.9  # (a date somebody wrote is as sure as ever)


def test_a_name_read_month_first_by_its_neighbours_is_a_date() -> None:
    reading = read("(7731custbi)ll10112024 (Banco Atlântico) [Statement].pdf", IDENTITIES, order="mdy")
    proposal = compose(reading, (), None, None, KNOWN)
    assert proposal.name.startswith("(2024-10-11) 7731custbill (Banco Atlântico)") and proposal.parts["date"] == "2024-10-11"
    assert any("other names in the folder" in row["note"] for row in proposal.evidence if row["part"] == "date")
