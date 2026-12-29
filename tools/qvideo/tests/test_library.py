"""Several vaults in one folder, and the page above them."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from qvideo import index, library, pages
from qvideo.cli import main
from qvideo.errors import QvideoError
from qvideo.vault import Vault


def make(root: Path, purpose: str = "entertainment") -> Path:
    with Vault.create(root, purpose) as vault:
        index.write(vault)
    return root


def again(root: Path) -> None:
    with Vault.open(root) as vault:
        index.write(vault)


def said(folder: Path) -> dict[str, Any]:
    text = (folder / ".qvideo" / "library.js").read_text("utf-8")
    found: dict[str, Any] = json.loads(text[len("qvideo.take(") : -len(");\n")])
    return found


def test_two_vaults_have_a_page_above_them(tmp_path: Path) -> None:
    around = tmp_path / "Video"
    music = make(around / "Music")
    assert sorted(one.name for one in around.iterdir()) == ["Music"]  # (one alone needs none)
    make(around / "Home Videos", "home")
    assert said(around)["vaults"] == ["Home Videos", "Music"]
    assert said(around)["title"] == "Video"
    page = (around / "index.html").read_text("utf-8")
    assert "<title>Video</title>" in page and "Music" in page and "{{" not in page
    app, own = around / ".qvideo" / "page" / "app", music / ".qvideo" / "page" / "app"
    assert sorted(one.name for one in app.iterdir()) == sorted(one.name for one in own.iterdir())
    assert pages.page(around) == around / "index.html"
    assert pages.page(music) == music / "index.html"  # each opens by itself


def test_it_follows_what_is_there(tmp_path: Path) -> None:
    for name in ("Music", "Clips", "Talks"):
        make(tmp_path / name)
    assert said(tmp_path)["vaults"] == ["Clips", "Music", "Talks"]
    shutil.move(str(tmp_path / "Clips"), tmp_path.parent / f"{tmp_path.name} Clips")
    shutil.move(str(tmp_path / "Talks"), tmp_path / "Lectures")
    again(tmp_path / "Music")
    assert said(tmp_path)["vaults"] == ["Lectures", "Music"]


def test_what_is_not_qvideo_s_stays(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "index.html").write_text("my own page")
    make(tmp_path / "Music")
    make(tmp_path / "Clips")
    assert (tmp_path / "index.html").read_text() == "my own page"
    assert pages.page(tmp_path) == tmp_path / "qvideo.html"

    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    make(tmp_path / "home" / "Music")
    make(tmp_path / "home" / "Clips")
    assert sorted(one.name for one in (tmp_path / "home").iterdir()) == ["Clips", "Music"]

    kept = tmp_path / "kept"
    (kept / "Films.tvlibrary").mkdir(parents=True)
    make(kept / "Music")
    make(kept / "Clips")
    assert not (kept / "index.html").exists()


def test_a_folder_that_cannot_be_written_stops_nothing(tmp_path: Path) -> None:
    (tmp_path / ".qvideo").write_text("a file, where a folder would have to be")
    make(tmp_path / "Music")
    make(tmp_path / "Clips")
    assert pages.page(tmp_path / "Clips")


def test_a_library_is_no_vault_itself(tmp_path: Path) -> None:
    make(tmp_path / "Music")
    with pytest.raises(QvideoError, match="has a vault in it already: Music"):
        Vault.create(tmp_path)
    make(tmp_path / "Clips")
    with pytest.raises(QvideoError, match="has vaults in it already: Clips and Music"):
        Vault.create(tmp_path, in_place=True)


def test_the_command_says_where_it_is(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    make(tmp_path / "Video" / "Music")
    make(tmp_path / "Video" / "Clips", "home")
    main(["scan", str(tmp_path / "Video" / "Music")])
    told = capsys.readouterr().out
    assert f"The page: {tmp_path / 'Video' / 'Music' / 'index.html'}" in told
    assert f"All vaults together: {tmp_path / 'Video' / 'index.html'}" in told


def test_the_library_of_a_vault(tmp_path: Path) -> None:
    make(tmp_path / "Music")
    assert library.library_of(tmp_path / "Music") is None
    make(tmp_path / "Clips")
    assert library.library_of(tmp_path / "Music") == tmp_path
    assert library.vaults(tmp_path) == [tmp_path / "Clips", tmp_path / "Music"]
