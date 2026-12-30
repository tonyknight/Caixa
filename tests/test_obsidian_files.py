"""Notes put into the box as files, without losing what somebody did there by hand (Istanbul/Obsidian, D6, D12)."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest
from note_vaults import write

from caixa.obsidian import files
from caixa.obsidian.files import Mirror


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def there(folder: Path) -> dict[str, str]:
    return {p.relative_to(folder).as_posix(): p.read_text() for p in sorted(folder.rglob("*")) if p.is_file()}


@pytest.fixture
def mirror(tmp_path: Path) -> Mirror:
    (tmp_path / "Vault").mkdir()
    return Mirror(tmp_path / "Vault", tmp_path / "part")


def put(
    mirror: Mirror, wanted: dict[str, str], ours: dict[str, str] | None = None, leaving: dict[str, str] | None = None
) -> files.Outcome:
    return mirror.make(
        {path: sha(text) for path, text in wanted.items()},
        lambda path: (wanted[path].encode(), 1_600_000_000.0),
        {path: {sha(text)} for path, text in (ours or {}).items()},
        {path: {sha(text)} for path, text in (leaving or {}).items()},
        workers=2,
    )


def test_files_come_with_their_date_and_are_written_once(mirror: Mirror) -> None:
    said = put(mirror, {"A.md": "a", "Deep/er/B.md": "b"})
    assert (sorted(said.written), said.kept, said.failed) == (["A.md", "Deep/er/B.md"], {}, {})
    assert there(mirror.folder) == {"A.md": "a", "Deep/er/B.md": "b"}
    assert (mirror.folder / "A.md").stat().st_mtime == 1_600_000_000
    assert put(mirror, {"A.md": "a", "Deep/er/B.md": "b"}).written == []
    assert not mirror.through.exists() or not list(mirror.through.iterdir())


def test_what_caixa_wrote_is_replaced_and_what_somebody_changed_is_kept_beside(mirror: Mirror) -> None:
    write(mirror.folder, {"A.md": "a", "B.md": "by hand", "C.md": "mine", "B (changed in the box).md": "an earlier one"})
    said = put(mirror, {"A.md": "a2", "B.md": "b2", "C.md": "c"}, ours={"A.md": "a", "B.md": "b"})
    assert said.kept == {"B.md": "B (changed in the box 2).md", "C.md": "C (changed in the box).md"}
    assert there(mirror.folder) == {
        "A.md": "a2", "B.md": "b2", "C.md": "c", "B (changed in the box).md": "an earlier one",
        "B (changed in the box 2).md": "by hand", "C (changed in the box).md": "mine",
    }  # fmt: skip


def test_what_leaves_takes_its_empty_folder_along(mirror: Mirror) -> None:
    write(
        mirror.folder, {"Old/Deep/A.md": "a", "Old/.DS_Store": "x", "Mixed/B.md": "b", "Mixed/mine.txt": "x", "C.md": "changed"}
    )
    said = put(mirror, {"New/A.md": "a"}, leaving={"Old/Deep/A.md": "a", "Mixed/B.md": "b", "C.md": "c", "Never/was.md": "x"})
    assert there(mirror.folder) == {"New/A.md": "a", "Mixed/mine.txt": "x", "C (changed in the box).md": "changed"}
    assert sorted(p.name for p in mirror.folder.iterdir()) == ["C (changed in the box).md", "Mixed", "New"]
    assert said.kept == {"C.md": "C (changed in the box).md"}


def test_only_the_capitals_of_a_name_change(mirror: Mirror) -> None:
    write(mirror.folder, {"projects/boat.md": "a"})
    put(mirror, {"Projects/Boat.md": "a"}, leaving={"projects/boat.md": "a"})
    assert there(mirror.folder) == {"Projects/Boat.md": "a"}


def test_a_folder_stands_where_a_note_is_to_be_and_the_other_way_round(mirror: Mirror) -> None:
    write(mirror.folder, {"A.md/inside.md": "x", "B.md": "b"})
    said = put(mirror, {"A.md": "a", "B.md/C.md": "c"}, leaving={"A.md/inside.md": "x", "B.md": "b"})
    assert there(mirror.folder) == {"A.md": "a", "B.md/C.md": "c"} and said.failed == {}


def test_a_link_in_the_box_is_not_followed(mirror: Mirror, tmp_path: Path) -> None:
    write(tmp_path / "elsewhere", {"A.md": "theirs", "folder/B.md": "theirs"})
    (mirror.folder / "A.md").symlink_to(tmp_path / "elsewhere" / "A.md")
    (mirror.folder / "folder").symlink_to(tmp_path / "elsewhere" / "folder")
    said = put(mirror, {"A.md": "a", "folder/B.md": "b"})
    assert there(tmp_path / "elsewhere") == {"A.md": "theirs", "folder/B.md": "theirs"}
    assert (mirror.folder / "A.md").read_text() == "a" and list(said.failed) == ["folder/B.md"]


def test_one_that_cannot_be_written_is_named_and_the_others_come(mirror: Mirror) -> None:
    long = "x" * 300 + ".md"
    said = put(mirror, {long: "a", "B.md": "b"})
    assert list(said.failed) == [long] and there(mirror.folder) == {"B.md": "b"}


def test_a_full_disk_ends_it(mirror: Mirror, monkeypatch: pytest.MonkeyPatch) -> None:
    def full(*_args: object) -> None:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(os, "replace", full)
    with pytest.raises(OSError, match="No space"):
        put(mirror, {"A.md": "a"})


def test_a_copy_that_is_not_the_same_is_named(mirror: Mirror, monkeypatch: pytest.MonkeyPatch) -> None:
    real = files.write_bytes
    monkeypatch.setattr(files, "write_bytes", lambda path, content, **how: real(path, content[:-1] + b"?", **how))
    assert "not the same" in put(mirror, {"A.md": "a"}).failed["A.md"]
