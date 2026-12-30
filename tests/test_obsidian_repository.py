"""A vault that is a Git repository, brought into a box with its history (Istanbul/Obsidian, D13 to D15, D19, D23, R7, R8)."""

from __future__ import annotations

import os
import shutil
from datetime import datetime
from pathlib import Path

import pytest
from note_box import bring, commits, files, in_box, its_notes, notes, rows, with_dates
from note_vaults import NOTES, RUI, Repository, folder, hostile, repository, write

from caixa.box import Box
from caixa.collectors.inputs import InputError
from caixa.collectors.obsidian import Obsidian
from caixa.obsidian import git


@pytest.fixture
def box(tmp_path: Path) -> Box:
    return Box.create(tmp_path / "box", "Maria's box")


@pytest.fixture
def made(tmp_path: Path) -> Repository:
    return repository(tmp_path / "from" / "My Vault", waiting=True)


def test_it_comes_in_as_its_last_commit_has_it_with_its_history(box: Box, made: Repository) -> None:
    before = with_dates(made.at)
    done = bring(box, made.at)
    assert with_dates(made.at) == before
    assert its_notes(box) == made.notes() and (done.inserted, done.pages) == (len(NOTES), len(NOTES))
    assert commits(in_box(box)) == commits(made)
    assert in_box(box).git("status", "--porcelain") == "" and in_box(box).git("branch", "--show-current") == "main"
    [row] = rows(box, "SELECT kind, branch, source_commit, box_commit, source FROM note_vaults")
    assert row == ("repository", "main", made.head(), in_box(box).head(), str(made.at.resolve()))
    assert done.warnings == [
        "3 notes have changes that are not committed: Ideas.md, Three laws.md, Trips/Lake.md. The box gets them as they were at the "
        "last commit. Commit in the vault, and import it again."
    ]


def test_when_a_note_was_written_and_changed_is_known_from_its_commits(box: Box, made: Repository) -> None:
    bring(box, made.at)
    found = notes(box)
    laws, boat, water = found["Three laws.md"], found["Projects/Boat.md"], found["\u00c1gua.md"]
    assert (laws["when"], laws["by"], laws["precision"]) == ("2019-05-01T11:00:00+00:00", "commit", "second")
    assert laws["changed"] == "2019-05-01T11:00:00+00:00"
    assert boat["by"] == "property" and boat["changed"] == "2020-08-24T11:00:00+00:00"
    assert (water["when"], water["by"]) == ("2019-08-01T11:00:00+00:00", "commit")
    assert found["Journal/2020-08-21.md"]["by"] == "name"
    assert dict(rows(box, "SELECT path, versions FROM notes"))["Projects/Boat.md"] == 2
    file = box.root / "Obsidian/My Vault/\u00c1gua.md"
    assert datetime.fromtimestamp(file.stat().st_mtime).astimezone().isoformat()[:10] == "2019-08-01"


def test_the_preview_says_what_comes_and_what_is_not_committed(box: Box, made: Repository) -> None:
    before = files(box.root)
    said = Obsidian().preview(made.at, {}, box)
    assert {path for path in files(box.root) if "sqlite" not in path} == {path for path in before if "sqlite" not in path}
    assert said.items == len(NOTES) and not said.blocked
    text = "\n".join(said.about)
    assert "It is a Git repository, on its branch main: the notes of its last commit come in." in text
    assert "6 commits touched a note. They come too, as the history of the notes." in text
    assert said.warnings[0].startswith("3 notes have changes that are not committed: Ideas.md, Three laws.md, Trips/Lake.md.")
    asked = Obsidian().ask(made.at, box)
    assert asked.about == [
        f"My Vault: an Obsidian vault with {len(NOTES)} notes.",
        "It is a Git repository, on its branch main: the notes of its last commit come in.",
    ]


def test_names_and_addresses_come_with_the_history_and_make_no_identity(box: Box, made: Repository) -> None:
    before = rows(box, "SELECT COUNT(*) FROM people")
    bring(box, made.at)
    assert f"{RUI[0]}|{RUI[1]}" in "\n".join(commits(in_box(box)))
    assert rows(box, "SELECT COUNT(*) FROM people") == before


def test_nothing_of_a_hostile_vault_runs(box: Box, tmp_path: Path) -> None:
    made, ran = hostile(tmp_path / "from" / "Hostile")
    before = with_dates(made.at)
    Obsidian().preview(made.at, {}, box)
    bring(box, made.at)
    bring(box, made.at)
    assert not ran.exists() and with_dates(made.at) == before and its_notes(box, "Hostile") == made.notes()


