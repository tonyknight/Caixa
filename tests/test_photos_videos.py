"""The videos of the photo library move to the home videos (Istanbul/QVideo, D40 to D44, R21)."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa import undo
from caixa.box import Box
from caixa.photos import videos as moving
from caixa.service import Service, ServiceError

qfoto = pytest.importorskip("qfoto.commands")
qvideo = pytest.importorskip("qvideo.commands")

TITLES = {"Films", "Summer"}


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    yield made
    made.close()


@pytest.fixture
def root(service: Service, older_library: Path, tmp_path: Path) -> Path:
    """The box, with the photo library it has from before."""
    shutil.copytree(older_library, tmp_path / "Box" / "Photos")
    done(service, service.photos_scan())
    return tmp_path / "Box"


def done(service: Service, job: dict[str, Any], ends: str = "done") -> dict[str, Any]:
    ended = service.wait(job["id"], 120)
    assert ended["status"] == ends, ended["error"]
    return dict(ended["result"] or {})


def move(service: Service, vault: str = "", ends: str = "done") -> dict[str, Any]:
    return done(service, service.photos_videos_move(vault), ends)


def bring(service: Service, collector: str, source: Path, **options: Any) -> dict[str, Any]:
    return done(service, service.import_start(collector, str(source), options))


def mark(file: Path) -> str:
    return hashlib.sha256(file.read_bytes()).hexdigest()


def films(box: Path) -> dict[str, str]:
    """Every video in the box that is no clip of a Live Photo, and what belongs to it: where each is, by its fingerprint."""
    found = {}
    for file in (*(box / "Photos").rglob("*"), *(box / "Video").rglob("*")):
        inside = file.relative_to(box).as_posix()
        if ".qfoto" in inside or ".qvideo" in inside or "18-30-04" in inside:
            continue
        if file.suffix in (".MOV", ".avi", ".xmp"):
            assert mark(file) not in found, f"{inside} is there twice"
            found[mark(file)] = inside
    return found


def lists(vault: Path) -> dict[str, tuple[Any, list[str]]]:
    """The playlists of a vault: the note of each, and its videos by the names of their files."""
    names = {one.fingerprint[:16]: Path(one.path).name for one in qvideo.videos(vault)}
    found = {}
    for file in (vault / "Playlists").glob("*.json"):
        said = json.loads(file.read_text("utf-8"))["playlist"]
        tracks = [next(name for film, name in names.items() if film in str(one["identifier"])) for one in said["track"]]  # fmt: skip
        assert said["title"] not in found
        found[said["title"]] = (said.get("annotation"), tracks)
    return found


def state(box: Path) -> dict[str, Any]:
    """All that the step is to end with."""
    vault = box / "Video/Home Videos"
    library = qfoto.videos(box / "Photos")
    with Box.open(box).master(read_only=True) as master:
        people = {one.name for one in master.people()}
    return {
        "films": films(box),
        "known": [
            (one.path, one.date, one.time, one.people, one.subjects, one.tags, one.caption, one.place)
            for one in qvideo.videos(vault)
        ],
        "playlists": lists(vault),
        "in the library": [one.path for one in library.films],
        "takes videos": "\nvideos: true\n" in (box / "Photos/.qfoto/library.yaml").read_text("utf-8"),
        "albums": qfoto.about(box / "Photos").albums,
        "people": people,
        "goes on": moving.begun(Box.open(box)),
        "vaults": sorted(one.name for one in (box / "Video").iterdir() if one.is_dir()),
    }  # fmt: skip


@pytest.fixture(scope="module")
def ended(tmp_path_factory: pytest.TempPathFactory, older_library: Path) -> dict[str, Any]:
    """How it ends when nothing stops it."""
    box = tmp_path_factory.mktemp("ended") / "Box"
    service = Service(roots=[box.parent])
    try:
        service.box_create(str(box), name="Our box", owner="Maria Costa")
        shutil.copytree(older_library, box / "Photos")
        done(service, service.photos_scan())
        move(service)
        return state(box)
    finally:
        service.close()


# --- before and after ---


def test_what_would_move_is_said_first(service: Service, root: Path) -> None:
    before = films(root)
    said = service.photos_videos()
    size = sum(one.bytes for one in qfoto.videos(root / "Photos").films)
    assert (said["videos"], said["clips"], said["size"]) == (4, 1, moving.size(size))
    assert said["albums"] == [
        {"name": "Summer", "videos": 2, "photos": 1},
        {"name": "Films", "videos": 2, "photos": 0},
    ]
    assert (said["vault"], said["new"], said["vaults"], said["begun"]) == ("Home Videos", True, [], False)  # fmt: skip
    assert films(root) == before and not (root / "Video").exists()
    held = service.box_status()["photos"]
    assert (held["videos"], held["moving"]) == (4, False)


def test_every_video_moves_with_all_that_is_known(
    service: Service, root: Path, photos_and_videos: Path
) -> None:
    before = films(root)
    ids = {one["name"]: one["id"] for one in service.people_list()["people"]}
    assert {"Ana Cruz", "Rui Prado", "Teo Cruz"} <= set(ids)
    result = move(service)
    assert result["moved_videos"] == {"vault": "Home Videos", "videos": 4, "playlists": 2, "left": 0}  # fmt: skip
    assert result["warnings"] == []

    vault, after = root / "Video/Home Videos", films(root)
    assert set(after) == set(before)  # the very same files, each in one place
    assert sorted(after.values()) == [
        "Video/Home Videos/2023/(2023-07-05) 12-30-00 [990].MOV",
        "Video/Home Videos/2023/(2023-07-06) 11-00-00 [020].MOV",
        "Video/Home Videos/2023/(2023-08-05) 12-00-00 [740].MOV",
        "Video/Home Videos/2023/(2023-08-05) 12-00-00 [740].MOV.xmp",
        "Video/Home Videos/Undated/nothing.avi",
    ]
    known = {one.path.rpartition("/")[2]: one for one in qvideo.videos(vault)}
    lake = known["(2023-07-06) 11-00-00 [020].MOV"]
    assert (lake.date, lake.time, lake.caption) == ("2023-07-06", "11:00:00", "Out on the lake")
    assert (lake.people, set(lake.subjects)) == (("Ana Cruz", "Rui Prado"), {"boats", "Lake House"})
    assert lake.place and "Porto" in lake.place
    assert known["(2023-08-05) 12-00-00 [740].MOV"].people == ("Teo Cruz",)
    assert known["nothing.avi"].date is None
    assert lists(vault) == {
        "Summer": ("By the water", ["(2023-08-05) 12-00-00 [740].MOV", "(2023-07-06) 11-00-00 [020].MOV"]),
        "Films": (None, ["(2023-07-06) 11-00-00 [020].MOV", "nothing.avi"]),
    }  # fmt: skip

    # The photo library has its photos, the clip, and the albums that have photos.
    about = qfoto.about(root / "Photos")
    assert (about.photos, about.videos, about.clips, about.albums) == (3, 0, 1, 2)
    assert not (root / "Photos/Undated").exists() and not (root / "Photos/2023/8 - August").exists()

    # Whoever is in them is who they were, and their pages lead to where the videos are.
    now = {one["name"]: one["id"] for one in service.people_list()["people"]}
    assert now == ids
    pages = [one.read_text("utf-8") for one in root.rglob("*.html") if "Rui%20Prado" in one.read_text("utf-8")]  # fmt: skip
    assert any("Video/Home%20Videos/" in one or "Video/Home Videos/" in one for one in pages)
    assert "[020].MOV" not in (root / "Photos/index.html").read_text("utf-8")

    # From now on the library takes none in, and there is nothing to offer any more.
    held = service.box_status()["photos"]
    assert (held["videos"], held["moving"]) == (0, False)
    assert service.photos_videos()["videos"] == 0
    assert qfoto.take_in(root / "Photos", photos_and_videos).videos_left == 4
    with pytest.raises(AssertionError, match="has no videos"):
        move(service)


# --- stopped ---

KILLED = """
import os, sys
from pathlib import Path
from caixa.box import Box
from caixa.photos import videos
from caixa.video import people
from qfoto import commands as qfoto, giving
from qvideo import commands as qvideo, importer

