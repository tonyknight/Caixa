"""The section contract and the built-in sections (InterfaceUpdates, ticket 20261130-06, R2)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from caixa.box import Box

NOW = datetime(2026, 11, 30, tzinfo=timezone.utc).isoformat()
BUILT_IN = [
    "all", "unrecognized", "names", "unassigned",
    "family", "friends", "business", "acquaintance",
    "group-texts", "mail", "documents", "pdf", "photos", "video", "audio", "notes",
    "find",  # (hidden: the find index's data at the box's root)
    "identity-pages",  # (hidden: drawn, in neither the sidebar nor the dashboard)
]  # fmt: skip


@pytest.fixture
def box(tmp_path: Path) -> Box:
    made = Box.create(tmp_path / "Box", name="Our box")
    with made.master() as master:
        master.add_person("Maria Costa", is_owner=True)
        for name, category in (("Ana Costa", "family"), ("Rui Pereira", "friends"),
                               ("João Costa", None), ("Banco Atlântico", "business")):  # fmt: skip
            person = master.add_person(name)
            if category:
                master.set_category([person], category)
        master.commit()
    return made


def _counts(box: Box) -> dict[str, int]:
    from caixa.shell.sections import sections

    return {s.key: s.count(box) for s in sections()}


def test_the_built_in_sections_in_sidebar_order() -> None:
    from caixa.shell.sections import sections

    found = sections()
    assert [s.key for s in found] == BUILT_IN
    by_key = {s.key: s for s in found}
    assert [by_key[k].group for k in ("all", "family", "mail")] == [
        "caixa",
        "identities",
        "collections",
    ]
    assert (by_key["unrecognized"].parent, by_key["pdf"].parent) == ("all", "documents")
    assert by_key["family"].page == "People/People.html#family"
    assert by_key["pdf"].page == "Documents/PDF/PDF.html"
    assert by_key["group-texts"].label == "Group Texts"
    assert by_key["photos"].planned and not by_key["pdf"].planned


def test_the_counts_follow_the_box(box: Box) -> None:
    counts = _counts(box)
    assert {
        k: counts[k]
        for k in (
            "all",
            "unrecognized",
            "unassigned",
            "family",
            "friends",
            "business",
            "acquaintance",
        )
    } == {
        "all": 4,
        "unrecognized": 0,
        "unassigned": 1,
        "family": 1,
        "friends": 1,
        "business": 1,
        "acquaintance": 0,
    }  # fmt: skip  (the owner is not among them: the box is theirs)
    assert (counts["pdf"], counts["mail"], counts["photos"]) == (0, 0, 0)


def test_a_name_waiting_for_an_identity_is_unrecognized(box: Box) -> None:
    with box.master() as master:
        master.connection.execute(
            "INSERT INTO found_names (name, normalized, source, created_at) "
            "VALUES ('Notário Silva', 'notario silva', 'author', ?)",
            (NOW,),
        )
        master.commit()
    counts = _counts(box)
    assert (counts["unrecognized"], counts["all"]) == (1, 5)


def test_a_section_registers_and_unregisters() -> None:
    from caixa.shell.sections import Card, Section, register, sections, unregister

    snapshots = Section(
        key="snapshots", label="Snapshots", group="collections", order=95,
        page="Snapshots/Snapshots.html", count=lambda box: 3,
        card=lambda box: Card(3, "three snapshots", (1, 2, 3), ("Ana Costa",)),
    )  # fmt: skip
    register(snapshots)
    try:
        keys = [s.key for s in sections() if not s.hidden]
        assert keys.index("snapshots") == keys.index("notes") + 1
    finally:
        unregister("snapshots")
    assert "snapshots" not in [s.key for s in sections()]


def test_a_card_keeps_its_shape() -> None:
    from caixa.shell.sections import Card

    card = Card(5, "five", tuple(range(40)), ("a", "b", "c", "d"))
    assert len(card.spark) == 16 and card.top == ("a", "b", "c")
