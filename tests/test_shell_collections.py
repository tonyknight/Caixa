"""The Group Texts and Mail pages (InterfaceUpdates, ticket 20261130-13, R7, D10), from Chattr's
lists in the box (`caixa.shell.chattr_lists`)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from caixa.box import Box

LISTS = {
    "people": [],
    "groups": [
        {"title": "Costa Family", "path": "Groups/Costa Family/Costa Family.html", "kind": "group",
         "items": 120, "first": "2019-01-01", "last": "2024-12-31", "span": "2019–2024",
         "initials": "CF", "sources": [{"name": "WhatsApp", "count": 120}], "years": []},
        {"title": "Escola Naval 1985", "path": "Groups/Escola Naval 1985/Escola Naval 1985.html",
         "kind": "group", "items": 8, "first": "2020-01-01", "last": "2020-02-01", "span": "2020",
         "initials": "EN", "sources": [], "years": []},
    ],
    "mail": [
        {"title": "Flights for Easter", "path": "People/Ana Costa/Mail/maria@example.com/(2020-03-10) Flights for Easter.html",
         "account": "maria@example.com", "date": "2020-03-10", "at": "2020-03-10T09:00:00+00:00",
         "person": "Ana Costa", "count": 4, "labels": ["Inbox", "Family"]},
        {"title": "Statement", "path": "People/Banco Atlântico/Mail/maria@example.com/(2024-01-02) Statement.html",
         "account": "maria@example.com", "date": "2024-01-02", "at": "2024-01-02T09:00:00+00:00",
         "person": "Banco Atlântico", "count": 1, "labels": ["Inbox"]},
        {"title": "Report", "path": "People/Rui Pereira/Mail/joao@example.com/(2023-05-05) Report.html",
         "account": "joao@example.com", "date": "2023-05-05", "at": "2023-05-05T09:00:00+00:00",
         "person": "Rui Pereira", "count": 2, "labels": ["Sent"]},
    ],
}  # fmt: skip


@pytest.fixture
def box(tmp_path: Path) -> Box:
    made = Box.create(tmp_path / "Box", name="Our box")
    from caixa.shell.chattr_lists import path

    path(made).parent.mkdir(parents=True, exist_ok=True)
    path(made).write_text(json.dumps(LISTS), "utf-8")
    return made


def _page(box: Box, relative: str) -> str:
    return (box.root / relative).read_text("utf-8")


def test_group_texts_shows_each_group(box: Box) -> None:
    from caixa.shell.draw import draw_shell

    draw_shell(box)
    page = _page(box, "Groups/Group Texts.html")
    assert 'href="Costa%20Family/Costa%20Family.html"' in page and ">Costa Family<" in page
    assert "Escola Naval 1985" in page and "120 items" in page


def test_mail_lists_its_accounts_and_each_has_its_page(box: Box) -> None:
    from caixa.shell.draw import draw_shell

    draw_shell(box)
    mail = _page(box, "Mail/Mail.html")
    assert 'href="maria@example.com/maria@example.com.html"' in mail and "2 conversations" in mail
    assert 'href="joao@example.com/joao@example.com.html"' in mail
    account = _page(box, "Mail/maria@example.com/maria@example.com.html")
    assert "data-pieces='[\".data/conversations-1.js\"]'" in account
    assert 'data-labels=\'["Inbox", "Family"]\'' in account
    text = _page(box, "Mail/maria@example.com/.data/conversations-1.js")
    rows = json.loads(text[len("Caixa.piece(") : -3])["rows"]
    assert [r["t"] for r in rows] == ["Statement", "Flights for Easter"]  # newest first
    assert (
        rows[1]["h"]
        == "../../People/Ana%20Costa/Mail/maria@example.com/(2020-03-10)%20Flights%20for%20Easter.html"
    )
    assert (rows[1]["p"], rows[1]["n"], rows[1]["l"]) == ("Ana Costa", 4, ["Inbox", "Family"])


def test_with_no_lists_there_is_nothing_yet(tmp_path: Path) -> None:
    from caixa.shell.draw import draw_shell

    box = Box.create(tmp_path / "Empty", name="Empty box")
    draw_shell(box)
    assert "No group texts yet" in _page(box, "Groups/Group Texts.html")
    assert "No mail yet" in _page(box, "Mail/Mail.html")


def test_the_dashboard_holds_no_conversation(box: Box) -> None:
    from caixa.shell.draw import draw_shell

    draw_shell(box)
    index = _page(box, "index.html")
    assert "Flights for Easter" not in index and "Statement" not in index
