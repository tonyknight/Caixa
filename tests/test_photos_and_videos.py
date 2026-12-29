"""One import for a folder of photos and videos, and one undo (Istanbul/QVideo, D45)."""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest
from photos_and_videos import VIDEOS

from caixa.service import Service
from caixa.video import VIDEO

qfoto = pytest.importorskip("qfoto.commands")
qvideo = pytest.importorskip("qvideo.commands")


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    yield made
    made.close()


@pytest.fixture
def root(service: Service, tmp_path: Path) -> Path:
    return tmp_path / "Box"


@pytest.fixture
def folder(photos_and_videos: Path, tmp_path: Path) -> Path:
    return Path(shutil.copytree(photos_and_videos, tmp_path / "from the phone"))


def done(service: Service, job: dict[str, Any], ends: str = "done") -> dict[str, Any]:
    ended = service.wait(job["id"], 120)
    assert ended["status"] == ends, ended["error"]
    return dict(ended["result"] or {})


def bring(service: Service, source: Path, collector: str = "photos", **options: Any) -> dict[str, Any]:  # fmt: skip
    return done(service, service.import_start(collector, str(source), options))


def everything(folder: Path) -> dict[str, str]:
    """Every file, but for what a program keeps for itself, by its bytes."""
    return {
        str(one.relative_to(folder)): hashlib.sha256(one.read_bytes()).hexdigest()
        for one in folder.rglob("*")
        if one.is_file() and not {".caixa", ".qfoto", ".qvideo"} & set(one.parts)
    }


def media(root: Path) -> set[str]:
    return {
        one for one in everything(root)
        if one.startswith(("Photos/", "Video/")) and one.endswith((".JPG", ".jpg", ".MOV", ".avi", ".xmp"))
    }  # fmt: skip


def test_the_preview_names_both(service: Service, root: Path, folder: Path) -> None:
    before = everything(root), everything(folder)
    said = service.import_preview("photos", str(folder), {})
    assert (everything(root), everything(folder)) == before
    assert not (root / "Photos").exists() and not (root / "Video").exists()
    assert said["about"][:4] == [
        "3 photos go to Photos, and 4 videos to Video/Home Videos.",
        "Home Videos: a new vault of home videos.",
        "Photos: from 2023-07-04 to 2023-07-05.",
        "Videos: of 2023.",
    ]
    assert (said["items"], said["first"], said["last"]) == (7, "2023-07-04", "2023-07-05")
    notes = said["warnings"]
    assert "1 clip of a Live Photo comes in with its photo." in notes
    assert any(one.startswith("The photos take ") for one in notes)
    assert not any("left" in one for one in notes)
    moved = service.import_preview("photos", str(folder), {"move": True})["warnings"]
    assert any(one.startswith("The 4 originals of the photos will be deleted") for one in moved)
    assert any(one.startswith("Videos: ") and "deleted" in one for one in moved)


@pytest.mark.parametrize("move", [False, True])
def test_photos_go_to_photos_and_videos_to_video(
    service: Service, root: Path, folder: Path, move: bool
) -> None:
    source = everything(folder)
    result = bring(service, folder, move=move)
    assert (result["inserted"], result["videos"]) == (7, 4)
    assert result["warnings"][0] == "3 photos are in Photos, and 4 videos in Video/Home Videos."
    held = qfoto.about(root / "Photos")
    assert (held.photos, held.videos, held.clips) == (3, 0, 1)
    films = qvideo.videos(root / "Video/Home Videos")
    assert len(films) == len(VIDEOS)
    # Each video is the very file it was; and an original goes only in a move.
    ours = set(everything(root).values())
    assert {source[one] for one in source if Path(one).name in VIDEOS} <= ours
    assert everything(folder) == ({} if move else source)
    assert result["originals_removed"] == (8 if move else 0)
    # Whoever is in both is one identity, whose page leads to both.
    names = [one["name"] for one in service.people_list()["people"]]
    assert names.count("Ana Cruz") == 1 and {"Rui Prado", "Teo Cruz"} <= set(names)
    index = (root / "index.html").read_text("utf-8")
    assert "Photos/index.html" in index and "Video/index.html#vault=Home%20Videos" in index
    again = bring(service, folder) if not move else {"inserted": 0}
    assert again["inserted"] == 0


def test_one_undo_takes_both_out(service: Service, root: Path, folder: Path) -> None:
    before = everything(root)
    bring(service, folder)
    info = service.import_undo_info()
    assert (info["collector"], info["since"]) == ("photos", [])
    done(service, service.import_undo())
    assert not (root / "Photos").exists() and not (root / "Video").exists()
    assert set(everything(root)) == set(before)
    assert [one["name"] for one in service.people_list()["people"]] == ["Maria Costa"]
    assert bring(service, folder)["inserted"] == 7  # and it can come again


def test_an_import_of_photos_from_before_can_be_undone(
    service: Service, root: Path, folder: Path, tmp_path: Path
) -> None:
    """Its snapshot says nothing of videos, which have come since."""
    few = tmp_path / "few"
    few.mkdir()
    shutil.copy2(folder / "IMG_0002.JPG", few)
    bring(service, few)
    [kept] = (root / ".caixa").rglob("photos")
    shutil.rmtree(kept.parent / "video")
    shutil.copytree(folder / "trip", tmp_path / "made")
    qvideo.take_in(root / "Video/Trips", tmp_path / "made", purpose="home")
    assert service.import_undo_info()["since"] == []
    done(service, service.import_undo())
    assert not (root / "Photos").exists()
    assert len(qvideo.videos(root / "Video/Trips")) == 2