def test_without_git_it_is_refused_and_a_plain_folder_is_not(
    box: Box, made: Repository, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plain = folder(tmp_path / "from" / "Plain")
    monkeypatch.setenv("PATH", str(tmp_path))
    for call in (lambda: Obsidian().preview(made.at, {}, box), lambda: bring(box, made.at), lambda: Obsidian().ask(made.at, box)):
        with pytest.raises(InputError, match="My Vault is a Git repository, and Git is not installed on this computer") as wrong:
            call()
        assert any("xcode-select --install" in line for line in wrong.value.details)
    assert bring(box, plain).inserted == len(NOTES)


def test_a_folder_in_a_larger_repository_and_one_without_a_commit_are_plain(box: Box, tmp_path: Path) -> None:
    larger = Repository.new(tmp_path / "from" / "All")
    larger.commit("2020-01-01", "One", {"Notes/a.md": "a", "Notes/b.md": "b", "code.py": "x"})
    write(larger.at, {"Notes/b.md": "Not committed"})
    said = Obsidian().preview(larger.at / "Notes", {}, box).about
    assert (
        "It is a part of the Git repository All, and not one itself. So it is taken as a plain folder, without a history." in said
    )
    bring(box, larger.at / "Notes")
    assert files(box.root / "Obsidian" / "Notes") == {"a.md": b"a", "b.md": b"Not committed"}
    new = Repository.new(tmp_path / "from" / "New")
    write(new.at, {"a.md": "a"})
    assert (
        "Nothing was ever committed in its Git repository. So it is taken as a plain folder, as it is now."
        in Obsidian().preview(new.at, {}, box).about
    )
    bring(box, new.at)
    assert files(box.root / "Obsidian" / "New") == {"a.md": b"a"} and {
        row[0] for row in rows(box, "SELECT kind FROM note_vaults")
    } == {"folder"}


def test_a_repository_that_has_no_note_is_refused(box: Box, tmp_path: Path) -> None:
    made = Repository.new(tmp_path / "from" / "Code")
    made.commit("2020-01-01", "One", {"a.py": "a"})
    write(made.at, {"New.md": "x"})
    with pytest.raises(InputError, match="There is no Markdown file in the last commit of Code"):
        bring(box, made.at)
    assert rows(box, "SELECT * FROM note_vaults") == []


def test_a_commit_by_itself_and_a_short_history(box: Box, made: Repository, tmp_path: Path) -> None:
    made.git("clone", "-q", "--depth", "2", f"file://{made.at}", str(tmp_path / "from" / "Short"))
    bring(box, tmp_path / "from" / "Short")
    assert its_notes(box, "Short") == made.notes() and len(commits(in_box(box, "Short"))) >= 2
    first = made.git("rev-list", "--max-parents=0", "HEAD")
    made.git("stash", "-q", "-u")
    made.git("checkout", "-q", first)
    said = Obsidian().preview(made.at, {}, box)
    assert "It is a Git repository: the notes of its last commit come in." in said.about
    bring(box, made.at)
    assert set(its_notes(box)) == {"Boat.md", "Trips/Lake.md", "Three laws.md", "Secret.md"}


def test_a_history_that_is_not_whole_changes_nothing(box: Box, made: Repository) -> None:
    old = (
        made.git("rev-parse", "HEAD~4:Secret.md")
        if made.git("ls-tree", "HEAD~4", "Secret.md")
        else made.git("rev-parse", ":/First:Secret.md")
    )
    (made.at / ".git/objects" / old[:2] / old[2:]).unlink()
    with pytest.raises(InputError, match="Git cannot read the repository My Vault"):
        bring(box, made.at)
    assert rows(box, "SELECT * FROM notes") == [] and its_notes(box) == {}


def test_a_note_whose_name_is_no_text_is_named(box: Box, tmp_path: Path) -> None:
    made = Repository.new(tmp_path / "from" / "Old")
    write(made.at, {"a.md": "a"})
    (made.at / os.fsdecode(b"caf\xe9.md")).write_bytes(b"x")
    made.commit("2020-01-01", "One")
    done = bring(box, made.at)
    assert done.warnings == ["1 note or folder could not be read. caf\ufffd.md: its name is not text."]
    assert its_notes(box, "Old") == {"a.md": b"a"}


def test_a_large_part_of_it_is_read_by_several_processes(box: Box, tmp_path: Path) -> None:
    made = Repository.new(tmp_path / "from" / "Many")
    texts = {f"Folder {number % 7}/Note {number}.md": f"Note {number}, see [[Note {number + 1}]].\n" for number in range(1200)}
    made.commit("2020-01-01", "One", texts)
    assert bring(box, made.at).inserted == 1200
    assert its_notes(box, "Many") == {path: text.encode() for path, text in texts.items()}


def test_the_repository_in_the_box_reads_with_plain_git(box: Box, made: Repository, tmp_path: Path) -> None:
    bring(box, made.at)
    shutil.rmtree(made.at)
    here = in_box(box)
    assert here.git("show", "HEAD~1:Projects/Boat.md") == "# Boat\n\nThe boat is on the lake all summer."
    assert here.git("log", "--follow", "--format=%s", "--", "Projects/Boat.md").splitlines() == [
        "Summer",
        "The boat has a folder",
        "First notes",
    ]
    assert here.git("fsck", "--strict") == ""
    assert list(git.which(here.at))
