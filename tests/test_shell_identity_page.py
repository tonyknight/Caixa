"""The identity and group pages (InterfaceUpdates, ticket 20261130-15, R8, D7): every identity's page
with its manifest (years, sources, roles, weeks, pieces), and its newest entries for scripts off."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pymupdf
import pytest

from caixa import settings
from caixa.box import Box
from caixa.collectors.pdfImport import PdfCollector

TRIP = "(2024-05-01) School trip (Escola Secundária) [Ana Costa] [Travel].pdf"


def _piece(rows: list[dict], key: str) -> str:
    return "Caixa.piece(" + json.dumps({"key": key, "n": 1, "of": 1, "rows": rows}) + ");\n"


@pytest.fixture
def box(tmp_path: Path) -> Box:
    folder = tmp_path / "pdfs"
    folder.mkdir()
    document = pymupdf.open()
    document.new_page().insert_text(
        (72, 72), "Escola Secundária. Visita de estudo.", fontname="helv"
    )
    document.save(folder / TRIP)
    document.close()
    made = Box.create(tmp_path / "Box", name="Our box")
    settings.save(made, {"documents.ocr": False, "documents.enrich": False})
    with made.master() as master:
        db = master.connection
        master.add_person("Maria Costa", is_owner=True)
        ana = master.add_person("Ana Costa")
        master.set_category([ana], "family")
        for item, when in (
            ("m1", "2023-01-10T10:00:00+00:00"),
            ("m2", "2023-01-11T10:00:00+00:00"),
        ):
            db.execute(
                "INSERT INTO items (id, type, collector, service, timestamp_utc, content_hash) "
                "VALUES (?, 'message', 'imessage', 'iMessage', ?, 'h')",
                (item, when),
            )
            db.execute("INSERT INTO item_people VALUES (?, ?, 'sender')", (item, ana))
        master.commit()
    PdfCollector().run(made, folder, {"workers": 1, "organized": True}, lambda step: None)
    from caixa.shell.chattr_lists import path

    entries = [
        {"t": "2023-01-10T10:00:00+00:00", "source": "iMessage", "items": 1, "day": "2023-01-10",
         "label": "Tuesday 10 January 2023", "html": '<article class="entry">Olá mãe</article>'},
        {"t": "2023-01-11T10:00:00+00:00", "source": "iMessage", "items": 1, "day": "2023-01-11",
         "label": "Wednesday 11 January 2023", "html": '<article class="entry">Até já</article>'},
    ]  # fmt: skip
    pieces = {
        "People/Ana Costa/.data/entries-2023-1.js": _piece(entries, "entries-2023"),
        "Groups/Costa Family/.data/entries-2023-1.js": _piece(entries[:1], "entries-2023"),
    }
    for relative, text in pieces.items():
        (made.root / relative).parent.mkdir(parents=True, exist_ok=True)
        (made.root / relative).write_text(text, "utf-8")
    lists = {
        "people": [{"title": "Ana Costa", "path": "People/Ana Costa/Ana Costa.html", "kind": "person",
                    "items": 2, "named": True, "sources": [{"name": "iMessage", "count": 2}],
                    "years": [{"year": 2023, "entries": 2,
                               "pieces": ["People/Ana Costa/.data/entries-2023-1.js"]}]}],
        "groups": [{"title": "Costa Family", "path": "Groups/Costa Family/Costa Family.html",
                    "kind": "group", "items": 1, "initials": "CF", "span": "2023",
                    "sources": [{"name": "WhatsApp", "count": 1}],
                    "years": [{"year": 2023, "entries": 1,
                               "pieces": ["Groups/Costa Family/.data/entries-2023-1.js"]}]}],
        "mail": [],
    }  # fmt: skip
    path(made).parent.mkdir(parents=True, exist_ok=True)
    path(made).write_text(json.dumps(lists), "utf-8")
    from caixa.shell.draw import draw_shell

    draw_shell(made)
    return made


def _manifest(box: Box, relative: str) -> dict:
    page = (box.root / relative).read_text("utf-8")
    found = re.search(r"data-identity='([^']*)'", page)
    assert found, relative
    return json.loads(
        found.group(1).replace("&#39;", "'").replace("&lt;", "<").replace("&amp;", "&")
    )


def test_every_identity_and_group_has_a_page_but_the_owner(box: Box) -> None:
    for relative in ("People/Ana Costa/Ana Costa.html",
                     "People/Escola Secundária/Escola Secundária.html",
                     "Groups/Costa Family/Costa Family.html"):  # fmt: skip
        assert (box.root / relative).is_file(), relative
    assert not (box.root / "People/Maria Costa/Maria Costa.html").exists()


def test_the_manifest(box: Box) -> None:
    ana = _manifest(box, "People/Ana Costa/Ana Costa.html")
    assert (ana["name"], ana["kind"], ana["category"]) == ("Ana Costa", "person", "family")
    assert {y["year"]: y["count"] for y in ana["years"]} == {2023: 2, 2024: 1}
    assert {s["name"]: s["count"] for s in ana["sources"]} == {"iMessage": 2, "PDF": 1}
    assert ana["roles"] == {"sender": 2, "named": 1}
    assert sum(ana["weeks"]["2023"]) == 2 and len(ana["weeks"]["2023"]) == 54
    assert ana["pieces"]["2023"] == [".data/entries-2023-1.js"]
    assert ana["pieces"]["2024"] == [".data/documents-2024-1.js"]
    assert (box.root / "People/Ana Costa/.data/documents-2024-1.js").is_file()
    school = _manifest(box, "People/Escola Secundária/Escola Secundária.html")
    assert school["kind"] == "business" and school["roles"] == {"author": 1}
    group = _manifest(box, "Groups/Costa Family/Costa Family.html")
    assert group["kind"] == "group" and group["pieces"]["2023"] == [".data/entries-2023-1.js"]


def test_the_newest_entries_are_in_the_page(box: Box) -> None:
    page = (box.root / "People/Ana Costa/Ana Costa.html").read_text("utf-8")
    newest = re.search(r'<ol class="entries-static">(.*?)</ol>', page, re.S)
    assert newest and "School trip" in newest.group(1)  # the latest year: 2024
    assert "Olá mãe" not in newest.group(1)


def test_the_identity_pages_are_not_in_the_sidebar_or_on_the_dashboard(box: Box) -> None:
    index = (box.root / "index.html").read_text("utf-8")
    assert 'data-section="identity-pages"' not in index


# --- Identity page authoring (ticket 20261130-16) ------------------------------------------------


def test_the_manifest_names_the_identity_and_its_handles(box: Box) -> None:
    with box.master() as master:
        ana = master.person_id("Ana Costa")
        master.add_alias(ana, "ana@example.com", "email")
        master.commit()
    from caixa.shell.draw import draw_shell

    draw_shell(box)
    manifest = _manifest(box, "People/Ana Costa/Ana Costa.html")
    assert manifest["id"] == ana
    assert {"value": "ana@example.com", "kind": "email", "service": None} in manifest["names"]


def test_the_tools_are_on_an_identitys_page_not_a_groups(box: Box) -> None:
    ana = (box.root / "People/Ana Costa/Ana Costa.html").read_text("utf-8")
    tools = re.search(r'<div class="identity-tools" data-served hidden>(.*?)</div>', ana, re.S)
    assert tools, "the tools"
    for marker in (
        'data-tool="rename"',
        'data-tool="merge"',
        'data-kind-to="organization"',
        'data-category-to="friends"',
        'data-category-to=""',
        'data-tool="add-name"',
    ):
        assert marker in tools.group(1), marker
    assert '<div class="workbar" data-served hidden>' in ana
    group = (box.root / "Groups/Costa Family/Costa Family.html").read_text("utf-8")
    assert "identity-tools" not in group


# --- Groups in common (ticket 20261130-20) --------------------------------------------------------


def test_groups_in_common_are_beside_the_identities(box: Box) -> None:
    with box.master() as master:
        ana = master.person_id("Ana Costa")
        master.connection.execute(
            "INSERT INTO items (id, type, collector, service, timestamp_utc, content_hash, file_path) "
            "VALUES ('g1', 'message', 'whatsapp', 'WhatsApp', '2023-02-01T10:00:00+00:00', 'h', "
            "'Groups/Costa Family/Costa Family.html')"
        )
        master.connection.execute("INSERT INTO item_people VALUES ('g1', ?, 'sender')", (ana,))
        master.commit()
    from caixa.shell.draw import draw_shell

    draw_shell(box)
    together = _manifest(box, "People/Ana Costa/Ana Costa.html")["together"]
    group = next(t for t in together if t["kind"] == "group")
    assert (group["name"], group["count"]) == ("Costa Family", 1)
    assert group["href"] == "../../Groups/Costa%20Family/Costa%20Family.html"
    page = (box.root / "People/Ana Costa/Ana Costa.html").read_text("utf-8")
    assert 'href="../../Groups/Costa%20Family/Costa%20Family.html">Costa Family</a>' in page
