"""The made-up vaults say what they are said to say (Istanbul/Obsidian, R1)."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

from note_vaults import (
    ALONE,
    FILE,
    HOSTILE,
    LINKS,
    NOTES,
    OTHERS,
    folder,
    hostile,
    large_history,
    large_notes,
    repository,
)

RULES = Path(__file__).parents[1] / "docs/ai/Istanbul/Obsidian/(2026-12-30) Obsidian Rules.md"


def files(at: Path) -> dict[str, bytes]:
    return {
        one.relative_to(at).as_posix(): one.read_bytes()
        for one in at.rglob("*")
        if one.is_file() and not one.is_symlink() and ".git" not in one.relative_to(at).parts
    }


def test_the_small_vault_is_the_same_as_a_folder_and_as_a_repository(tmp_path: Path) -> None:
    made = repository(tmp_path / "repository")
    there = files(folder(tmp_path / "folder"))
    assert there == files(made.at) and set(there) == {*NOTES, *OTHERS}
    assert set(made.notes()) == set(NOTES)
    assert (tmp_path / "folder" / "Elsewhere.md").is_symlink()


def test_a_repository_is_made_the_same_each_time(tmp_path: Path) -> None:
    one, two = repository(tmp_path / "one"), repository(tmp_path / "two", waiting=True)
    assert one.head() == two.head()
    assert one.git("log", "--format=%as %an %s").splitlines() == [
        "2020-08-24 Maria Costa Summer",
        "2019-08-03 Maria Costa Both",
        "2019-08-02 Maria Costa The old one",
        "2019-08-01 Rui Prado Water, by Rui",
        "2019-07-01 Maria Costa The boat has a folder",
        "2019-06-01 Maria Costa Only a picture",
        "2019-05-01 Maria Costa First notes",
    ]
    assert not one.git("status", "-s")
    assert {line.split(maxsplit=1)[1] for line in two.git("status", "-s").splitlines()} == {
        "Ideas.md", "Trips/Lake.md", '"Three laws.md"',
    }  # fmt: skip


def test_every_link_of_the_list_is_in_its_note_and_leads_to_one_that_is_there() -> None:
    for note, written, to in LINKS:
        text = NOTES[note]
        assert isinstance(text, str) and written in text, (note, written)
        assert to in (None, FILE) or to in NOTES, (note, written)


def test_the_rules_have_no_example_twice_and_name_every_kind_of_callout() -> None:
    text = RULES.read_text("utf-8")
    assert [int(n) for n in re.findall(r"^## (\d+)\.", text, re.M)] == list(range(1, 12))
    for table in re.split(r"\n\n", text):
        rows = [line for line in table.splitlines() if line.startswith("|")]
        assert len(rows) == len(set(rows)), rows


def test_a_hostile_vault_runs_when_git_is_used_as_usual(tmp_path: Path) -> None:
    made, ran = hostile(tmp_path / "hostile")
    assert not ran.exists() and set(HOSTILE) <= set(made.notes())
    subprocess.run(
        ["git", "-C", str(made.at), "status", "-s"],
        env={**os.environ, **ALONE},
        capture_output=True,
    )
    assert ran.exists()  # (so that a test in which it does not run says something)


def test_the_large_one_is_made_quickly(tmp_path: Path) -> None:
    made = large_history(tmp_path / "large", notes=600, commits=90)
    assert int(made.git("rev-list", "--count", "HEAD")) == 90
    assert len(made.notes()) == 600 == len(dict(large_notes(600)))
