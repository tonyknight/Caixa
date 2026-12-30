"""Following a vault that is a Git repository (Istanbul/Obsidian, D16 to D18, D12, R7, R9; Rules, sections 10 and 11)."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Iterator, Optional

import pytest
from fixtures import family
from note_box import GIT, bring, commits, files, in_box, its_notes, notes, rows, tree, with_dates
from note_vaults import NOTES, Repository, by_chance, folder, repository, write

from caixa.box import Box
from caixa.collectors.inputs import InputError
from caixa.collectors.obsidian import Obsidian
from caixa.obsidian import files as files_
from caixa.obsidian import git, importing, store
from caixa.service import Service


@pytest.fixture
def box(tmp_path: Path) -> Box:
    return Box.create(tmp_path / "box", "Maria's box")


@pytest.fixture
def made(tmp_path: Path) -> Repository:
    return repository(tmp_path / "from" / "My Vault")


def ids(box: Box) -> dict[str, str]:
    return {path: one["id"] for path, one in notes(box).items()}


def is_like(box: Box, made: Repository, name: str = "My Vault") -> None:
    """The box has what the last commit has: notes, history, database, reader."""
    here = in_box(box, name)
    assert its_notes(box, name) == made.notes()
    assert tree(here) == tree(made) and sorted(commits(here)) == sorted(commits(made))
    assert here.git("status", "--porcelain") == ""
    assert set(notes(box)) == set(made.notes())
    assert {one["gone"] for one in notes(box).values()} <= {None}
    empty = [at for at, folders, inside in os.walk(here.at) if not folders and not inside and GIT not in f"{at}/"]
    assert empty == []


# --- what the box follows ---


def test_new_commits_come_in(box: Box, made: Repository) -> None:
    bring(box, made.at)
    before, was = ids(box), with_dates(made.at)
    assert with_dates(made.at) == was
    made.commit("2021-01-01", "More", {"New.md": "[[Boat]]", "Three laws.md": "Other laws.\n"})
    done = bring(box, made.at)
    assert (done.inserted, done.updated, done.unchanged, done.warnings) == (1, 1, len(NOTES) - 1, [])
    is_like(box, made)
    assert {path: one for path, one in ids(box).items() if path != "New.md"} == before
    laws = notes(box)["Three laws.md"]
    assert laws["when"][:4] == "2019" and laws["changed"][:4] == "2021" and laws["versions"] == 2


def test_a_renamed_note_and_a_reorganized_folder_stay_the_same_notes(box: Box, made: Repository) -> None:
    bring(box, made.at)
    before = ids(box)
    made.git("mv", "Projects", "Boats")
    made.git("mv", "Journal", "Boats/Diary")
    made.git("mv", "Letter.md", "Letters.md")
    made.commit("2021-01-01", "Reorganized", {"Letters.md": NOTES["Letter.md"] + "\nPS.\n"})
    said = Obsidian().preview(made.at, {}, box).about
    assert "The box has it already, as My Vault. 5 moved." in said
    done = bring(box, made.at)
    is_like(box, made)
    now = ids(box)
    assert done.inserted == 0 and set(now.values()) == set(before.values())
    assert now["Boats/Boat.md"] == before["Projects/Boat.md"] and now["Letters.md"] == before["Letter.md"]
    assert now["Boats/Diary/2020-08-21.md"] == before["Journal/2020-08-21.md"]
    assert not (in_box(box).at / "Projects").exists() and not (in_box(box).at / "Journal").exists()


def test_a_note_that_is_removed_leaves_the_box(box: Box, made: Repository) -> None:
    bring(box, made.at)
    gone = ids(box)["Letter.md"]
    made.commit("2021-01-01", "Out", {"Letter.md": None, "Old/Projects/Boat.md": None, "People/Ana Cruz.md": None})
    sentence = "3 notes leave the box, as the repository does not have them: Letter.md, Old/Projects/Boat.md, People/Ana Cruz.md."
    assert sentence in Obsidian().preview(made.at, {}, box).about
    assert bring(box, made.at).warnings == [sentence]
    is_like(box, made)
    assert rows(box, f"SELECT * FROM items WHERE id = '{gone}'") == [] and not (in_box(box).at / "Old").exists()
    assert rows(box, f"SELECT operation FROM change_log WHERE item_id = '{gone}' ORDER BY change DESC LIMIT 1") == [("delete",)]
    reader = "".join(p.read_text() for p in (box.root / "Obsidian/.reader/data").rglob("*.js"))
    assert "Three laws" in reader and '"Letter"' not in reader.replace("\\", "")
    assert "Letter" in in_box(box).git("log", "--format=", "--name-only")  # (as in Git, its earlier versions are there)


def test_two_notes_that_change_names(box: Box, made: Repository) -> None:
    long = {name: "".join(f"{name} line {number}\n" for number in range(20)) for name in ("a", "b")}
    made.commit("2021-01-01", "Two", {"a.md": long["a"], "b.md": long["b"]})
    bring(box, made.at)
    before = ids(box)
    made.git("mv", "a.md", "c.md")
    made.commit("2021-01-02", "One")
    made.git("mv", "b.md", "a.md")
    made.commit("2021-01-03", "Two")
    made.git("mv", "c.md", "b.md")
    made.commit("2021-01-04", "Three")
    made.commit("2021-01-05", "Four", {"c.md": "new"})
    bring(box, made.at)
    is_like(box, made)
    now = ids(box)
    assert (now["a.md"], now["b.md"]) == (before["b.md"], before["a.md"]) and now["c.md"] not in before.values()


def test_a_new_note_where_one_was_that_moved_and_then_went(box: Box, tmp_path: Path) -> None:
    made = Repository.new(tmp_path / "from" / "My Vault")
    made.commit("2021-01-01", "One", {"a.md": "Long enough.\n" * 9})
    bring(box, made.at)
    made.git("mv", "a.md", "b.md")
    made.commit("2021-01-02", "Moved")
    bring(box, made.at)
    before = ids(box)["b.md"]
    made.commit("2021-01-03", "Gone", {"b.md": None})
    made.commit("2021-01-04", "Another", {"a.md": "Something else"})
    assert (bring(box, made.at).inserted, ids(box)["a.md"] != before) == (1, True)
    is_like(box, made)


def test_a_branch_that_is_merged_and_another_that_is_checked_out(box: Box, made: Repository) -> None:
    bring(box, made.at)
    before = ids(box)
    made.git("switch", "-q", "-c", "side")
    made.commit("2021-01-01", "On the side", {"Side.md": "x"})
    bring(box, made.at)
    is_like(box, made)
    assert in_box(box).git("branch", "--format=%(refname:short)") == "side"
    made.git("switch", "-q", "main")
    made.commit("2021-01-02", "On main", {"Main.md": "x", "Letter.md": None})
    bring(box, made.at)
    is_like(box, made)
    made.git("merge", "-q", "--no-edit", "side", day="2021-01-03")
    bring(box, made.at)
    is_like(box, made)
    assert ids(box)["Three laws.md"] == before["Three laws.md"] and {"Side.md", "Main.md"} <= set(ids(box))
    assert rows(box, "SELECT branch FROM note_vaults") == [("main",)]


def test_a_commit_that_touches_no_note_changes_nothing(box: Box, made: Repository) -> None:
    bring(box, made.at)
    head = in_box(box).head()
    made.commit("2021-01-01", "Only a picture", {"Files/other.jpg": "x"})
    done = bring(box, made.at)
    assert done.unchanged == len(NOTES) and in_box(box).head() == head
    is_like(box, made)


def test_every_note_can_leave(box: Box, tmp_path: Path) -> None:
    made = Repository.new(tmp_path / "from" / "My Vault")
    made.commit("2021-01-01", "One", {"a.md": "a", "b/c.md": "c", "d.txt": "d"})
    bring(box, made.at)
    made.commit("2021-01-02", "None", {"a.md": None, "b/c.md": None})
    assert "2 notes leave the box" in bring(box, made.at).warnings[0]
    is_like(box, made)
    made.commit("2021-01-03", "Again", {"a.md": "a"})
    assert bring(box, made.at).inserted == 1
    is_like(box, made)


@pytest.mark.parametrize("seed", range(6))
def test_any_history_is_followed_step_by_step(tmp_path: Path, seed: int) -> None:
    made = by_chance(tmp_path / "from" / "My Vault", 100 + seed)
    box = Box.create(tmp_path / "box", "Maria's box")
    all_ = made.git("log", "--format=%H", "--topo-order", "--reverse").splitlines()
    for commit in [*all_[4::6], all_[-1], all_[len(all_) // 2], all_[-1]]:  # (once back, too)
        made.git("checkout", "-q", "-f", commit)
        if not made.notes() and not rows(box, "SELECT * FROM note_vaults"):
            continue
        before = ids(box)
        bring(box, made.at)
        is_like(box, made)
        assert len(set(ids(box).values())) == len(made.notes())
        assert all(now == before[path] for path, now in ids(box).items() if path in before and now in before.values() and path == next(
            old for old, one in before.items() if one == now))  # fmt: skip
    fresh = Box.create(tmp_path / "fresh", "Maria's box")
    bring(fresh, made.at)
    assert shown(box) == shown(fresh)


def shown(box: Box) -> dict[str, bytes]:
    """The reader, but for when the vault was brought up to date."""
    return {path: data for path, data in files(box.root / "Obsidian/.reader").items() if not path.endswith("vaults.js")}


# --- a history that was written anew ---


def test_what_was_taken_out_of_the_history_is_nowhere_in_the_box(box: Box, made: Repository) -> None:
    bring(box, made.at)
    before = ids(box)
    assert has(box, b"The number of the safe")
    made.git("switch", "-q", "--orphan", "anew")
    made.git("restore", "--source", "main", ".")
    made.git("mv", "-k", "Letter.md", "Letter.md")
    made.commit("2022-01-01", "All, without the past")
    made.git("branch", "-q", "-D", "main")
    made.git("branch", "-q", "-m", "main")
    bring(box, made.at)
    is_like(box, made)
    assert ids(box) == before and len(commits(in_box(box))) == 1
    assert not has(box, b"The number of the safe")


def has(box: Box, text: bytes) -> bool:
    """Whether a text is anywhere in the box's folder of the vaults: in a file, or in an object of a repository."""
    there = in_box(box)
    names = [line.split()[0] for line in there.git("cat-file", "--batch-all-objects", "--batch-check").splitlines()]
    all_ = subprocess.run(
        ["git", "-C", str(there.at), "cat-file", "--batch"], input="\n".join(names).encode(), capture_output=True
    ).stdout
    return text in all_ or any(text in data for data in files(box.root / "Obsidian").values())


