"""Names to match, the page (InterfaceUpdates, ticket 20261130-17, R10): the names imports found,
drawn for reading from disk, and matched only with Caixa running."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from caixa.box import Box

NOW = datetime(2026, 11, 30, tzinfo=timezone.utc).isoformat()
PAGE = "People/Names to match.html"


@pytest.fixture
def box(tmp_path: Path) -> Box:
    made = Box.create(tmp_path / "Box", name="Our box")
    with made.master() as master:
        db = master.connection
        master.add_person("Maria Costa", is_owner=True)
        master.add_person("Banco Atlântico")
        for item in ("d1", "d2", "d3"):
            db.execute(
                "INSERT INTO items (id, type, collector, timestamp_utc, content_hash) "
                "VALUES (?, 'document', 'pdf', '2024-01-01T00:00:00+00:00', 'h')",
                (item,),
            )
        for name, source, status, items in (
            ("Notário Silva", "author", "pending", ("d1", "d2")),
            ("Banco Atlântico SA", "author", "pending", ("d3",)),
            ("Viagem", "filename_tag", "pending", ("d1",)),
            ("Banking", "filename_tag", "tag", ("d2",)),
        ):
            found = db.execute(
                "INSERT INTO found_names (name, normalized, source, status, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (name, name.casefold(), source, status, NOW),
            ).lastrowid
            for item in items:
                db.execute("INSERT INTO found_name_items VALUES (?, ?, ?)", (found, item, source))
        master.commit()
    from caixa.shell.draw import draw_shell

    draw_shell(made)
    return made


def _page(box: Box, relative: str = PAGE) -> str:
    return (box.root / relative).read_text("utf-8")


def test_the_page_lists_the_names_waiting(box: Box) -> None:
    page = _page(box)
    drawn = re.search(r'<ol class="names-drawn">(.*?)</ol>', page, re.S)
    assert drawn, "the names as drawn"
    rows = drawn.group(1)
    assert rows.index("Notário Silva") < rows.index("Banco Atlântico SA")  # most items first
    assert re.search(r'data-source="author".*?Notário Silva.*?PDF author.*?2 items', rows, re.S)
    assert re.search(r'data-source="filename_tag".*?Viagem.*?Tag in a file name', rows, re.S)
    assert "Banking" not in rows  # kept as a tag: decided


def test_the_tabs_and_the_served_part(box: Box) -> None:
    page = _page(box)
    for tab in ('data-source=""', 'data-source="author"', 'data-source="filename_tag"'):
        assert re.search(rf'<button type="button" class="pill" {tab}', page), tab
    assert '<div class="names-served" data-served hidden>' in page
    assert '<div class="workbar" data-served hidden>' in page
    assert "needs Caixa running" in page


def test_the_sidebar_has_names_to_match_under_unrecognized(box: Box) -> None:
    index = _page(box, "index.html")
    link = re.search(r'<a href="People/Names%20to%20match.html" class="depth-2"[^>]*'
                     r'data-section="names"[^>]*>(.*?)</a>', index, re.S)  # fmt: skip
    assert link and re.search(r"\b2\b", link.group(1))  # the authors waiting
    assert index.index('data-section="unrecognized"') < index.index('data-section="names"')
    assert index.index('data-section="names"') < index.index('data-section="unassigned"')


def test_needs_you_links_to_the_page(box: Box) -> None:
    index = _page(box, "index.html")
    needs = re.search(r'<section class="dash-needs.*?</section>', index, re.S)
    assert needs and 'href="People/Names%20to%20match.html"' in needs.group(0)
