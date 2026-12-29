"""A video of the vault opens in the computer's own player, and nothing else does."""

from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

import pytest
from made_up_video_client import change
from made_up_video_client import serving
from video_lists import made  # noqa: F401  (a fixture)
from video_family import Family

from qvideo import film, opening
from qvideo.changes import Keeper
from qvideo.vault import Vault


@pytest.fixture
def root(tmp_path: Path, made: dict[str, Path]) -> Path:  # noqa: F811
    return shutil.copytree(made["entertainment"], tmp_path / "v")


@pytest.fixture
def opened(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """What was opened: nothing is, in a test."""
    all: list[Path] = []
    monkeypatch.setattr(opening, "start", lambda path: not all.append(path))  # type: ignore[func-returns-value]
    return all


def video(root: Path) -> tuple[str, Path]:
    with Vault.open(root, read_only=True) as vault:
        [(mark, path)] = vault.database.execute("SELECT film_sha256, file_path FROM cx_video WHERE cx_title = 'Only One'")  # fmt: skip
    return mark[:16], root / path


def ask(root: Path, mark: str, read_only: bool = False) -> tuple[int, str]:
    status, said = Keeper(root, read_only).do(json.dumps({"open": mark}).encode())
    return status, said.get("wrong", "")


def test_a_video_opens_also_read_only(root: Path, opened: list[Path]) -> None:
    mark, path = video(root)
    before = {one: one.stat().st_mtime_ns for one in root.rglob("*") if one.is_file()}
    assert ask(root, mark) == ask(root, mark, read_only=True) == (200, "")
    assert opened == [path, path]
    assert before == {one: one.stat().st_mtime_ns for one in root.rglob("*") if one.is_file()}


def test_nothing_else_does(root: Path, opened: list[Path], tmp_path: Path) -> None:
    mark, path = video(root)
    for wrong in ("0" * 16, path.name, str(path), "../x", mark[:8], ""):
        assert ask(root, wrong)[0] == (409 if wrong == "0" * 16 else 400), wrong
    outside = tmp_path / "outside.mp4"
    shutil.copy2(path, outside)
    path.unlink()
    assert ask(root, mark) == (409, "This video is not in the vault any more.")
    path.symlink_to(outside)
    assert ask(root, mark)[0] == 409
    path.unlink()
    path.write_text("#!/bin/sh\necho no video\n")  # (somebody put another file there)
    assert ask(root, mark)[0] == 409
    assert opened == []


def test_another_ending_is_not_opened(root: Path, opened: list[Path]) -> None:
    mark, path = video(root)
    path.rename(path.with_suffix(".sh"))
    with Vault.open(root) as vault, vault.database:
        vault.database.execute("UPDATE cx_video SET file_path = replace(file_path, '.mp4', '.sh')")
    assert ask(root, mark)[0] == 409 and opened == []


def test_only_the_page_itself_opens_one(root: Path, opened: list[Path]) -> None:
    mark, path = video(root)
    with serving(root, read_only=True) as client:
        assert change(client, {"open": mark}, Origin="http://example.com") == 403
        assert opened == []
        assert change(client, {"open": mark}) == 200
        assert change(client, {"stars": {}}) == 403
    assert opened == [path]


@pytest.mark.skipif(
    sys.platform in ("win32", "darwin"), reason="a made-up `xdg-open` stands for the player"
)
def test_the_player_is_told_the_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "bin").mkdir()
    player, told, path = tmp_path / "bin/xdg-open", tmp_path / "told", tmp_path / "-a b; c.mp4"
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    assert opening.start(path) is False  # there is none
    for text, right in ((f'#!/bin/sh\nprintf "%s|" "$@" > "{told}"\n', True), ("#!/bin/sh\nexit 3\n", False)):  # fmt: skip
        player.write_text(text)
        player.chmod(0o755)
        assert opening.start(path) is right
    assert told.read_text() == f"{path}|"
    monkeypatch.setattr(opening, "WAIT", 0.1)
    player.write_text(f"#!{sys.executable}\nimport time\ntime.sleep(1)\n")
    assert opening.start(path) is True  # it stays until the player is closed


def test_what_a_file_is_goes_by_its_content(family: Family, tmp_path: Path) -> None:
    said = {}
    for path in sorted(family.root.rglob("*")):
        if path.is_file() and path.suffix[1:].lower() in film.VIDEO:
            try:
                inside = film.look(path)
            except film.Unreadable:
                continue
            if inside:
                said[inside.container] = film.media(path)
    wanted = {
        "mp4": "video/mp4",
        "mov": "video/quicktime",
        "webm": "video/webm",
        "matroska": "video/x-matroska",
    }
    assert {one: said.get(one) for one in wanted} == wanted, said
    assert None not in said.values(), said
    for name, content in {"a.mp4": b"<script>alert(1)</script>" * 50, "b.mov": b"", "c.mkv": b"%PDF-1.4" + b" " * 9000, "d.ts": b"export const a = 1;"}.items():  # fmt: skip
        (tmp_path / name).write_bytes(content)
        assert film.media(tmp_path / name) is None, name
    os.link(next(family.root.rglob("*.mp4")), tmp_path / "e.txt")
    assert film.media(tmp_path / "e.txt") is None