def test_with_a_new_history_a_note_is_known_by_its_text_and_by_its_names(box: Box, tmp_path: Path) -> None:
    long = "".join(f"Line {number} of the boat.\n" for number in range(20))
    made = Repository.new(tmp_path / "from" / "My Vault")
    made.commit("2020-01-01", "One", {"Boat.md": long, "Lake.md": "Lake", "Secret.md": "secret"})
    bring(box, made.at)
    before = ids(box)
    shutil.rmtree(made.at)
    made = Repository.new(tmp_path / "from" / "My Vault")
    made.commit("2020-01-01", "One", {"Boat.md": long, "Lake.md": "Lake"})
    made.git("mv", "Boat.md", "Ship.md")
    made.git("mv", "Lake.md", "Sea.md")
    made.commit("2020-01-02", "Other names", {"Ship.md": long + "More.\n"})
    bring(box, made.at)
    is_like(box, made)
    assert ids(box) == {"Ship.md": before["Boat.md"], "Sea.md": before["Lake.md"]}


# --- a vault that has become a repository, or is none any more ---


def test_a_vault_that_becomes_a_repository(box: Box, tmp_path: Path) -> None:
    vault = folder(tmp_path / "from" / "My Vault")
    bring(box, vault)
    (vault / "Letter.md").unlink()
    bring(box, vault)
    before = ids(box)
    assert notes(box)["Letter.md"]["gone"]
    made = Repository(vault)
    made.git("init", "-q", "-b", "main")
    write(vault, {".gitignore": "Journal/\n"})
    made.commit("2021-01-01", "The first")
    said = Obsidian().preview(vault, {}, box).about
    assert (
        "4 notes leave the box, as the repository does not have them: Journal/2020-08-21.md, Journal/2020-08-22.md, "
        "Journal/2020-08-23 Dinner.md, Letter.md." in said
    )
    bring(box, vault)
    is_like(box, made)
    assert all(ids(box)[path] == before[path] for path in ids(box)) and rows(box, "SELECT kind FROM note_vaults") == [
        ("repository",)
    ]