def test_the_undo_leaves_what_was_there_before(
    service: Service, root: Path, folder: Path, tmp_path: Path
) -> None:
    earlier = tmp_path / "earlier"
    earlier.mkdir()
    for name in ("IMG_0002.JPG", "trip/lake.MOV"):
        shutil.copy2(folder / name, earlier)
    bring(service, earlier)
    before = media(root)
    assert len(before) == 2
    bring(service, folder)
    assert len(media(root)) > 2
    done(service, service.import_undo())
    assert media(root) == before
    assert len(qvideo.videos(root / "Video/Home Videos")) == 1
    assert {"Ana Cruz", "Rui Prado"} <= {one["name"] for one in service.people_list()["people"]}
    assert "Teo Cruz" not in {one["name"] for one in service.people_list()["people"]}


def test_only_videos_make_no_empty_photo_library(
    service: Service, root: Path, folder: Path, tmp_path: Path
) -> None:
    films = tmp_path / "films"
    films.mkdir()
    shutil.copy2(folder / "trip/lake.MOV", films)
    said = service.import_preview("photos", str(films), {})
    assert said["about"][0] == "1 video to Video/Home Videos." and said["items"] == 1
    result = bring(service, films)
    assert result["warnings"][0] == "1 video in Video/Home Videos."
    assert not (root / "Photos").exists() and len(qvideo.videos(root / "Video/Home Videos")) == 1
    done(service, service.import_undo())
    assert not (root / "Video").exists() and not (root / "Photos").exists()


def test_only_photos_make_no_empty_vault(
    service: Service, root: Path, folder: Path, tmp_path: Path
) -> None:
    few = tmp_path / "few"
    few.mkdir()
    shutil.copy2(folder / "IMG_0002.JPG", few)
    said = service.import_preview("photos", str(few), {})
    assert not said["about"] and said["items"] == 1
    assert bring(service, few)["videos"] == 0 and not (root / "Video").exists()


def test_with_several_home_videos_it_asks_which(
    service: Service, root: Path, folder: Path, tmp_path: Path
) -> None:
    from home_videos import videos

    asked = service.import_ask("photos", str(folder))
    assert "videos_into" not in asked["options_schema"]["properties"]
    for number, name in enumerate(("Older", "Trips")):
        bring(service, videos(tmp_path / name, f"(199{number}-01-01) [Teo Cruz].mp4"), "video", into="new:home", name=name)  # fmt: skip
    where = service.import_ask("photos", str(folder))["options_schema"]["properties"]["videos_into"]
    assert (where["enum"], where["default"]) == (["Older", "Trips"], "Older")
    said = service.import_preview("photos", str(folder), {"videos_into": "Trips"})
    assert said["about"][0].endswith("4 videos to Video/Trips.")
    bring(service, folder, videos_into="Trips")
    assert len(qvideo.videos(root / "Video/Trips")) == 5
    assert len(qvideo.videos(root / "Video/Older")) == 1
    # What it brought goes where the rest of the folder went.
    where = service.import_ask("photos", str(folder))["options_schema"]["properties"]["videos_into"]
    assert where["default"] == "Trips"
    done(service, service.import_undo())
    assert len(qvideo.videos(root / "Video/Trips")) == 1


def test_a_whole_library_brings_its_videos(
    service: Service, root: Path, older_library: Path, tmp_path: Path
) -> None:
    source = Path(shutil.copytree(older_library, tmp_path / "My photos"))
    before = everything(source)
    said = service.import_preview("photos", str(source), {})
    assert said["about"] == [
        "3 photos go to Photos, and 4 videos to Video/Home Videos.",
        "2 albums have videos: those are a playlist of the same name there.",
    ]
    result = bring(service, source)
    assert (result["inserted"], result["videos"]) == (7, 4) and everything(source) == before
    assert qfoto.about(root / "Photos").videos == 0
    assert len(list((root / "Video/Home Videos/Playlists").glob("*.json"))) == 2
    assert "Rui Prado" in {one["name"] for one in service.people_list()["people"]}
    done(service, service.import_undo())
    assert not (root / "Photos").exists() and not (root / "Video").exists()
    assert [one["name"] for one in service.people_list()["people"]] == ["Maria Costa"]


def test_stopped_between_the_two_it_goes_on(
    service: Service, root: Path, folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from caixa.vaults.importer import VaultImporter

    real, asked = VaultImporter.run_files, []

    def stops(self: Any, *of: Any, **how: Any) -> Any:
        asked.append(service.import_cancel(job["id"]))
        return real(self, *of, **how)

    monkeypatch.setattr(VaultImporter, "run_files", stops)
    job = service.import_start("photos", str(folder), {})
    done(service, job, "cancelled")
    monkeypatch.undo()
    assert asked and qfoto.about(root / "Photos").photos == 3
    result = bring(service, folder)
    assert (result["inserted"], result["videos"]) == (4, 4)


def test_without_qvideo_the_videos_stay_and_that_is_said(
    service: Service, root: Path, folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(type(VIDEO), "installed", property(lambda self: False))
    said = service.import_preview("photos", str(folder), {"move": True})
    assert said["items"] == 3 and not said["about"]
    note = "4 videos stay where they are: Caixa needs qvideo for them"
    assert any(one.startswith(note) for one in said["warnings"])
    result = bring(service, folder, move=True)
    assert result["videos"] == 0 and any(one.startswith(note) for one in result["warnings"])
    assert {Path(one).name for one in everything(folder)} == {*VIDEOS, "party.MOV.xmp"}
    assert not (root / "Video").exists() and qfoto.about(root / "Photos").videos == 0
