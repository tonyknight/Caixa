"""`Audio/` in a box: where it is, what the box's README says of it, and what of it nobody is given
(Phase1-QaudioIntegration, D1, D20, R1)."""

from __future__ import annotations

from pathlib import Path

import pytest

from caixa import audio, photos, undo
from caixa.box import Box
from caixa.reset import reset_box
from caixa.service import Service, ServiceError


@pytest.fixture
def box(tmp_path: Path) -> Box:
    return Box.create(tmp_path / "box", "Our Family")


def make_vault(folder: Path) -> Path:
    """As much of one as tells that it is one."""
    (folder / ".qaudio" / "data").mkdir(parents=True)
    (folder / ".qaudio" / "vault.yaml").write_text("app: qaudio\n", encoding="utf-8")
    return folder


def test_a_new_box_says_what_the_folder_is(box: Box) -> None:
    said = (box.root / "README.md").read_text(encoding="utf-8")
    assert said.count("- `Audio/`") == 1 == said.count("- `Photos/`") and "Audio/index.html" in said
    assert audio.root(box) == box.root / "Audio" and not audio.root(box).exists()
    assert not audio.there(box) and audio.vaults(box) == []


def test_a_box_from_before_is_told_of_it_once(box: Box) -> None:
    readme = box.root / "README.md"
    now = readme.read_text(encoding="utf-8")
    for first, second in ((photos, audio), (audio, photos)):
        readme.write_text(
            now.replace(photos.README, "").replace(audio.README, ""), encoding="utf-8"
        )
        for part in (first, second, first):
            part.tell_readme(box)
        assert readme.read_text(encoding="utf-8") == now
    audio.untell_readme(box)
    assert readme.read_text(encoding="utf-8") == now.replace(audio.README, "")
    readme.write_text("My own words.\n", encoding="utf-8")
    audio.tell_readme(box)
    assert readme.read_text(encoding="utf-8") == "My own words.\n"


def test_the_vaults_of_a_box_are_found_by_name(box: Box) -> None:
    for name in ("Radio", "old tapes", "Music"):
        make_vault(audio.root(box) / name)
    (audio.root(box) / "Notes").mkdir()
    assert [one.name for one in audio.vaults(box)] == [
        "Music",
        "old tapes",
        "Radio",
    ] and audio.there(box)


def test_no_other_undo_and_no_reset_touches_it(box: Box) -> None:
    song = make_vault(audio.root(box) / "Music") / "Salt.mp3"
    song.write_bytes(b"a song")
    assert not [one for one in undo.visible_files(box) if one.startswith("Audio/")]
    assert not reset_box(box).left
    assert song.is_file() and audio.there(box)


def test_what_is_qaudios_own_is_given_to_nobody(box: Box) -> None:
    music = make_vault(audio.root(box) / "Music")
    given = [
        "Salt.mp3",
        ".qaudio/page/app/page.css",
        ".qaudio/covers/ab.jpg",
        ".qaudio/playable/ab.flac",
    ]
    private = [
        ".qaudio/vault.yaml",
        ".qaudio/data/qaudio.db",
        ".qaudio/listening.json",
        ".qaudio/logs/a.csv",
    ]
    for name in (
        *given,
        *private,
        "../.qaudio/library.js",
        "../.qaudio/page/app/page.css",
        "../.qaudio/other.txt",
    ):
        (music / name).parent.mkdir(parents=True, exist_ok=True)
        (music / name).write_text("x", encoding="utf-8")
    service = Service(box=box.root)
    for name in (
        *(f"Music/{one}" for one in given),
        ".qaudio/library.js",
        ".qaudio/page/app/page.css",
    ):
        assert service.resolve_box_file(f"Audio/{name}")["size"] == 1
    for name in (
        *(f"Music/{one}" for one in private),
        "music/.QAUDIO/data/qaudio.db",
        ".qaudio/other.txt",
    ):
        with pytest.raises(ServiceError):
            service.resolve_box_file(f"Audio/{name}")
    service.close()