box, at, which = Box.open(Path(sys.argv[1])), sys.argv[2], int(sys.argv[3])
places = {
    "written": (videos, "_vault"), "moved": (importer._Import, "_remove_original"), "ended": (importer._Import, "_end"),
    "followed": (people, "write"), "letting go": (giving, "_forget"), "let go": (videos, "_tidy"), "listed": (qvideo, "add_playlist"),
    "list": (videos, "_write"), "none any more": (qfoto, "take_videos"), "pictures": (videos, "prepare"),
}
where, name = places[at]
real, seen = getattr(where, name), []

def dies(*of, **how):
    seen.append(1)
    if len(seen) == which:
        os._exit(9)
    return real(*of, **how)

setattr(where, name, dies)
if __name__ == "__main__":
    videos.run(box, "", lambda step: None)
    print("it was not killed")
"""


@pytest.mark.parametrize(
    "at, which",
    [("written", 1), ("moved", 1), ("moved", 3), ("ended", 1), ("followed", 1), ("letting go", 1), ("let go", 1), ("listed", 1),
     ("listed", 2), ("list", 3), ("list", 4), ("none any more", 1), ("pictures", 1)],
)  # fmt: skip
def test_killed_at_any_step_it_goes_on_and_ends_the_same(
    service: Service, root: Path, ended: dict[str, Any], at: str, which: int, tmp_path: Path
) -> None:
    before = set(films(root))
    script = tmp_path / "killed.py"
    script.write_text(KILLED)
    killed = subprocess.run(
        [sys.executable, str(script), str(root), at, str(which)], capture_output=True, text=True, cwd=Path(__file__).parents[1],
        env={**__import__("os").environ, "PYTHONPATH": str(Path(__file__).parents[1])},
    )  # fmt: skip
    assert killed.returncode == 9, killed.stdout + killed.stderr
    # Each is somewhere: in the library, in the vault, or, between two breaths, in both.
    everywhere = {
        mark(one)
        for folder in ("Photos", "Video")
        for one in (root / folder).rglob("*")
        if one.suffix in (".MOV", ".avi", ".xmp") and "incoming" not in one.parts
    }
    assert before <= everywhere
    if moving.begun(Box.open(root)):
        assert service.photos_videos()["begun"]
        move(service)
    else:
        assert at == "pictures"
        done(service, service.video_scan("Home Videos"))
        done(service, service.photos_scan())
    assert state(root) == ended


def test_whoever_stops_it_has_the_rest_where_it_was(
    service: Service, root: Path, ended: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    from qvideo import importer, parallel

    service.settings_set({"workers": 1})
    monkeypatch.setattr(parallel, "AHEAD", 1)
    real, asked = importer._Import._finish, []

    def finish(self: Any, batch: Any, brought: Any) -> None:
        real(self, batch, brought)
        asked or asked.append(service.import_cancel(job["id"]))

    monkeypatch.setattr(importer.reading, "by_size", lambda some, size: ([one] for one in some))
    monkeypatch.setattr(importer._Import, "_finish", finish)
    before = set(films(root))
    job = service.photos_videos_move()
    done(service, job, "cancelled")
    monkeypatch.undo()
    assert set(films(root)) == before
    said = service.photos_videos()
    assert said["begun"] and 0 < said["moved"] < 4 and said["videos"] == 4 - said["moved"]
    assert service.box_status()["photos"]["moving"]
    # The gallery shows no video that is not there any more.
    assert len(qfoto.videos(root / "Photos").films) == said["videos"]
    move(service)
    assert state(root) == ended


# --- where they go ---


def test_the_owner_chooses_among_several_vaults(
    service: Service, root: Path, photos_and_videos: Path, tmp_path: Path
) -> None:
    from home_videos import videos

    bring(service, "video", videos(tmp_path / "a", "(1999-01-01) [Teo Cruz].mp4"), into="new:home", name="Older")  # fmt: skip
    shutil.copy2(photos_and_videos / "trip/lake.MOV", tmp_path / "a")
    bring(service, "video", tmp_path / "a", into="new:home", name="Trips")
    said = service.photos_videos()
    assert said["vaults"] == [{"name": "Older", "there": 0}, {"name": "Trips", "there": 1}]
    assert said["vault"] == "Trips"  # which has some of them
    with pytest.raises(AssertionError, match="Nowhere"):
        move(service, "Nowhere")
    assert not moving.begun(Box.open(root))
    result = move(service, "Older")
    assert result["moved_videos"]["vault"] == "Older" and len(qvideo.videos(root / "Video/Older")) == 5  # fmt: skip


def test_what_is_there_already_goes_and_another_file_of_a_film_stays(
    service: Service, root: Path, tmp_path: Path
) -> None:
    some = tmp_path / "some"
    some.mkdir()
    other, lake, *_ = (root / "Photos" / one.path for one in qfoto.videos(root / "Photos").films)
    shutil.copy2(lake, some / "same.MOV")
    shutil.copy2(other, some / "other.MOV")
    subprocess.run(["exiftool", "-q", "-overwrite_original", "-XMP-dc:Title=Another", str(some / "other.MOV")], check=True)  # fmt: skip
    bring(service, "video", some, into="new:home", name="Home Videos")
    assert service.photos_videos()["vaults"] == [{"name": "Home Videos", "there": 1}]
    result = move(service)
    assert result["moved_videos"] == {"vault": "Home Videos", "videos": 3, "playlists": 2, "left": 1}  # fmt: skip
    assert result["warnings"] == [
        "1 video is still in the photo library. The step can be done again.",
        "The home videos have the same film, but in another file or with something else beside it: "
        "(2023-07-05) 12-30-00 [990].MOV.",
    ]
    assert other.is_file() and not lake.exists() and len(qvideo.videos(root / "Video/Home Videos")) == 4  # fmt: skip
    # The library keeps knowing it, so it goes on taking videos in when it is read anew.
    done(service, service.photos_rebuild())
    assert service.box_status()["photos"]["videos"] == 1


def test_a_video_whose_camera_clock_was_never_set_has_no_date_there_either(
    service: Service, root: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from photo_family import video_file

    from qfoto import metadata

    never = video_file(tmp_path / "in" / "MVI_0001.MOV", None)
    zero = ["-api", "QuickTimeUTC=1", "-QuickTime:CreateDate=1904:01:01 00:00:00Z"]
    subprocess.run(["exiftool", "-q", "-overwrite_original", *zero, str(never)], check=True)
    with monkeypatch.context() as before:  # (a qfoto that believed every clock)
        before.setattr(metadata, "CLOCK_BEGINS", 0)
        qfoto.take_in(root / "Photos", tmp_path / "in", workers=1)
    [was] = [one.path for one in qfoto.videos(root / "Photos").films if "(190" in one.path]
    assert move(service)["moved_videos"]["left"] == 0
    [now] = [one for one in qvideo.videos(root / "Video/Home Videos") if one.path.endswith("MVI_0001.MOV")]  # fmt: skip
    assert now.date is None and now.path == "Undated/MVI_0001.MOV"
    assert not (root / "Photos" / was).parent.exists()


def test_nothing_to_move(service: Service, tmp_path: Path) -> None:
    with pytest.raises(ServiceError, match="no photos yet"):
        service.photos_videos()
    with pytest.raises(ServiceError, match="no photos yet"):
        service.photos_videos_move()


# --- who is in them ---


def test_what_was_decided_about_a_name_holds(service: Service, root: Path) -> None:
    ids = {one["name"]: one["id"] for one in service.people_list()["people"]}
    names = {one["name"]: one["id"] for one in service.identities_names(source="photo_person", every=True)["names"]}  # fmt: skip
    service.identities_tag(names["Teo Cruz"])  # it is nobody
    service.people_rename(ids["Rui Prado"], "Rui Prado Lima")
    before = {one["name"]: one["id"] for one in service.people_list()["people"]}
    assert "Teo Cruz" not in before
    move(service)
    assert {one["name"]: one["id"] for one in service.people_list()["people"]} == before
    tags = {one.name: one.kind for one in qvideo.tags(root / "Video/Home Videos")}
    assert tags["Rui Prado Lima"] == "person" and tags["Teo Cruz"] == "subject"


def test_whoever_was_removed_from_the_box_stays_out(service: Service, root: Path) -> None:
    ids = {one["name"]: one["id"] for one in service.people_list()["people"]}
    done(service, service.people_delete([ids["Rui Prado"]])["job"])
    assert "Rui Prado" not in {one["name"] for one in service.people_list()["people"]}
    move(service)
    assert "Rui Prado" not in {one["name"] for one in service.people_list()["people"]}


# --- the undo of an import from before ---


def test_the_undo_of_an_import_of_photos_takes_no_moved_video(
    service: Service, photos_and_videos: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from caixa.collectors import photos

    root = tmp_path / "Box"
    # (as it was when an import of photos took videos in, too)
    real = qfoto.take_in
    monkeypatch.setattr(qfoto, "take_in", lambda *of, **how: real(*of, **{**how, "videos": True}))
    bring(service, "photos", photos_and_videos)
    monkeypatch.undo()
    assert photos.COLLECTOR == undo.latest(Box.open(root))["collector"]  # type: ignore[index]
    before = set(films(root))
    assert len(before) == 5
    move(service)
    done(service, service.import_undo())
    assert not (root / "Photos").exists() and set(films(root)) == before
    vault = root / "Video/Home Videos"
    assert len(qvideo.videos(vault)) == 4
    assert {"Rui Prado", "Teo Cruz"} <= {one["name"] for one in service.people_list()["people"]}


def test_a_vault_that_an_import_made_stays_for_the_videos_that_moved_there(
    service: Service, root: Path, tmp_path: Path
) -> None:
    from home_videos import videos

    bring(service, "video", videos(tmp_path / "a", "(1999-01-01) [Teo Cruz].mp4"), into="new:home", name="Home Videos")  # fmt: skip
    before = set(films(root))
    move(service)
    assert service.import_undo_info()["since"] == []  # (the playlists are nobody's doing)
    done(service, service.import_undo())
    vault = root / "Video/Home Videos"
    assert set(films(root)) == before and not list(vault.rglob("*.mp4"))
    assert len(qvideo.videos(vault)) == 4 and set(lists(vault)) == TITLES