def test_a_vault_that_is_a_repository_no_more(box: Box, made: Repository) -> None:
    bring(box, made.at)
    was, there = notes(box), files(in_box(box).at / ".git")
    shutil.rmtree(made.at / ".git")
    (made.at / "Letter.md").unlink()
    write(made.at, {"New.md": "x"})
    said = Obsidian().preview(made.at, {}, box).about
    assert "It was a repository the last time, and is none now. The history that the box has stays as it is." in said
    bring(box, made.at)
    now = notes(box)
    assert now["Letter.md"]["gone"] and now["New.md"]["by"] == "file"
    assert now["Three laws.md"] == was["Three laws.md"]
    assert files(in_box(box).at / ".git") == there and rows(box, "SELECT kind, box_commit FROM note_vaults") == [
        ("folder", in_box(box).head())
    ]


# --- what somebody did in the box ---


def test_what_somebody_wrote_in_the_box_is_kept_beside(box: Box, made: Repository) -> None:
    bring(box, made.at)
    here = in_box(box).at
    write(here, {"Letter.md": "Mine.\n", "Three laws.md": "Mine too.\n", "People/Mine.md": "Only here.\n", "Boat.pdf": "x"})
    made.commit("2021-01-01", "Out", {"Letter.md": None, "People/Ana Cruz.md": None})
    done = bring(box, made.at)
    assert its_notes(box) == {
        **made.notes(),
        "Letter (changed in the box).md": b"Mine.\n",
        "Three laws (changed in the box).md": b"Mine too.\n",
        "People/Mine.md": b"Only here.\n",
        "Boat.pdf": b"x",
    }
    assert any(line.startswith("2 notes were changed in the box.") for line in done.warnings)
    again = bring(box, made.at)
    assert again.warnings == [] and (here / "Letter (changed in the box).md").exists()


