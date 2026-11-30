"""Drawing the shell (InterfaceUpdates, ticket 20261130-06, R2 and R14): the dashboard, the sidebar
and each section's page, written only when changed and recorded."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterator

import pytest

from caixa.box import Box


@pytest.fixture
def box(tmp_path: Path) -> Box:
    made = Box.create(tmp_path / "Box", name="Our box")
    with made.master() as master:
        master.add_person("Maria Costa", is_owner=True)
        master.set_category([master.add_person("Ana Costa")], "family")
        master.commit()
    return made


@pytest.fixture
def snapshots() -> Iterator[None]:
    from caixa.shell.sections import Card, Section, register, unregister

    register(Section(
        key="snapshots", label="Snapshots", group="collections", order=95,
        page="Snapshots/Snapshots.html", count=lambda box: 3,
        card=lambda box: Card(3, "three snapshots", (1, 4, 2), ("Ana Costa",)),
        draw=lambda box, shell: "<p>Snapshots here</p>",
    ))  # fmt: skip
    yield
    unregister("snapshots")


def _page(box: Box, relative: str) -> str:
    return (box.root / relative).read_text(encoding="utf-8")


def test_a_section_is_in_the_sidebar_on_the_dashboard_and_on_its_page(
    box: Box, snapshots: None
) -> None:
    from caixa.shell.draw import draw_shell

    drawn = draw_shell(box)
    assert {"index.html", "Snapshots/Snapshots.html"} <= set(drawn.written)
    index = _page(box, "index.html")
    assert 'href="Snapshots/Snapshots.html"' in index and ">Snapshots<" in index
    assert 'data-section="snapshots"' in index and "three snapshots" in index
    assert 'href="People/People.html#family"' in index  # the built-in identities too
    page = _page(box, "Snapshots/Snapshots.html")
    assert "<p>Snapshots here</p>" in page
    assert 'href="../index.html"' in page and 'href="../People/People.html#family"' in page
    assert 'href="Snapshots.html" aria-current="page"' in page  # where you are, marked


def test_a_second_draw_writes_nothing(box: Box, snapshots: None) -> None:
    from caixa.shell.draw import draw_shell

    draw_shell(box)
    again = draw_shell(box)
    assert again.written == [] and again.unchanged >= 2


def test_a_section_taken_away_takes_its_page(box: Box, snapshots: None) -> None:
    from caixa.shell.draw import RECORD, draw_shell
    from caixa.shell.sections import unregister

    draw_shell(box)
    record = json.loads((box.caixa_dir / RECORD).read_text(encoding="utf-8"))
    assert {"index.html", "Snapshots/Snapshots.html"} <= set(record)
    unregister("snapshots")
    drawn = draw_shell(box)
    assert drawn.removed == ["Snapshots/Snapshots.html"]
    assert not (box.root / "Snapshots").exists()  # its emptied folder goes too


def test_shell_js_is_one_of_the_page_scripts() -> None:
    from caixa import web

    assert "shell.js" in [name for name, *_ in web.PAGE_SCRIPTS]
    assert len(web.page_script_hashes()) == len(web.PAGE_SCRIPTS)
    assert all(f"'{h}'" in web.box_csp() for h in web.page_script_hashes())


def test_a_reset_takes_the_shells_pages(box: Box, snapshots: None) -> None:
    from caixa.reset import reset_box
    from caixa.shell.draw import RECORD, draw_shell

    draw_shell(box)
    reset_box(box)
    assert not (box.root / "Snapshots" / "Snapshots.html").exists()
    assert not (box.caixa_dir / RECORD).exists()
