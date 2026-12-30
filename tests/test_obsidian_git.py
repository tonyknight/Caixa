"""Reading a vault that is a Git repository, and carrying its history over (Istanbul/Obsidian, D13 to D15, D19, R7, R8; Rules, section 10)."""

from __future__ import annotations

import os
import random
import subprocess
from pathlib import Path
from typing import Any

import pytest
from note_box import commits, tree, with_dates
from note_vaults import MARIA, NOTES, RUI, Repository, hostile, repository, write

from caixa.collectors.inputs import InputError
from caixa.obsidian import git
from caixa.obsidian.git import carry_over, history, of, waiting


def carried(made: Repository, at: Path) -> tuple[git.History, Repository]:
    found = of(made.at)
    assert found is not None
    past, last = carry_over(found, found.head(), found.branch(), at)
    box = Repository(at)
    assert last == (box.head() if past.commits else "")
    return past, box


# --- which folder is a repository ---


def test_a_folder_is_a_repository_when_git_is_its_own_and_it_has_a_commit(tmp_path: Path) -> None:
    made = Repository.new(tmp_path / "Vault")
    assert of(made.at) is None  # (nothing was ever committed)
    made.commit("2020-01-01", "One", {"Deep/Notes/a.md": "x"})
    found = of(made.at)
    assert found is not None and found.branch() == "main" and found.head() == made.head()
    assert of(made.at / "Deep") is None and of(tmp_path) is None
    made.git("checkout", "-q", "--detach")
    assert found.branch() == ""


def test_a_repository_that_lies_elsewhere_counts_and_a_broken_one_is_named(tmp_path: Path) -> None:
    made = Repository.new(tmp_path / "Vault")
    made.commit("2020-01-01", "One", {"a.md": "x"})
    made.git("worktree", "add", "-q", str(tmp_path / "Second"), "-b", "second")
    found = of(tmp_path / "Second")
    assert found is not None and found.branch() == "second" and set(found.notes(found.head())[0]) == {"a.md"}
    write(tmp_path / "Broken", {".git/HEAD": "nonsense", "a.md": "x"})
    with pytest.raises(InputError, match="Git cannot read the repository Broken"):
        of(tmp_path / "Broken")


