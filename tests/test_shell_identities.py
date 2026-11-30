"""The identities page and its data (InterfaceUpdates, ticket 20261130-11, R6, D12)."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from caixa.box import Box

NOW = datetime(2026, 11, 30, tzinfo=timezone.utc).isoformat()


@pytest.fixture
def box(tmp_path: Path) -> Box:
    made = Box.create(tmp_path / "Box", name="Our box")
    with made.master() as master:
        db = master.connection
        master.add_person("Maria Costa", is_owner=True)
        cousins = master.add_subcategory("family", None, "Cousins")
        ana, bank = master.add_person("Ana Costa"), master.add_person("Banco Atlântico")
        master.set_category([ana], "family", cousins)
        db.execute("UPDATE people SET kind = 'business' WHERE id = ?", (bank,))
        master.add_alias(ana, "ana@example.com", "email")
        for item, when in (
            ("m1", "2019-05-01T10:00:00+00:00"),
            ("m2", "2023-05-01T10:00:00+00:00"),
        ):
            db.execute(
                "INSERT INTO items (id, type, collector, timestamp_utc, content_hash) "
                "VALUES (?, 'message', 'imessage', ?, 'h')",
                (item, when),
            )
            db.execute("INSERT INTO item_people VALUES (?, ?, 'sender')", (item, ana))
        db.execute(
            "INSERT INTO found_names (name, normalized, source, created_at) "
            "VALUES ('Notário Silva', 'notario silva', 'author', ?)",
            (NOW,),
        )
        for n in range(120):
            master.add_person(f"Zé {n:03d}")
        master.commit()
    made.cousins = cousins  # type: ignore[attr-defined]
    return made


@pytest.fixture
def drawn(box: Box) -> dict[str, dict]:
    from caixa.shell.draw import draw_shell

    draw_shell(box)
    text = (box.root / "People" / ".data" / "identities-1.js").read_text("utf-8")
    rows = json.loads(text[len("Caixa.piece(") : -3])["rows"]
    return {row["n"]: row for row in rows}


def test_the_page_and_its_data_are_drawn(box: Box, drawn: dict) -> None:
    page = (box.root / "People" / "People.html").read_text("utf-8")
    assert "data-pieces='[\".data/identities-1.js\"]'" in page
    assert "Maria Costa" not in drawn  # the box is hers
    ana = drawn["Ana Costa"]
    assert (ana["k"], ana["c"], ana["s"], ana["t"], ana["y"]) == (
        "person", "family", box.cousins, 2, [2019, 2023]  # type: ignore[attr-defined]
    )  # fmt: skip
    assert ana["h"] == "Ana%20Costa/Ana%20Costa.html" and "ana@example.com" in ana["a"]
    assert (drawn["Banco Atlântico"]["k"], drawn["Banco Atlântico"]["c"]) == ("business", "")


def test_a_name_waiting_for_an_identity_is_unrecognized(drawn: dict) -> None:
    notario = drawn["Notário Silva"]
    assert notario["c"] == "unrecognized" and notario["i"] is None


def test_without_scripts_the_first_hundred_are_links(box: Box) -> None:
    from caixa.shell.draw import draw_shell

    draw_shell(box)
    page = (box.root / "People" / "People.html").read_text("utf-8")
    first = re.search(r'<ol class="identities-first">(.*?)</ol>', page, re.S)
    assert first and first.group(1).count("<li>") == 100
    assert 'href="Ana%20Costa/Ana%20Costa.html"' in first.group(1)


def test_the_subcategory_tree_is_on_the_page(box: Box) -> None:
    from caixa.shell.draw import draw_shell

    draw_shell(box)
    page = (box.root / "People" / "People.html").read_text("utf-8")
    subs = re.search(r"data-subs='([^']*)'", page)
    assert subs and json.loads(subs.group(1)) == {str(box.cousins): None}  # type: ignore[attr-defined]


# --- Setting an identity's kind (ticket 20261130-12) ---------------------------------------------


def test_the_service_sets_kinds(box: Box, tmp_path: Path) -> None:
    from caixa.service import Service, ServiceError

    service = Service(roots=[tmp_path])
    try:
        service.box_open(str(box.root))
        with box.master() as master:
            ana = master.person_id("Ana Costa")
            school = master.add_person("Escola Naval")
            master.commit()
        done = service.call("people.kind", {"people": [ana, school], "kind": "organization"})
        assert done["changed"] == 2
        with pytest.raises(ServiceError):
            service.call("people.kind", {"people": [ana], "kind": "spaceship"})
    finally:
        service.close()
    with box.master() as master:
        assert {p.name: p.kind for p in master.people()}["Escola Naval"] == "organization"


def test_a_handle_can_be_named_from_its_row(monkeypatch: pytest.MonkeyPatch, box: Box) -> None:
    from caixa.shell import identities

    monkeypatch.setattr(identities, "_handles", lambda box: [identities._handle_row(
        {"service": "WhatsApp", "identifier": "+351912000418", "display_name": None,
         "messages": 3, "first_seen": "2020-01-01", "last_seen": "2021-01-01"})])  # fmt: skip
    row = next(r for r in identities.rows(box) if r["n"] == "+351912000418")
    assert row["x"] == {"service": "WhatsApp", "identifier": "+351912000418"}


def test_the_tools_are_on_the_page_hidden_until_served(box: Box) -> None:
    from caixa.shell.draw import draw_shell

    draw_shell(box)
    page = (box.root / "People" / "People.html").read_text("utf-8")
    tools = re.search(
        r'<div class="identities-authoring" data-served hidden>(.*?)</div>', page, re.S
    )
    assert tools, "the authoring tools"
    for marker in (
        'data-move="family"',
        'data-move=""',
        'data-set-kind="business"',
        'data-act="rename"',
        'data-act="merge"',
        'data-act="delete"',
        'data-act="name"',
    ):
        assert marker in tools.group(1), marker
    assert '<div class="workbar" data-served hidden>' in page
    assert re.search(
        r'class="sub-add" data-category="family" data-parent="" data-served hidden', page
    )
    assert re.search(rf'class="sub-remove" data-sub="{box.cousins}" data-served hidden', page)  # type: ignore[attr-defined]
