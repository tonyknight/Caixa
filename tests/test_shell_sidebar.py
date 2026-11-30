"""The sidebar every shell page shares (InterfaceUpdates, ticket 20261130-09, R5): subcategories,
mail accounts, the box's span, the same counts everywhere."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterator

import pytest

from caixa.box import Box


def _mail_lists(box: Box, threads: int) -> None:
    """Chattr's lists in the box (`caixa.shell.chattr_lists`) with `threads` conversations in one
    account: what Mail counts and shows."""
    import json

    from caixa.shell.chattr_lists import path

    mail = [{"title": f"Thread {n}", "path": f"People/Ana Costa/Mail/maria@example.com/t{n}.html",
             "account": "maria@example.com", "date": "2020-01-01", "at": "2020-01-01T00:00:00+00:00",
             "person": "Ana Costa", "count": 1, "labels": ["Inbox"]} for n in range(threads)]  # fmt: skip
    path(box).parent.mkdir(parents=True, exist_ok=True)
    path(box).write_text(json.dumps({"people": [], "groups": [], "mail": mail}), "utf-8")


@pytest.fixture
def box(tmp_path: Path) -> Box:
    made = Box.create(tmp_path / "Box", name="Our box")
    with made.master() as master:
        db = master.connection
        master.add_person("Maria Costa", is_owner=True)
        cousins = master.add_subcategory("family", None, "Cousins")
        lisbon = master.add_subcategory("family", cousins, "Lisbon")
        ana, rui = master.add_person("Ana Costa"), master.add_person("Rui Costa")
        master.set_category([ana], "family", cousins)
        master.set_category([rui], "family", lisbon)
        for item, when in (("a", "2019-03-01T10:00:00+00:00"), ("b", "2024-07-09T10:00:00+00:00")):
            db.execute(
                "INSERT INTO items (id, type, collector, timestamp_utc, content_hash) "
                "VALUES (?, 'message', 'imessage', ?, 'h')",
                (item, when),
            )
        master.commit()
    made.ids = {"cousins": cousins, "lisbon": lisbon}  # type: ignore[attr-defined]
    _mail_lists(made, 2)
    return made


@pytest.fixture
def snapshots() -> Iterator[None]:
    from caixa.shell.sections import Section, register, unregister

    register(Section(key="snapshots", label="Snapshots", group="collections", order=95,
                     page="Snapshots/Snapshots.html", count=lambda box: 3,
                     draw=lambda box, shell: "<p>here</p>"))  # fmt: skip
    yield
    unregister("snapshots")


def _link(page: str, href: str) -> str:
    found = re.search(rf'<a href="{re.escape(href)}"[^>]*>.*?</a>', page, re.S)
    assert found, href
    return found.group(0)


def test_subcategories_sit_under_their_category(box: Box) -> None:
    from caixa.shell.draw import draw_shell

    draw_shell(box)
    index = (box.root / "index.html").read_text("utf-8")
    ids = box.ids  # type: ignore[attr-defined]
    cousins = _link(index, f"People/People.html#sub-{ids['cousins']}")
    lisbon = _link(index, f"People/People.html#sub-{ids['lisbon']}")
    assert ">Cousins<" in cousins and '<span class="n">2</span>' in cousins  # with Lisbon's
    assert 'data-category="family"' in cousins and f'data-sub="{ids["cousins"]}"' in cousins
    assert "depth-2" in lisbon and '<span class="n">1</span>' in lisbon
    assert 'data-category="family"' in _link(index, "People/People.html#family")


def test_mail_shows_its_accounts(box: Box) -> None:
    from caixa.shell.draw import draw_shell

    draw_shell(box)
    index = (box.root / "index.html").read_text("utf-8")
    account = _link(index, "Mail/maria@example.com/maria@example.com.html")
    assert ">maria@example.com<" in account and '<span class="n">2</span>' in account


def test_the_brand_shows_the_boxs_years(box: Box) -> None:
    from caixa.shell.draw import draw_shell

    draw_shell(box)
    assert "2019–2024" in (box.root / "index.html").read_text("utf-8")


def test_every_page_shows_the_same_counts(box: Box, snapshots: None) -> None:
    from caixa.shell.draw import draw_shell

    draw_shell(box)

    def counts(page: str) -> list[str]:
        return re.findall(r'data-section="([^"]+)">[^<]*<span class="n">([^<]*)</span>', page)

    index = (box.root / "index.html").read_text("utf-8")
    page = (box.root / "Snapshots/Snapshots.html").read_text("utf-8")
    assert counts(index) and counts(index) == counts(page)
