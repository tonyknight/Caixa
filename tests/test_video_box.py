"""`Video/` in a box: where it is, what the box's README says of it, and what of it nobody is given
(Istanbul/QVideo, D30, R20, R23)."""

from __future__ import annotations

from itertools import permutations
from pathlib import Path

import pytest

from caixa import audio, diagnostics, photos, requirements, undo, video
from caixa.box import Box
from caixa.reset import reset_box
from caixa.service import Service, ServiceError


@pytest.fixture
def box(tmp_path: Path) -> Box:
    return Box.create(tmp_path / "box", "Our Family")


def make_vault(folder: Path) -> Path:
    """As much of one as tells that it is one."""
    (folder / ".qvideo" / "data").mkdir(parents=True)
    (folder / ".qvideo" / "vault.yaml").write_text("app: qvideo\n", encoding="utf-8")
    return folder


def test_a_new_box_says_what_the_folder_is(box: Box) -> None:
    said = (box.root / "README.md").read_text(encoding="utf-8")
    assert said.count("- `Video/`") == 1 and "Video/index.html" in said
    assert said.index("- `Photos/`") < said.index("- `Audio/`") < said.index("- `Video/`")
    assert video.root(box) == box.root / "Video" and not video.root(box).exists()
    assert not video.there(box) and video.vaults(box) == []


def test_a_box_from_before_is_told_of_it_once(box: Box) -> None:
    readme = box.root / "README.md"
    now = readme.read_text(encoding="utf-8")
    parts = (photos, audio, video)
    before = now
    for part in parts:
        before = before.replace(part.README, "")
    for order in permutations(parts):  # whichever comes first
        readme.write_text(before, encoding="utf-8")
        for part in (*order, order[0]):
            part.tell_readme(box)
        assert readme.read_text(encoding="utf-8") == now
    video.untell_readme(box)
    assert readme.read_text(encoding="utf-8") == now.replace(video.README, "")
    readme.write_text("My own words.\n", encoding="utf-8")
    video.tell_readme(box)
    assert readme.read_text(encoding="utf-8") == "My own words.\n"


def test_the_vaults_of_a_box_are_found_by_name(box: Box) -> None:
    for name in ("Music Videos", "home videos"):
        make_vault(video.root(box) / name)
    (video.root(box) / "Notes").mkdir()
    (video.root(box) / "Songs" / ".qaudio").mkdir(parents=True)
    (video.root(box) / "Songs" / ".qaudio" / "vault.yaml").write_text("app: qaudio\n")
    assert [one.name for one in video.vaults(box)] == ["home videos", "Music Videos"]
    assert video.there(box) and not audio.there(box)


def test_no_other_undo_and_no_reset_touches_it(box: Box) -> None:
    film = make_vault(video.root(box) / "Home Videos") / "2025" / "(2025-07-21) 20-26-47 [Ana].mp4"
    film.parent.mkdir()
    film.write_bytes(b"a film")
    assert not [one for one in undo.visible_files(box) if one.startswith("Video/")]
    assert not reset_box(box).left
    assert film.is_file() and video.there(box)


def test_what_is_qvideos_own_is_given_to_nobody(box: Box) -> None:
    home = make_vault(video.root(box) / "Home Videos")
    given = ["2025/a.mp4", ".qvideo/page/app/page.css", ".qvideo/stills/ab-l.jpg"]
    private = [
        ".qvideo/vault.yaml", ".qvideo/data/qvideo.db", ".qvideo/people.json", ".qvideo/tags.yaml", ".qvideo/logs/a.csv",
    ]  # fmt: skip
    above = ["../.qvideo/library.js", "../.qvideo/page/app/page.css", "../.qvideo/other.txt"]
    for name in (*given, *private, *above):
        (home / name).parent.mkdir(parents=True, exist_ok=True)
        (home / name).write_text("x", encoding="utf-8")
    service = Service(box=box.root)
    for name in (*(f"Home Videos/{one}" for one in given), ".qvideo/library.js", ".qvideo/page/app/page.css"):  # fmt: skip
        assert service.resolve_box_file(f"Video/{name}")["size"] == 1
    for name in (*(f"Home Videos/{one}" for one in private), "home videos/.QVIDEO/data/qvideo.db", ".qvideo/other.txt"):  # fmt: skip
        with pytest.raises(ServiceError, match="qvideo's own"):
            service.resolve_box_file(f"Video/{name}")
    service.close()


def test_qvideo_comes_with_caixa_and_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    assert video.VIDEO.installed and requirements.OWN["qvideo"] == "tools/qvideo"
    assert any(one.startswith("qvideo ") for one in requirements.report())
    assert "videos" in dict(diagnostics.PROGRAMS)["ffmpeg"]
    monkeypatch.setattr(requirements, "missing", lambda names: list(names))
    assert not video.VIDEO.installed