def test_what_somebody_committed_in_the_box_is_kept(box: Box, made: Repository) -> None:
    bring(box, made.at)
    here = in_box(box)
    here.commit("2021-01-01", "Mine", {"Mine.md": "Only here.\n"})
    mine = here.head()
    made.commit("2021-01-02", "Theirs", {"New.md": "x"})
    done = bring(box, made.at)
    assert done.warnings == [
        "Somebody has worked in the box's own repository of My Vault. It has the vault's history again, and what was there is in "
        ".git (changed in the box), beside it."
    ]
    assert commits(in_box(box)) == commits(made) and its_notes(box).pop("Mine.md") == b"Only here.\n"
    kept = here.at / ".git (changed in the box)"
    assert (
        subprocess.run(["git", f"--git-dir={kept}", "log", "-1", "--format=%H %s"], capture_output=True, text=True).stdout
        == f"{mine} Mine\n"
    )
    assert bring(box, made.at).warnings == []


def test_a_branch_or_a_missing_repository_in_the_box_is_put_right(box: Box, made: Repository) -> None:
    bring(box, made.at)
    in_box(box).git("switch", "-q", "-c", "mine")
    bring(box, made.at)
    assert (
        in_box(box).git("branch", "--format=%(refname:short)") == "main"
        and not (in_box(box).at / ".git (changed in the box)").exists()
    )
    shutil.rmtree(in_box(box).at / ".git")
    (in_box(box).at / "Three laws.md").unlink()
    bring(box, made.at)
    is_like(box, made)


