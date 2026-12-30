"""What is in a vault, and what stays out of it (Istanbul/Obsidian, Rules, section 1; D5, D7, D9)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from note_vaults import NOTES, folder, write

from caixa.obsidian.vault import scan, settings


def test_only_markdown_files_that_are_not_hidden(tmp_path: Path) -> None:
    found = scan(folder(tmp_path / "Vault"))
    assert found.notes == sorted(NOTES)
    assert found.others == {"jpg": 1, "pdf": 1, "canvas": 1, "base": 1}
    assert found.links == ["Elsewhere.md"] and not found.unreadable and not found.vaults


def test_links_of_the_file_system_lead_nowhere(tmp_path: Path) -> None:
    write(tmp_path / "Other", {"Private.md": "Not of this vault.\n"})
    vault = write(tmp_path / "Vault", {"A.md": "x"})
    os.symlink(tmp_path / "Other", vault / "Out")
    os.symlink(vault, vault / "Round")
    assert scan(vault).notes == ["A.md"] and scan(vault).links == ["Out", "Round"]


def test_vaults_in_a_folder(tmp_path: Path) -> None:
    write(tmp_path, {"Two/.obsidian/app.json": "{}", "Two/a.md": "x", "One/.obsidian/app.json": "{}", "Not/b.md": "x"})
    assert scan(tmp_path).vaults == ["One", "Two"] and scan(tmp_path).notes == ["Not/b.md", "Two/a.md"]


def test_names_with_an_ending_only_and_without_one(tmp_path: Path) -> None:
    write(tmp_path, {"Makefile": "x", "a.b.C": "x", "note.markdown": "x", ".md": "x", "x.md/y.md": "x"})
    found = scan(tmp_path)
    assert found.notes == ["x.md/y.md"] and found.others == {"": 1, "c": 1, "markdown": 1}


def test_a_note_that_is_only_in_icloud_is_there_and_cannot_be_read(tmp_path: Path) -> None:
    write(tmp_path, {"a.md": "x", "Projects/.Boat.md.icloud": "bplist", "Projects/.boat.jpg.icloud": "bplist"})
    found = scan(tmp_path)
    assert found.notes == ["a.md"] and list(found.unreadable) == ["Projects/Boat.md"] and not found.others


def test_a_name_that_is_no_text(tmp_path: Path) -> None:
    write(tmp_path, {"b.md": "x"})
    try:
        (tmp_path / os.fsdecode(b"caf\xe9.md")).write_text("x")
    except OSError:
        pytest.skip("this file system has no such names")
    assert scan(tmp_path).notes == ["b.md"] and list(scan(tmp_path).unreadable) == ["caf?.md"]


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="everything can be read")
def test_a_folder_that_cannot_be_read(tmp_path: Path) -> None:
    write(tmp_path, {"Shut/a.md": "x", "b.md": "x"})
    (tmp_path / "Shut").chmod(0)
    try:
        assert list(scan(tmp_path).unreadable) == ["Shut"]
    finally:
        (tmp_path / "Shut").chmod(0o755)


@pytest.mark.parametrize(
    "app, daily, strict, form",
    [
        ('{"strictLineBreaks": true}', '{"format": "DD.MM.YYYY"}', True, "DD.MM.YYYY"),
        ('{"strictLineBreaks": false}', '{"format": ""}', False, "YYYY-MM-DD"),
        ("not json", "[1]", False, "YYYY-MM-DD"),
        ('{"strictLineBreaks": "yes"}', '{"format": 3}', False, "YYYY-MM-DD"),
        (None, None, False, "YYYY-MM-DD"),
    ],
)
def test_the_two_settings(tmp_path: Path, app: str | None, daily: str | None, strict: bool, form: str) -> None:
    write(tmp_path, {f".obsidian/{name}.json": text for name, text in (("app", app), ("daily-notes", daily)) if text is not None})
    assert (settings(tmp_path).strict, settings(tmp_path).daily) == (strict, form)
