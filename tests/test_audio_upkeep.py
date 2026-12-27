"""Looking after the vaults from Settings (Phase1-QaudioIntegration, D22): scan and rebuild."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest
from qaudio import commands

from caixa import audio
from caixa.audio import upkeep
from caixa.collectors.base import Cancelled, Progress
from caixa.service import ReadOnlyError, Service, ServiceError


@pytest.fixture
def service(tmp_path: Path, audio_vaults: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    done = made.wait(made.import_start("audio", str(audio_vaults), {})["id"], 300)
    assert done["status"] == "done", done["error"]
    yield made
    made.close()


def finish(service: Service, job: dict[str, Any]) -> dict[str, Any]:
    done = service.wait(job["id"], 120)
    assert done["status"] == "done", done["error"]
    return dict(done["result"])


def songs_of(service: Service) -> dict[str, Any]:
    return next(v for v in service.box_status()["audio"]["vaults"] if v["name"] == "Songs")


def test_a_scan_finds_what_changed_and_the_box_follows(service: Service, tmp_path: Path) -> None:
    box, vault = tmp_path / "Box", tmp_path / "Box" / "Audio" / "Songs"
    before = songs_of(service)["count"]
    gone, kept = [
        vault / one.path for one in commands.recordings(vault) if one.path.endswith(".mp3")
    ][:2]
    changed = kept.read_bytes()
    gone.unlink()
    job = service.audio_scan("Songs")
    assert job["kind"] == "audio-scan" and job["options"] == {"vault": "Songs"}
    found = finish(service, job)
    assert found["audio"] == {"added": 0, "changed": 0, "moved": 0, "missing": 1, "found": 0}
    after = songs_of(service)
    assert after["count"] == before - 1 and after["missing"] == 1 and kept.read_bytes() == changed
    index = (box / "index.html").read_text(encoding="utf-8")
    assert f'Songs <span class="n">{before - 1}</span>' in index
    # The other vault was let be, and the player still leads back to the box.
    assert service.box_status()["audio"]["vaults"][0]["missing"] == 0
    assert audio.there(service._require_box())


def test_a_broken_database_is_made_again_with_what_a_person_did(
    service: Service, tmp_path: Path
) -> None:
    vault = tmp_path / "Box" / "Audio" / "Songs"
    before, starred = songs_of(service), [one.stars for one in commands.recordings(vault)]
    assert any(starred)
    (vault / ".qaudio" / "data" / "qaudio.db").write_bytes(b"no database at all" * 100)
    assert songs_of(service)["count"] is None
    found = finish(service, service.audio_rebuild("songs"))  # (in capitals or not)
    assert found["audio"]["added"] == before["count"]
    assert (
        songs_of(service) == before and [one.stars for one in commands.recordings(vault)] == starred
    )


def test_a_file_that_cannot_be_read_is_named(service: Service, tmp_path: Path) -> None:
    vault = tmp_path / "Box" / "Audio" / "Songs"
    (vault / "broken.mp3").write_bytes(b"no music " * 500)
    found = finish(service, service.audio_scan("Songs"))
    assert (
        len(found["warnings"]) == 1
        and "1 file could not be read: broken.mp3" in found["warnings"][0]
    )


def test_each_says_where_it_is_and_can_be_stopped(service: Service, tmp_path: Path) -> None:
    box, before = service._require_box(), songs_of(service)
    told: list[Progress] = []
    upkeep.run(box, "audio-rebuild", "Songs", told.append)
    assert told[0].stage == "reading" and "Songs" in str(told[0].message)
    assert any(step.stage == "reading" and step.total and step.current for step in told)

    def stop(step: Progress) -> None:
        if step.current:
            raise Cancelled

    with pytest.raises(Cancelled):
        upkeep.run(box, "audio-rebuild", "Songs", stop)
    assert songs_of(service) == before  # the database there was is as it was


def test_only_a_vault_of_the_box_and_a_box_that_can_be_changed(
    service: Service, tmp_path: Path
) -> None:
    for ask in (service.audio_scan, service.audio_rebuild):
        with pytest.raises(ServiceError, match="no vault that is called Jazz"):
            ask("Jazz")
    reader = Service(roots=[tmp_path], read_only=True)
    reader.box_open(str(tmp_path / "Box"))
    assert len(reader.box_status()["audio"]["vaults"]) == 2
    for ask in (reader.audio_scan, reader.audio_rebuild):
        with pytest.raises(ReadOnlyError):
            ask("Songs")
    reader.close()


def test_a_vault_that_someone_took_out_meanwhile(service: Service, tmp_path: Path) -> None:
    shutil.move(tmp_path / "Box" / "Audio" / "Songs", tmp_path / "Songs")
    job = service._enqueue("audio-scan", None, None, {"vault": "Songs"})
    done = service.wait(job["id"], 60)
    assert done["status"] == "failed" and "no vault that is called Songs" in done["error"]