# --- nothing new ---


def test_with_nothing_new_nothing_is_read_or_drawn(
    box: Box, tmp_path: Path, made: Repository, monkeypatch: pytest.MonkeyPatch
) -> None:
    plain = folder(tmp_path / "from" / "Plain")
    for vault, name in ((made.at, "My Vault"), (plain, "Plain")):
        bring(box, vault)
        before, logged = files(box.root / "Obsidian"), rows(box, "SELECT COUNT(*) FROM change_log")
        updated = rows(box, "SELECT name, updated_at FROM note_vaults ORDER BY name")

        def no(*_said: Any, **_more: Any) -> None:
            raise AssertionError("It was read again.")

        with monkeypatch.context() as patch:
            patch.setattr(importing, "take_all", no)
            patch.setattr(importing, "draw", no)
            done = bring(box, vault)
            assert (done.unchanged, done.pages, done.inserted, done.updated, done.warnings) == (len(NOTES), len(NOTES), 0, 0, [])
            now = files(box.root / "Obsidian")
            assert {path for path in now if now[path] != before.get(path)} <= {".reader/data/vaults.js"} and set(now) == set(
                before
            )
            assert rows(box, "SELECT COUNT(*) FROM change_log") == logged
            assert dict(rows(box, "SELECT name, updated_at FROM note_vaults"))[name] > dict(updated)[name]
        assert rows(box, "SELECT unchanged FROM imports ORDER BY id DESC LIMIT 1") == [(len(NOTES),)]


@pytest.mark.parametrize(
    "what", ["a note", "a note in the box", "the settings", "the reader", "a branch", "a commit", "how Caixa draws"]
)
def test_the_short_way_is_taken_only_when_nothing_is_new(
    box: Box, made: Repository, monkeypatch: pytest.MonkeyPatch, what: str
) -> None:
    bring(box, made.at)
    if what == "a note":
        made.commit("2021-01-01", "One", {"New.md": "x"})
    elif what == "a note in the box":
        (in_box(box).at / "Letter.md").unlink()
    elif what == "the settings":
        write(made.at, {".obsidian/app.json": '{"strictLineBreaks": true}'})
    elif what == "the reader":
        (box.root / "Obsidian/.reader/data/v1/index.js").unlink()
    elif what == "a branch":
        made.git("switch", "-q", "-c", "other")
    elif what == "a commit":
        made.git("commit", "-q", "--amend", "-m", "Another message", day="2021-01-01")
    else:
        monkeypatch.setattr(importing.reader, "made_by", lambda: "another version")
    drawn = []
    real = importing.draw
    monkeypatch.setattr(importing, "draw", lambda *said: (drawn.append(1), real(*said))[1])
    bring(box, made.at)
    assert drawn == [1]
    is_like(box, made)


def test_what_is_not_committed_is_said_although_nothing_is_new(box: Box, made: Repository) -> None:
    bring(box, made.at)
    write(made.at, {"Letter.md": "Not committed"})
    done = bring(box, made.at)
    assert done.unchanged == len(NOTES) and done.warnings[0].startswith("1 note has changes that are not committed: Letter.md.")


# --- stopped, and undone ---


class Stop(BaseException):
    pass