def test_without_git_it_says_what_to_install(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repository(tmp_path / "Vault")
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(InputError, match="Git is not installed on this computer") as wrong:
        of(tmp_path / "Vault")
    assert "xcode-select" in wrong.value.details[0]
    assert of(write(tmp_path / "Plain", {"a.md": "x"})) is None


# --- what the last commit has, and what is not committed ---


def test_the_notes_of_the_last_commit(tmp_path: Path) -> None:
    made = repository(tmp_path / "Vault", waiting=True)
    found = of(made.at)
    assert found is not None
    notes, strange = found.notes(found.head())
    texts = found.contents(notes.values())
    committed = {path: texts[text] for path, text in notes.items()}
    assert committed == made.notes() and set(committed) == set(NOTES) and not strange
    there = [
        p.relative_to(made.at).as_posix()
        for p in made.at.rglob("*.md")
        if not p.is_symlink() and "/." not in f"/{p.relative_to(made.at)}"
    ]
    assert waiting(found, [*there, "Archive/LOUD.MD"], notes) == ["Ideas.md", "Three laws.md", "Trips/Lake.md"]


def test_line_ends_are_no_change(tmp_path: Path) -> None:
    made = Repository.new(tmp_path / "Vault")
    made.commit("2020-01-01", "One", {"a.md": "one\ntwo\n", "b.md": "one\r\ntwo\r\n", "c.md": "one", "Cafe\u0301.md": "x"})
    write(made.at, {"a.md": "one\r\ntwo\r\n", "b.md": "one\ntwo\n", "c.md": "other"})
    found = of(made.at)
    assert found is not None
    texts = found.notes(found.head())[0]
    assert waiting(found, texts, texts) == ["c.md"]
    there = [path.replace("e\u0301", "\u00e9") for path in texts]
    assert waiting(found, there, texts) == ["c.md"]
    assert waiting(found, ["a.md", "b.md"], texts, ["c.md"]) == ["Cafe\u0301.md"]  # (one that cannot be read may be as it was)


# --- the history ---


def test_every_commit_that_touched_a_note_comes_and_nothing_else(tmp_path: Path) -> None:
    made = repository(tmp_path / "Vault")
    before = with_dates(made.at)
    past, box = carried(made, tmp_path / "box")
    assert with_dates(made.at) == before
    assert tree(box) == tree(made) and set(tree(box)) == set(NOTES)
    assert commits(box) == commits(made) and len(past.commits) == 6 and "Only a picture" not in "".join(commits(box))
    assert f"{RUI[0]}|{RUI[1]}|1564657200 +0100|{RUI[0]}|1564657200 +0100|Water, by Rui" in commits(box)
    assert box.git("log", "--merges", "--format=%s") == "Both"
    said = box.git("rev-list", "--objects", "--all") + box.git("cat-file", "--batch-all-objects", "--batch-check")
    for other in (b"/etc/hostname", b"a contract", b"apiKey", b"Thrown away"):
        for name in {line.split()[0] for line in said.splitlines()}:
            assert other not in subprocess.run(["git", "-C", str(box.at), "cat-file", "-p", name], capture_output=True).stdout
    assert (
        box.git("fsck", "--strict") == "" and box.git("status", "--porcelain", "-uno").count("\n") >= 16
    )  # (no file is there yet)


def test_which_commit_is_which(tmp_path: Path) -> None:
    made = repository(tmp_path / "Vault")
    past, box = carried(made, tmp_path / "box")
    pairs = list(git.which(box.at))
    assert [name for name, _here in pairs] == [name for _mark, name in past.commits] and pairs[-1] == (made.head(), box.head())
    for name, here in pairs:
        assert made.git("log", "-1", "--format=%s", name) == box.git("log", "-1", "--format=%s", here)
        assert tree(made, name) == tree(box, here)


def test_a_note_is_followed_through_its_names(tmp_path: Path) -> None:
    made = repository(tmp_path / "Vault")
    found = of(made.at)
    assert found is not None
    past = history(found, found.head())
    assert set(past.notes) == set(NOTES)

    def of_note(path: str) -> list[tuple[str, str]]:
        return [(one.when.date().isoformat(), one.path) for one in past.notes[path].versions]

    assert of_note("Projects/Boat.md") == [("2019-05-01", "Boat.md"), ("2020-08-24", "Projects/Boat.md")]
    assert of_note("\u00c1gua.md") == [("2019-08-01", "\u00c1gua.md")]
    assert of_note("Three laws.md") == [("2019-05-01", "Three laws.md")] and of_note("Letter.md") == [("2020-08-24", "Letter.md")]
    assert past.notes["\u00c1gua.md"].versions[0].when.utcoffset().total_seconds() == 3600  # type: ignore[union-attr]


def test_what_was_there_at_an_earlier_commit(tmp_path: Path) -> None:
    made = repository(tmp_path / "Vault")
    found = of(made.at)
    assert found is not None
    earlier = made.git("rev-parse", "HEAD~1")
    past = history(found, found.head(), before=earlier)
    assert past.before is not None and set(past.before) == {
        "Projects/Boat.md",
        "Trips/Lake.md",
        "Three laws.md",
        "Old/Projects/Boat.md",
        "\u00c1gua.md",
    }
    assert past.before["Projects/Boat.md"] is past.notes["Projects/Boat.md"]
    assert history(found, found.head(), before="0" * 40).before is None


def test_a_reorganized_folder_and_a_note_changed_on_a_branch_meanwhile(tmp_path: Path) -> None:
    made = Repository.new(tmp_path / "Vault")
    text = "".join(f"Line {number} of the boat.\n" for number in range(20))
    made.commit("2020-01-01", "One", {"Boats/One.md": text, "Boats/Two.md": text.replace("boat", "lake")})
    made.git("switch", "-q", "-c", "side")
    made.commit("2020-01-02", "Changed on a branch", {"Boats/One.md": text + "And more.\n"})
    made.git("switch", "-q", "main")
    made.git("mv", "Boats", "Projects")
    made.commit("2020-01-03", "Moved")
    made.git("merge", "-q", "--no-edit", "side", day="2020-01-04")
    past, box = carried(made, tmp_path / "box")
    assert [(one.when.day, one.path) for one in past.notes["Projects/One.md"].versions] == [
        (1, "Boats/One.md"),
        (2, "Boats/One.md"),
    ]
    assert len(past.notes["Projects/Two.md"].versions) == 1 and tree(box) == tree(made)


def test_a_branch_that_a_merge_threw_away_is_history_too(tmp_path: Path) -> None:
    made = Repository.new(tmp_path / "Vault")
    made.commit("2020-01-01", "One", {"a.md": "a"})
    made.git("switch", "-q", "-c", "side")
    made.commit("2020-01-02", "Thrown away", {"b.md": "b"})
    made.git("switch", "-q", "main")
    made.commit("2020-01-03", "Two", {"c.md": "c"})
    made.git("merge", "-q", "-s", "ours", "-m", "Not theirs", "side", day="2020-01-04")
    made.commit("2020-01-05", "A picture", {"d.jpg": "d"})
    past, box = carried(made, tmp_path / "box")
    assert sorted(line.rsplit("|", 1)[1] for line in commits(box)) == ["Not theirs", "One", "Thrown away", "Two"]
    assert set(past.notes) == {"a.md", "c.md"}


def test_links_strange_names_and_notes_that_became_something_else(tmp_path: Path) -> None:
    made = Repository.new(tmp_path / "Vault")
    made.commit("2020-01-01", "One", {"a.md": "a", "b.md": "b", 'Quoted "so" \\ and\nso.md': "q", "sp ace/\u00c1 b.md": "s"})
    os.symlink("/etc/hostname", made.at / "link.md")
    made.commit("2020-01-02", "Only a link")
    (made.at / "link.md").rename(made.at / "moved.md")
    (made.at / "a.md").unlink()
    os.symlink("b.md", made.at / "a.md")
    made.commit("2020-01-03", "A link in place of a note", {"b.md": "b"})
    (made.at / "b.md").rename(made.at / "b.txt")
    (made.at / os.fsdecode(b"caf\xe9.md")).write_bytes(b"x")
    made.commit("2020-01-04", "No note any more")
    past, box = carried(made, tmp_path / "box")
    assert set(tree(box)) == {'Quoted "so" \\ and\nso.md', "sp ace/\u00c1 b.md"} == set(past.notes)
    assert [line.rsplit("|", 1)[1] for line in commits(box)] == ["No note any more", "A link in place of a note", "One"]
    assert git.Repository(made.at).notes("HEAD")[1] == ["caf\ufffd.md"]


def test_a_repository_without_any_note(tmp_path: Path) -> None:
    made = Repository.new(tmp_path / "Vault")
    made.commit("2020-01-01", "One", {"a.txt": "a"})
    past, _box = carried(made, tmp_path / "box")
    assert past.commits == [] and past.notes == {}


def test_messages_and_encodings_come_as_they_are(tmp_path: Path) -> None:
    made = Repository.new(tmp_path / "Vault")
    write(made.at, {"a.md": "a"})
    made.git("add", "-A")
    made.git(
        "-c",
        "i18n.commitEncoding=ISO-8859-1",
        "commit",
        "-q",
        "-m",
        "Caf\u00e9\n\nfrom :1\nM 100644 x\ndata 5\n",
        day="2020-01-01",
    )
    write(made.at, {"a.md": "b"})
    made.git("commit", "-q", "-a", "--cleanup=verbatim", "-m", "no end of line", day="2020-01-02")
    _past, box = carried(made, tmp_path / "box")
    assert "encoding ISO-8859-1" in box.git("cat-file", "commit", "HEAD~1")
    assert box.git("log", "--format=%B") == made.git("log", "--format=%B") and box.head() == made.head()


def test_nothing_of_a_hostile_repository_runs(tmp_path: Path) -> None:
    made, ran = hostile(tmp_path / "Vault")
    before = with_dates(made.at)
    found = of(made.at)
    assert found is not None
    notes, _strange = found.notes(found.head())
    assert waiting(found, notes, notes) == ["Script.md"]
    history(found, found.head())
    _past, last = carry_over(found, found.head(), found.branch(), tmp_path / "box")
    assert last and not ran.exists() and with_dates(made.at) == before
    assert set(found.notes(found.head())[0]) == set(git.Repository(tmp_path / "box").notes("HEAD")[0])


def test_a_missing_text_of_a_partial_clone_is_asked_of_nobody(tmp_path: Path) -> None:
    made, ran = hostile(tmp_path / "Vault")
    found = of(made.at)
    assert found is not None
    text = found.notes(found.head())[0]["Data.md"]
    (made.at / ".git" / "objects" / text[:2] / text[2:]).unlink()
    with pytest.raises(InputError):
        found.contents([text])
    with pytest.raises(InputError):
        carry_over(found, found.head(), "main", tmp_path / "box")
    assert not ran.exists()


def test_the_name_of_its_branch_is_the_boxs(tmp_path: Path) -> None:
    made = Repository.new(tmp_path / "Vault")
    made.commit("2020-01-01", "One", {"a.md": "a"})
    made.git("switch", "-q", "-c", "notes/\u00c1gua")
    _past, box = carried(made, tmp_path / "box")
    assert git.Repository(box.at).branch() == "notes/\u00c1gua"
    made.git("checkout", "-q", "--detach")
    _past, box = carried(made, tmp_path / "other")
    assert git.Repository(box.at).branch() == "main"


# --- histories made by chance ---


def by_chance(at: Path, seed: int) -> Repository:
    """Some 40 commits: notes and other files written, changed, renamed, removed, moved with their folders, on branches that are
    merged, one side winning where they meet."""
    chance, made, day = random.Random(seed), Repository.new(at), 0
    names = [f"{folder}{name}" for folder in ("", "A/", "A/B/", "C/", ".hidden/") for name in ("x.md", "y.md", "z.MD", "p.jpg")]
    made.commit("2020-01-01", "0", {"x.md": "x\n"})
    branches = ["main"]
    for number in range(1, 40):
        day += 1
        there = [
            p.relative_to(at).as_posix()
            for p in at.rglob("*")
            if p.is_file() and not p.relative_to(at).as_posix().startswith(".git/")
        ]
        what = chance.random()
        if what < 0.12 and len(branches) < 4:
            branches.append(f"b{number}")
            made.git("switch", "-q", "-c", branches[-1])
        elif what < 0.3 and len(branches) > 1:
            made.git("switch", "-q", chance.choice(branches))
        elif what < 0.42 and len(branches) > 1:
            here = made.git("branch", "--show-current")
            other = chance.choice([one for one in branches if one != here])
            how = chance.choice((["-X", "ours"], ["-X", "theirs"], ["-s", "ours"]))
            env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull}
            for role in ("AUTHOR", "COMMITTER"):
                env[f"GIT_{role}_NAME"], env[f"GIT_{role}_EMAIL"] = MARIA
                env[f"GIT_{role}_DATE"] = f"{1577880000 + day * 86400} +0000"
            done = subprocess.run(
                ["git", "-C", str(at), "merge", "-q", "--no-ff", "-m", f"{number}", *how, other], env=env, capture_output=True
            )
            if done.returncode:
                made.git("merge", "--abort")
        else:
            changes: dict[str, Any] = {}
            for path in chance.sample(names, 2):
                if not any(path.startswith(f"{one}/") or one.startswith(f"{path}/") for one in there):
                    changes[path] = "".join(f"{chance.randrange(9)} {path}\n" for _ in range(chance.randrange(6)))
            if there and chance.random() < 0.5:
                old, new = chance.choice(there), chance.choice(names)
                if new not in there and new not in changes and old not in changes:
                    (at / new).parent.mkdir(parents=True, exist_ok=True)
                    (at / old).rename(at / new)
            elif there and chance.random() < 0.5 and (gone := chance.choice(there)) not in changes:
                changes[gone] = None
            write(at, {path: text for path, text in changes.items() if text is not None})
            for path in [path for path, text in changes.items() if text is None]:
                (at / path).unlink()
            made.git("add", "-A")
            made.git("commit", "-q", "--allow-empty", "-m", str(number), day=f"2020-{day // 28 + 1:02}-{day % 28 + 1:02}")
    return made


@pytest.mark.parametrize("seed", range(12))
def test_a_history_made_by_chance_is_the_same_at_every_commit(tmp_path: Path, seed: int) -> None:
    made = by_chance(tmp_path / "Vault", seed)
    past, box = carried(made, tmp_path / "box")
    assert tree(box) == tree(made)
    assert sorted(line.rsplit("|", 1)[1] for line in commits(box)) == sorted(line.rsplit("|", 1)[1] for line in commits(made))
    for name, here in git.which(box.at):
        assert tree(made, name) == tree(box, here)
    now = tree(made)
    for path, one in past.notes.items():
        assert one.versions and any(version.text == now[path] for version in one.versions), path
