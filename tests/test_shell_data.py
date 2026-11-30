"""Data written as pieces beside their page (InterfaceUpdates, ticket 20261130-07, R3, D6, D11)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa.box import Box

PREFIX, SUFFIX = "Caixa.piece(", ");\n"


def _rows(text: str) -> dict[str, Any]:
    assert text.startswith(PREFIX) and text.endswith(SUFFIX)
    found: dict[str, Any] = json.loads(text[len(PREFIX) : -len(SUFFIX)])
    return found


def test_a_long_list_is_split_into_pieces_within_the_limit() -> None:
    from caixa.shell.data import pieces

    rows = [{"name": f"Identity {n}", "items": n} for n in range(500)]
    made = pieces("identities", rows, limit=4_000)
    assert len(made) > 3
    assert all(len(text.encode("utf-8")) <= 4_000 for _, text in made)
    read = [_rows(text) for _, text in made]
    assert [r["n"] for r in read] == list(range(1, len(made) + 1))
    assert {r["of"] for r in read} == {len(made)} and {r["key"] for r in read} == {"identities"}
    assert [row for r in read for row in r["rows"]] == rows
    assert [name for name, _ in made][:2] == ["identities-1.js", "identities-2.js"]


def test_a_row_larger_than_the_limit_is_a_piece_of_its_own() -> None:
    from caixa.shell.data import pieces

    made = pieces("big", [{"text": "x" * 500}, {"text": "y"}], limit=200)
    assert [len(_rows(text)["rows"]) for _, text in made] == [1, 1]


@pytest.fixture
def box(tmp_path: Path) -> Box:
    return Box.create(tmp_path / "Box", name="Our box")


@pytest.fixture
def snapshots() -> Iterator[dict[str, Any]]:
    from caixa.shell.sections import Section, register, unregister

    seen: dict[str, Any] = {"rows": [{"name": f"Snapshot {n}"} for n in range(3)]}

    def draw(box: Box, shell: Any) -> str:
        seen["links"] = shell.pieces["snapshots"]["rows"]
        return f"<div class=\"shell-list\" data-pieces='{json.dumps(seen['links'])}'></div>"

    register(Section(
        key="snapshots", label="Snapshots", group="collections", order=95,
        page="Snapshots/Snapshots.html", count=lambda box: len(seen["rows"]),
        data=lambda box: {"rows": seen["rows"]}, draw=draw,
    ))  # fmt: skip
    yield seen
    unregister("snapshots")


def test_a_sections_data_is_written_beside_its_page(box: Box, snapshots: dict[str, Any]) -> None:
    from caixa.shell.draw import RECORD, draw_shell

    drawn = draw_shell(box)
    assert "Snapshots/.data/rows-1.js" in drawn.written
    assert snapshots["links"] == [".data/rows-1.js"]
    assert _rows((box.root / "Snapshots/.data/rows-1.js").read_text("utf-8"))["rows"] == (
        snapshots["rows"]
    )
    assert "Snapshots/.data/rows-1.js" in json.loads((box.caixa_dir / RECORD).read_text("utf-8"))
    page = (box.root / "Snapshots/Snapshots.html").read_text("utf-8")
    assert "data-pieces='[\".data/rows-1.js\"]'" in page
    assert draw_shell(box).written == []
    snapshots["rows"] = []
    again = draw_shell(box)
    assert "Snapshots/.data/rows-1.js" in again.removed or not (
        box.root / "Snapshots/.data/rows-1.js"
    ).read_text("utf-8").count("Snapshot")


def test_the_file_browser_does_not_show_data_folders(box: Box, tmp_path: Path) -> None:
    from caixa.service import Service

    (box.root / "People" / ".data").mkdir(parents=True, exist_ok=True)
    (box.root / "People" / ".data" / "identities-1.js").write_text("x", "utf-8")
    service = Service(roots=[tmp_path])
    try:
        service.box_open(str(box.root))
        names = [e["name"] for e in service.call("browse.list", {"path": "People"})["entries"]]
    finally:
        service.close()
    assert ".data" not in names
