"""An audio import can be undone, and the box is as it was (Phase1-QaudioIntegration, D13, R7)."""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path
from typing import Any, Iterator

import pytest
from qaudio import commands
from qaudio.changes import Keeper

from caixa import audio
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
    return tmp_path / "Box" / "Audio"


def take(service: Service, source: Path, ends: str = "done", **options: Any) -> dict[str, Any]:
    done = service.wait(service.import_start("audio", str(source), options)["id"], 120)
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
        if one.is_file() and not {".caixa", ".qaudio"} & set(one.relative_to(box).parts)
    }
    for vault in audio.within(box / "Audio"):
        found[f"{vault.name}: what is in it"] = json.dumps(
            [
                sorted((one.path, one.stars, one.plays) for one in commands.recordings(vault)),
                commands.by_person(vault),
            ]
        ).encode()
    return found


def do(vault: Path, **what: Any) -> None:
    until = time.monotonic() + 20  # (after an import, artists are looked up beside: the page is told to try again)
    while (said := Keeper(vault).do(json.dumps(what).encode()))[0] == 503 and time.monotonic() < until:
        time.sleep(0.05)
    assert said[0] == 200, said


def test_a_vault_that_came_goes_again_and_the_folder_with_the_last(
    service: Service, audio_vaults: Path, audio_family: Any, folder: Path
) -> None:
    empty = seen(folder.parent)
    take(service, audio_vaults / "Songs", name="Music")
    one = seen(folder.parent)
    take(service, audio_family.radio, into="new:spoken", name="Radio")
    assert [vault.name for vault in audio.within(folder)] == ["Music", "Radio"]
    info = service.import_undo_info()
    assert info["collector"] == "audio" and info["since"] == [] and info["reason"] is None
    done = undo_it(service)
    assert done["result"]["files_removed"] and seen(folder.parent) == one
    undo_it(service)
    assert not folder.exists() and seen(folder.parent) == empty
    # and the same can come again
    take(service, audio_vaults / "Songs", name="Music")
    assert seen(folder.parent) == one


def test_what_an_import_added_goes_and_nothing_else(
    service: Service, audio_vaults: Path, audio_family: Any, folder: Path, tmp_path: Path
) -> None:
    take(service, audio_vaults / "Songs")
    music = folder / "Songs"
    old = max(audio_family.music.rglob("*.mp3"), key=lambda one: one.stat().st_size)
    more = tmp_path / "more" / old.parent.name
    more.mkdir(parents=True)
    data = bytearray(old.read_bytes())
    data[-60:-20] = b"x" * 40
    (more / "new one.mp3").write_bytes(bytes(data))
    first = commands.recordings(music)[0].fingerprint[:16]
    before = seen(folder.parent)
    take(service, tmp_path / "more", into="in:Songs")
    assert len(commands.recordings(music)) == len(commands.recordings(audio_vaults / "Songs")) + 1
    do(music, stars={first: [WHEN, 1]})
    assert service.import_undo_info()["since"] == [
        "Someone gave stars in Songs since this import. What concerns the other recordings stays."
    ]
    undo_it(service)
    after = seen(folder.parent)
    assert set(after) == set(before)
    assert {name for name in after if after[name] != before[name]} <= {
        "Songs: what is in it",
        "index.html",
    }
    assert [
        one.stars for one in commands.recordings(music) if one.fingerprint.startswith(first)
    ] == [1]


def test_what_a_person_did_since_is_said_first(
    service: Service, audio_vaults: Path, folder: Path
) -> None:
    take(service, audio_vaults / "Songs", name="Music")
    first = commands.recordings(folder / "Music")[0].fingerprint[:16]
    do(folder / "Music", stars={first: [WHEN, 2]}, plays=[[first, WHEN]])
    (folder / "Music").rename(
        folder / "Our music"
    )  # (and renamed by hand: it is found by its number)
    assert service.import_undo_info()["since"] == [
        "Someone listened and gave stars in Our music since this import. That goes with it."
    ]
    undo_it(service)
    assert not folder.exists()


def test_a_file_somebody_put_there_is_not_deleted(
    service: Service, audio_vaults: Path, audio_family: Any, folder: Path
) -> None:
    take(service, audio_vaults / "Songs")
    mine = folder / "Songs" / "my own.mp3"
    shutil.copy2(next(audio_family.radio.rglob("*.mp3")), mine)
    commands.scan(folder / "Songs")
    undo_it(service)
    assert [one for one in folder.rglob("*") if one.is_file()] == [mine]
    # it is no vault any more, and nothing is put on top of it
    with pytest.raises(ServiceError, match="something in it already"):
        service.import_preview("audio", str(audio_vaults / "Songs"), {})


def test_a_move_cannot_be_undone(
    service: Service, audio_vaults: Path, folder: Path, tmp_path: Path
) -> None:
    shutil.copytree(audio_vaults / "Songs", tmp_path / "Mine")
    assert "cannot be undone" in " ".join(
        service.import_preview("audio", str(tmp_path / "Mine"), {"move": True})["warnings"]
    )
    take(service, tmp_path / "Mine", move=True)
    info = service.import_undo_info()
    assert info["job"] is None and "only copy" in info["reason"]
    with pytest.raises(ServiceError, match="only copy"):
        service.import_undo()


def test_one_that_was_stopped_leaves_nothing(
    service: Service, audio_vaults: Path, folder: Path
) -> None:
    take(service, audio_vaults / "Old Time Radio")
    before = seen(folder.parent)

    def heard(name: str, payload: dict[str, Any]) -> None:
        if name == "job.progress" and payload["stage"] == "importing" and payload["current"] >= 1:
            service.import_cancel(payload["job"])

    service.subscribe(heard)
    take(service, audio_vaults / "Songs", ends="cancelled", workers=1)
    assert (folder / "Songs").is_dir() and not audio.is_vault(folder / "Songs")
    undo_it(service)
    assert not (folder / "Songs").exists() and seen(folder.parent) == before