def test_stopped_at_any_step_and_run_again_it_ends_the_same(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(files_, "TOGETHER", 1)
    made = Repository.new(tmp_path / "from" / "My Vault")
    long = "".join(f"Line {number} of the boat.\n" for number in range(20))
    first = made.commit("2020-01-01", "One", {"Boat.md": long, "Lake/One.md": "1", "Lake/Two.md": "2", "Out.md": "out"})
    made.git("mv", "Lake", "Sea")
    second = made.commit("2020-01-02", "Two", {"Out.md": None, "New.md": "[[One]]", "Boat.md": long + "More."})

    def run(box: Box, at: Optional[int]) -> bool:
        count = 0

        def step(*_said: Any) -> None:
            nonlocal count
            count += 1
            if at is not None and count > at:
                raise Stop

        steps = [
            (importing, "draw"),
            (importing, "draw_page"),
            (store, "save"),
            (git, "carry_over"),
            (importing, "_put_in_place"),
        ]
        with monkeypatch.context() as patch:
            for where, name in steps:

                def around(*said: Any, real: Any = getattr(where, name), **more: Any) -> Any:
                    step()
                    done = real(*said, **more)
                    step()
                    return done

                patch.setattr(where, name, around)
            try:
                Obsidian().run(box, made.at, {"workers": 1}, step)
            except Stop:
                return True
        return False

    at = 0
    while True:
        box = Box.create(tmp_path / f"box {at}", "Maria's box")
        made.git("checkout", "-q", first)
        stopped = run(box, at)
        run(box, None)
        is_like(box, made)
        before = ids(box)
        made.git("checkout", "-q", second)
        stopped = run(box, at) or stopped
        done = Obsidian().run(box, made.at, {"workers": 1}, lambda _step: None)
        is_like(box, made)
        assert not [line for line in done.warnings if "in the box" in line], at
        assert ids(box)["Sea/One.md"] == before["Lake/One.md"] and not list(in_box(box).at.glob(".git (*")), at
        assert not (box.root / "Obsidian/.reader/part").exists()
        if not stopped:
            break
        at += 1
    assert at > 15


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    one = Service(roots=[tmp_path])
    one.box_create(str(tmp_path / "Box"), name="Maria's box", owner=family.OWNER.name)
    yield one
    one.close()


def test_undoing_an_update_puts_back_the_repository_too(service: Service, made: Repository) -> None:
    box = service._require_box()

    def run(job: dict[str, Any]) -> None:
        done = service.wait(job["id"], 120)
        assert done["status"] == "done", done["error"]

    def all_() -> tuple[Any, ...]:
        there = {path: one for path, one in with_dates(box.root / "Obsidian/My Vault").items() if path != ".git/index"}
        return there, shown(box), notes(box), rows(box, "SELECT * FROM note_vaults")

    run(service.import_start("obsidian", str(made.at)))
    before = all_()
    made.git("mv", "Projects", "Boats")
    made.commit("2021-01-01", "Out", {"Letter.md": None, "New.md": "x"})
    run(service.import_start("obsidian", str(made.at)))
    is_like(box, made)
    run(service.import_undo())
    assert all_() == before and in_box(box).git("fsck", "--strict") == "" and in_box(box).git("status", "--porcelain") == ""
    run(service.import_undo())
    assert not (box.root / "Obsidian").exists()


def test_a_reset_takes_the_repository_out_unless_somebody_worked_in_it(service: Service, made: Repository) -> None:
    box = service._require_box()
    for mine in (False, True):
        assert service.wait(service.import_start("obsidian", str(made.at))["id"], 120)["status"] == "done"
        if mine:
            in_box(box).commit("2021-01-01", "Mine", {"Mine.md": "Only here.\n"})
        left = service.box_reset()["left"]
        assert (box.root / "Obsidian").exists() is mine
        assert left == (["Obsidian/My Vault/.git", "Obsidian/My Vault/Mine.md"] if mine else [])


def test_another_vault_with_a_history_is_not_touched(box: Box, made: Repository, tmp_path: Path) -> None:
    other = repository(tmp_path / "from" / "Other")
    bring(box, made.at)
    bring(box, other.at)
    before = files(box.root / "Obsidian/Other")
    made.commit("2021-01-01", "Out", {"Letter.md": None})
    bring(box, made.at)
    assert files(box.root / "Obsidian/Other") == before
    with pytest.raises(InputError):
        bring(box, tmp_path / "nowhere")
