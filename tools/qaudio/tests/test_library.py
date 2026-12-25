"""Several vaults in one folder, and the page above them."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from qaudio import index, library, pages
from qaudio.cli import main
from qaudio.errors import QaudioError
from qaudio.vault import Vault


def make(root: Path, purpose: str = "music") -> Path:
    with Vault.create(root, purpose) as vault:
        index.write(vault)
    return root


def again(root: Path) -> None:
    with Vault.open(root) as vault:
        index.write(vault)


def said(folder: Path) -> dict[str, Any]:
    text = (folder / ".qaudio" / "library.js").read_text("utf-8")
    found: dict[str, Any] = json.loads(text[len("qaudio.take(") : -len(");\n")])
    return found


def test_two_vaults_have_a_page_above_them(tmp_path: Path) -> None:
    around = tmp_path / "Audio"
    music = make(around / "Music")
    assert sorted(one.name for one in around.iterdir()) == ["Music"]  # (one alone needs none)
    make(around / "Old radio", "spoken")
    assert said(around)["vaults"] == ["Music", "Old radio"]
    assert said(around)["title"] == "Audio"
    page = (around / "index.html").read_text("utf-8")
    assert "<title>Audio</title>" in page and "Music" in page and "{{" not in page
    app, own = around / ".qaudio" / "page" / "app", music / ".qaudio" / "page" / "app"
    assert sorted(one.name for one in app.iterdir()) == sorted(one.name for one in own.iterdir())
    assert pages.page(around) == around / "index.html"
    assert pages.page(music) == music / "index.html"  # each opens by itself


def test_it_follows_what_is_there(tmp_path: Path) -> None:
    for name in ("Music", "Radio", "Talks"):
        make(tmp_path / name)
    assert said(tmp_path)["vaults"] == ["Music", "Radio", "Talks"]
    shutil.move(str(tmp_path / "Radio"), tmp_path.parent / f"{tmp_path.name} Radio")
    shutil.move(str(tmp_path / "Talks"), tmp_path / "Lectures")
    again(tmp_path / "Music")
    assert said(tmp_path)["vaults"] == ["Lectures", "Music"]


def test_what_is_not_qaudio_s_stays(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "index.html").write_text("my own page")
    make(tmp_path / "Music")
    make(tmp_path / "Radio")
    assert (tmp_path / "index.html").read_text() == "my own page"
    assert pages.page(tmp_path) == tmp_path / "qaudio.html"

    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    make(tmp_path / "home" / "Music")
    make(tmp_path / "home" / "Radio")
    assert sorted(one.name for one in (tmp_path / "home").iterdir()) == ["Music", "Radio"]

    kept = tmp_path / "kept"
    (kept / "Music Library.musiclibrary").mkdir(parents=True)
    make(kept / "Music")
    make(kept / "Radio")
    assert not (kept / "index.html").exists()


def test_a_folder_that_cannot_be_written_stops_nothing(tmp_path: Path) -> None:
    (tmp_path / ".qaudio").write_text("a file, where a folder would have to be")
    make(tmp_path / "Music")
    make(tmp_path / "Radio")
    assert pages.page(tmp_path / "Radio")


def test_a_library_is_no_vault_itself(tmp_path: Path) -> None:
    make(tmp_path / "Music")
    with pytest.raises(QaudioError, match="has a vault in it already: Music"):
        Vault.create(tmp_path)
    make(tmp_path / "Radio")
    with pytest.raises(QaudioError, match="has vaults in it already: Music and Radio"):
        Vault.create(tmp_path, in_place=True)


def test_the_command_says_where_it_is(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    make(tmp_path / "Audio" / "Music")
    make(tmp_path / "Audio" / "Radio", "spoken")
    (tmp_path / "Library.xml").write_text("<plist><dict><key>Tracks</key><dict/></dict></plist>")
    main(["history", str(tmp_path / "Library.xml"), "--to", str(tmp_path / "Audio" / "Music")])
    told = capsys.readouterr().out
    assert f"The page: {tmp_path / 'Audio' / 'Music' / 'index.html'}" in told
    assert f"All vaults together: {tmp_path / 'Audio' / 'index.html'}" in told


def test_the_library_of_a_vault(tmp_path: Path) -> None:
    make(tmp_path / "Music")
    assert library.library_of(tmp_path / "Music") is None
    make(tmp_path / "Radio")
    assert library.library_of(tmp_path / "Music") == tmp_path
    assert library.vaults(tmp_path) == [tmp_path / "Music", tmp_path / "Radio"]
