"""Undoing the import of a vault, resetting a box that has some, and drawing the reader again (Istanbul/Obsidian, D39, R9)."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest
from fixtures import family
from note_vaults import NOTES, folder, write

from caixa import reset, undo
from caixa.box import Box
from caixa.obsidian import importing
from caixa.obsidian import undo as notes_undo
from caixa.service import Service


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Maria's box", owner=family.OWNER.name)
    yield made
    made.close()


@pytest.fixture
def box(service: Service) -> Box:
    return service._require_box()


@pytest.fixture
def vault(tmp_path: Path) -> Path:
    return folder(tmp_path / "from" / "My Vault")


def bring(service: Service, source: Path, collector: str = "obsidian") -> dict[str, Any]:
    done = service.wait(service.import_start(collector, str(source))["id"], 120)
    assert done["status"] == "done", done["error"]
    return done


def take_back(service: Service) -> dict[str, Any]:
    done = service.wait(service.import_undo()["id"], 120)
    assert done["status"] == "done", done["error"]
    result: dict[str, Any] = done["result"]
    return result


def seen(box: Box) -> dict[str, tuple[bytes, float]]:
    """Every file of the vaults and the reader, but for when each vault was brought up to date."""
    there = box.root / "Obsidian"
    return {
        p.relative_to(there).as_posix(): (
            p.read_bytes(),
            0 if ".reader" in p.parts or p.name == "index.html" else p.stat().st_mtime,
        )
        for p in there.rglob("*")
        if p.is_file()
    }


def table(box: Box, name: str) -> list[tuple[Any, ...]]:
    with box.master(read_only=True) as master:
        return [tuple(row) for row in master.connection.execute(f"SELECT * FROM {name} ORDER BY 1, 2")]


TABLES = ("note_vaults", "notes", "note_links", "note_tags", "items", "change_log", "imports")


def change(vault: Path) -> None:
    write(vault, {"New.md": "[[Rui Prado]]", "Three laws.md": "Other laws.\n"})
    (vault / "Trips").rename(vault / "Travels")
    (vault / "Letter.md").unlink()


def test_undoing_the_first_import_takes_out_all_of_it(service: Service, box: Box, vault: Path) -> None:
    before = sorted(p.name for p in box.root.iterdir())
    bring(service, vault)
    assert (box.root / "Obsidian" / "index.html").exists()
    done = take_back(service)
    assert done["files_removed"] >= len(NOTES)
    assert "Obsidian" not in {p.name for p in box.root.iterdir()} and set(before) <= {p.name for p in box.root.iterdir()}
    assert table(box, "notes") == table(box, "note_vaults") == table(box, "items") == []
    bring(service, vault)
    assert len(table(box, "notes")) == len(NOTES)


def test_undoing_a_later_import_puts_back_what_it_replaced_moved_and_marked(service: Service, box: Box, vault: Path) -> None:
    bring(service, vault)
    files, tables = seen(box), {name: table(box, name) for name in TABLES}
    change(vault)
    bring(service, vault)
    assert seen(box) != files
    take_back(service)
    assert seen(box) == files and {name: table(box, name) for name in TABLES} == tables
    assert not (box.root / "Obsidian/My Vault/Travels").exists()


def test_two_imports_are_undone_one_after_the_other(service: Service, box: Box, vault: Path, tmp_path: Path) -> None:
    bring(service, vault)
    first = seen(box)
    bring(service, write(tmp_path / "Second", {"a.md": "x"}))
    change(vault)
    bring(service, vault)
    take_back(service)
    take_back(service)
    assert seen(box) == first
    take_back(service)
    assert not (box.root / "Obsidian").exists()


def test_what_somebody_did_since_is_not_lost_by_undoing(service: Service, box: Box, vault: Path) -> None:
    bring(service, vault)
    change(vault)
    bring(service, vault)
    here = box.root / "Obsidian" / "My Vault"
    write(here, {"Three laws.md": "Mine.\n", "New.md": "Mine too.\n", "Travels/Mine.md": "Only here.\n", "Plan.pdf": "x"})
    take_back(service)
    there = {path for path in seen(box) if path.startswith("My Vault/")}
    assert (here / "Three laws.md").read_bytes() == b"1. One\n2. Two\n3. Three\n"
    assert (here / "Three laws (changed in the box).md").read_text() == "Mine.\n"
    assert (here / "New (changed in the box).md").read_text() == "Mine too.\n" and not (here / "New.md").exists()
    assert (
        (here / "Travels/Mine.md").read_text() == "Only here.\n"
        and "My Vault/Trips/Lake.md" in there
        and "My Vault/Plan.pdf" in there
    )


def test_undoing_another_import_leaves_the_vaults_alone(service: Service, box: Box, vault: Path, fixture_family: Any) -> None:
    bring(service, vault)
    chat = fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt"
    bring(service, chat, "whatsapp")
    write(box.root / "Obsidian/My Vault", {"Mine.md": "Only here.\n"})
    was = seen(box)
    take_back(service)
    assert seen(box) == was and len(table(box, "notes")) == len(NOTES)


def test_an_import_that_was_stopped_can_be_undone(
    service: Service, box: Box, vault: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bring(service, vault)
    files = seen(box)
    change(vault)

    def fails(*_said: Any) -> None:
        raise RuntimeError("something is wrong")

    with monkeypatch.context() as patch:
        patch.setattr(importing.store, "save", fails)
        job = service.wait(service.import_start("obsidian", str(vault))["id"], 60)
        assert job["status"] == "failed" and seen(box) != files
    take_back(service)
    assert seen(box) == files


def test_what_is_kept_takes_no_room_where_the_disk_allows(service: Service, box: Box, vault: Path, tmp_path: Path) -> None:
    bring(service, vault)
    notes_undo.keep(box, tmp_path / "kept")
    note = "My Vault/Three laws.md"
    assert os.path.samefile(tmp_path / "kept" / "files" / note, box.root / "Obsidian" / note)
    assert not (tmp_path / "kept" / "files" / ".reader").exists()


def test_on_a_disk_without_links_it_is_copied(
    service: Service, box: Box, vault: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no(*_said: Any, **_more: Any) -> None:
        raise OSError(95, "Operation not supported")

    monkeypatch.setattr(os, "link", no)
    bring(service, vault)
    files = seen(box)
    change(vault)
    bring(service, vault)
    take_back(service)
    assert seen(box) == files


def test_a_reset_takes_the_vaults_out_and_names_what_somebody_put_there(service: Service, box: Box, vault: Path) -> None:
    bring(service, vault)
    write(box.root / "Obsidian/My Vault", {"Mine.md": "Only here.\n", "Letter.md": "Changed.\n"})
    done = service.box_reset()
    assert done["left"] == ["Obsidian/My Vault/Letter.md", "Obsidian/My Vault/Mine.md"]
    assert set(seen(box)) == {"My Vault/Letter.md", "My Vault/Mine.md"} and table(box, "notes") == []
    shutil.rmtree(box.root / "Obsidian")
    bring(service, vault)
    assert service.box_reset()["left"] == [] and not (box.root / "Obsidian").exists()
    assert "Obsidian" in reset.WRITTEN_LATER


def test_the_reader_is_drawn_again_from_the_box_alone(service: Service, box: Box, vault: Path) -> None:
    bring(service, vault)
    (vault / "Letter.md").unlink()
    bring(service, vault)
    files = seen(box)
    shutil.rmtree(vault)
    shutil.rmtree(box.root / "Obsidian/.reader")
    (box.root / "Obsidian/index.html").unlink()
    done = service.wait(service.obsidian_draw()["id"], 60)
    assert done["status"] == "done" and done["result"] == {"pages": len(NOTES), "warnings": []}
    assert seen(box) == files
    (box.root / "Obsidian/My Vault/Letter.md").unlink()
    done = service.wait(service.obsidian_draw()["id"], 60)
    assert done["result"]["warnings"] == [
        "1 note is not in the box's folder any more: My Vault/Letter.md. Import the vault again to bring it back."
    ]


def test_the_vaults_are_not_among_the_files_of_other_imports(service: Service, box: Box, vault: Path) -> None:
    bring(service, vault)
    assert not [path for path in undo.visible_files(box) if path.startswith("Obsidian/")]
