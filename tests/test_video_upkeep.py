"""Looking after the vaults of videos from Settings (Istanbul/QVideo, R20): scan and rebuild."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa.collectors.base import Cancelled, Progress
from caixa.service import ReadOnlyError, Service, ServiceError
from caixa.vaults import upkeep
from caixa.video import VIDEO
from home_videos import videos

commands = pytest.importorskip("qvideo.commands")


@pytest.fixture
def service(tmp_path: Path, video_vaults: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    done = made.wait(made.import_start("video", str(video_vaults), {})["id"], 300)
    assert done["status"] == "done", done["error"]
    yield made
    made.close()


def finish(service: Service, job: dict[str, Any]) -> dict[str, Any]:
    done = service.wait(job["id"], 120)
    assert done["status"] == "done", done["error"]
    return dict(done["result"])


def held(service: Service, name: str) -> dict[str, Any]:
    return next(v for v in service.box_status()["video"]["vaults"] if v["name"] == name)


def test_each_vault_has_its_name_its_purpose_and_its_size(service: Service, tmp_path: Path) -> None:
    [home, clips] = service.box_status()["video"]["vaults"]
    about = commands.about(tmp_path / "Box" / "Video" / "Home Videos")
    assert (home["name"], home["type"], home["count"]) == (
        "Home Videos",
        "home videos",
        about.videos,
    )
    assert (clips["name"], clips["type"]) == ("Music Videos", "entertainment")
    assert f"{about.videos} videos" in home["holds"] and "people" in home["holds"]
    assert (
        "artists" in clips["holds"]
        and home["size"].endswith("MB")
        and clips["size"][-2:] in ("KB", "MB")
    )
    # Nobody is ever asked about home videos; the other vault's own settings say whether it is asked about.
    assert (
        home["looks_up"] is None
        and clips["looks_up"]
        is commands.about(tmp_path / "Box" / "Video" / "Music Videos").looks_up
    )
    assert service.box_status()["audio"] is None


def test_a_scan_finds_what_changed_and_the_box_follows(service: Service, tmp_path: Path) -> None:
    box, vault = tmp_path / "Box", tmp_path / "Box" / "Video" / "Home Videos"
    before = held(service, "Home Videos")["count"]
    gone = next(one.path for one in commands.videos(vault) if not one.people)
    (vault / gone).unlink()
    new = videos(tmp_path / "new", "(2011-02-03) 10-00-00 [Rui Prado] By hand.mp4")
    (vault / "2011").mkdir(exist_ok=True)
    shutil.copy2(next(new.iterdir()), vault / "2011")
    job = service.video_scan("Home Videos")
    assert job["kind"] == "video-scan" and job["options"] == {"vault": "Home Videos"}
    found = finish(service, job)
    assert found["video"] == {"added": 1, "changed": 0, "moved": 0, "missing": 1, "found": 0}
    after = held(service, "Home Videos")
    assert after["count"] == before and after["missing"] == 1
    # The new one has its picture, and is on the pages of the box: in the left bar, and on the page of who is in it.
    [one] = [one for one in commands.videos(vault) if one.date == "2011-02-03"]
    assert one.still and (vault / one.still).is_file()
    assert f'Home Videos <span class="n">{before}</span>' in (box / "index.html").read_text(
        encoding="utf-8"
    )
    page = (box / "People" / "Rui Prado" / "Rui Prado.html").read_text(encoding="utf-8")
    assert 'data-source="video" data-date="2011-02-03"' in page


def test_a_broken_database_is_made_again_with_what_a_person_did(
    service: Service, tmp_path: Path
) -> None:
    vault = tmp_path / "Box" / "Video" / "Home Videos"
    before, people = held(service, "Home Videos"), commands.read_people(vault).people
    said = {one.name: one.kind for one in commands.tags(vault)}
    (vault / ".qvideo" / "data" / "qvideo.db").write_bytes(b"no database at all" * 100)
    broken = held(service, "Home Videos")
    assert broken["count"] is None and broken["type"] is None and broken["looks_up"] is False
    found = finish(service, service.video_rebuild("home videos"))  # (in capitals or not)
    assert found["video"]["added"] == before["count"]
    assert held(service, "Home Videos") == before
    assert {one.name: one.kind for one in commands.tags(vault)} == said
    assert [one.name for one in commands.read_people(vault).people] == [one.name for one in people]


def test_a_file_that_cannot_be_read_is_named(service: Service, tmp_path: Path) -> None:
    (tmp_path / "Box" / "Video" / "Music Videos" / "broken.mp4").write_bytes(b"no film " * 500)
    [said] = finish(service, service.video_scan("Music Videos"))["warnings"]
    assert "1 file could not be read: broken.mp4" in said


def test_each_says_where_it_is_and_can_be_stopped(service: Service) -> None:
    box, before = service._require_box(), held(service, "Home Videos")
    told: list[Progress] = []
    upkeep.run(VIDEO, box, "video-rebuild", "Home Videos", told.append)
    assert told[0].stage == "reading" and "Home Videos" in str(told[0].message)
    assert any(step.stage == "reading" and step.total and step.current for step in told)

    def stop(step: Progress) -> None:
        if step.current:
            raise Cancelled

    with pytest.raises(Cancelled):
        upkeep.run(VIDEO, box, "video-rebuild", "Home Videos", stop)
    assert held(service, "Home Videos") == before  # the database there was is as it was


def test_only_a_vault_of_the_box_and_a_box_that_can_be_changed(
    service: Service, tmp_path: Path
) -> None:
    for ask in (service.video_scan, service.video_rebuild, service.video_lookup):
        with pytest.raises(ServiceError, match="no vault that is called Films"):
            ask("Films")
    with pytest.raises(
        ServiceError, match="Nobody is ever asked about what is in Home Videos: it is home videos"
    ):
        service.video_lookup("Home Videos")
    reader = Service(roots=[tmp_path], read_only=True)
    reader.box_open(str(tmp_path / "Box"))
    assert len(reader.box_status()["video"]["vaults"]) == 2
    for ask in (reader.video_scan, reader.video_rebuild, reader.video_lookup):
        with pytest.raises(ReadOnlyError):
            ask("Music Videos")
    reader.close()


def test_a_reset_leaves_the_vaults(service: Service) -> None:
    before = service.box_status()["video"]
    service.box_reset()
    assert service.box_status()["video"] == before and len(before["vaults"]) == 2


def test_a_vault_that_someone_took_out_meanwhile(service: Service, tmp_path: Path) -> None:
    shutil.move(tmp_path / "Box" / "Video" / "Music Videos", tmp_path / "Music Videos")
    job = service._enqueue("video-scan", None, None, {"vault": "Music Videos"})
    done = service.wait(job["id"], 60)
    assert done["status"] == "failed" and "no vault that is called Music Videos" in done["error"]
