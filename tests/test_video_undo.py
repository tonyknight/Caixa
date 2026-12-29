"""An import of videos can be undone, and the box is as it was (Istanbul/QVideo, D32, R17)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest
from qvideo import commands
from qvideo.changes import Keeper

from caixa import video
from caixa.service import Service, ServiceError

WHEN = "2026-12-20T10:00:00.000Z"


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    service = Service(roots=[tmp_path])
    service.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    yield service
    service.close()


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    return tmp_path / "Box" / "Video"


def take(service: Service, source: Path, ends: str = "done", **options: Any) -> dict[str, Any]:
    done = service.wait(service.import_start("video", str(source), options)["id"], 120)
    assert done["status"] == ends, done["error"]
    return done


def undo_it(service: Service) -> dict[str, Any]:
    done = service.wait(service.import_undo()["id"], 120)
    assert done["status"] == "done", done["error"]
    return done


def seen(box: Path) -> dict[str, bytes]:
    """Every file a person can see in the box, and what they did in its vaults."""
    found = {
        str(one.relative_to(box)): one.read_bytes()
        for one in box.rglob("*")
        if one.is_file() and not {".caixa", ".qvideo"} & set(one.relative_to(box).parts)
    }
    for vault in video.within(box / "Video"):
        found[f"{vault.name}: what is in it"] = json.dumps(
            [
                sorted((one.path, one.stars, one.plays) for one in commands.videos(vault)),
                commands.by_person(vault),
            ]
        ).encode()
    return found


def do(vault: Path, **what: Any) -> None:
    assert Keeper(vault).do(json.dumps(what).encode())[0] == 200


def test_a_vault_that_came_goes_again_and_the_folder_with_the_last(
    service: Service, video_vaults: Path, video_family: Any, folder: Path
) -> None:
    empty = seen(folder.parent)
    take(service, video_vaults / "Home Videos", name="Films")
    one = seen(folder.parent)
    take(service, video_family.music, into="new:entertainment")
    assert [vault.name for vault in video.within(folder)] == ["Films", "Music Videos"]
    info = service.import_undo_info()
    assert info["collector"] == "video" and info["since"] == [] and info["reason"] is None
    done = undo_it(service)
    assert done["result"]["files_removed"] and seen(folder.parent) == one
    undo_it(service)
    assert not folder.exists() and seen(folder.parent) == empty
    # and the same can come again
    take(service, video_vaults / "Home Videos", name="Films")
    assert seen(folder.parent) == one


def test_what_an_import_added_goes_and_nothing_else(
    service: Service, video_vaults: Path, folder: Path, tmp_path: Path
) -> None:
    from video_family import film

    take(service, video_vaults / "Home Videos")
    home = folder / "Home Videos"
    more = tmp_path / "more"
    more.mkdir()
    film(more / "(1991-05-01) [Marta Costa].mp4", "avc", 91, 1)
    first = commands.videos(home)[0].fingerprint[:16]
    before = seen(folder.parent)
    take(service, more, into="in:Home Videos")
    assert (home / "1991").is_dir()
    do(home, stars={first: [WHEN, 1]})
    assert service.import_undo_info()["since"] == [
        "Someone gave stars in Home Videos since this import. What concerns the other videos stays."
    ]
    undo_it(service)
    after = seen(folder.parent)
    assert set(after) == set(before) and not (home / "1991").exists()
    assert {name for name in after if after[name] != before[name]} <= {
        "Home Videos: what is in it",
        "index.html",
    }
    [stars] = [one.stars for one in commands.videos(home) if one.fingerprint.startswith(first)]
    assert stars == 1


def test_what_a_person_did_since_is_said_first(
    service: Service, video_vaults: Path, folder: Path
) -> None:
    take(service, video_vaults / "Home Videos")
    first = commands.videos(folder / "Home Videos")[0].fingerprint[:16]
    do(folder / "Home Videos", plays=[[first, WHEN]])
    commands.say(folder / "Home Videos", subjects=["Lake House"])
    assert service.import_undo_info()["since"] == [
        "Someone watched and said who and what is in the videos in Home Videos since this import. That goes with it."
    ]
    undo_it(service)
    assert not folder.exists()


def test_a_file_somebody_put_there_is_not_deleted(
    service: Service, video_vaults: Path, video_family: Any, folder: Path
) -> None:
    take(service, video_vaults / "Home Videos")
    mine = folder / "Home Videos" / "my own.webm"
    shutil.copy2(next(video_family.music.rglob("*.webm")), mine)
    commands.scan(folder / "Home Videos")
    undo_it(service)
    assert [one for one in folder.rglob("*") if one.is_file()] == [mine]


def test_a_move_cannot_be_undone(
    service: Service, video_vaults: Path, folder: Path, tmp_path: Path
) -> None:
    shutil.copytree(video_vaults / "Music Videos", tmp_path / "Mine")
    take(service, tmp_path / "Mine", move=True)
    info = service.import_undo_info()
    assert info["job"] is None and "only copy" in info["reason"]
    with pytest.raises(ServiceError, match="only copy"):
        service.import_undo()


def test_one_that_was_stopped_leaves_nothing(
    service: Service, video_vaults: Path, video_family: Any, folder: Path
) -> None:
    take(service, video_vaults / "Music Videos")
    before = seen(folder.parent)

    def heard(name: str, payload: dict[str, Any]) -> None:
        if name == "job.progress" and payload["stage"] == "copying" and payload["current"] >= 1:
            service.import_cancel(payload["job"])

    service.subscribe(heard)
    take(service, video_family.home, ends="cancelled", into="new:home", workers=1)
    assert (folder / "Home Videos").is_dir()
    undo_it(service)
    assert not (folder / "Home Videos").exists() and seen(folder.parent) == before
