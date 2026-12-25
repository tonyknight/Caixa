"""Looking after the photos from Settings (Phase1-QfotoIntegration, D8): scan, rebuild, maps."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest
from PIL import Image
from photo_family import Family

from caixa.service import ReadOnlyError, Service, ServiceError


@pytest.fixture
def service(tmp_path: Path, photo_family: Family) -> Iterator[Service]:
    from qfoto import commands

    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    folder = tmp_path / "from the camera"
    folder.mkdir()
    for name in ("bridge.jpg", *(f"face {number}.jpg" for number in range(2, 8))):
        (file,) = photo_family.folder.rglob(name)
        shutil.copy2(file, folder / file.name)
    commands.take_in(tmp_path / "Box" / "Photos", folder)
    yield made
    made.close()


def _done(service: Service, job: dict[str, Any]) -> dict[str, Any]:
    done = service.wait(job["id"], 120)
    assert done["status"] == "done", done["error"]
    return dict(done["result"])


def test_a_scan_finds_what_changed_and_the_box_follows(service: Service, tmp_path: Path) -> None:
    box = tmp_path / "Box"
    before = service.box_status()["photos"]["count"]
    Image.new("RGB", (64, 48), "teal").save(box / "Photos" / "added by hand.jpg")
    next((box / "Photos").glob("[12]*/**/*.jpg")).unlink()
    found = _done(service, service.photos_scan())
    assert found["photos"]["added"] == 1 and found["photos"]["missing"] == 1
    assert service.box_status()["photos"] == {"count": before}
    index = (box / "index.html").read_text(encoding="utf-8")
    assert f'href="Photos/index.html"><span class="dot c-out"></span>Photos <span class="n">{before}</span></a>' in index


def test_a_broken_database_is_made_again(service: Service, tmp_path: Path) -> None:
    before = service.box_status()["photos"]["count"]
    (tmp_path / "Box/Photos/.qfoto/data/qfoto.db").write_bytes(b"no database at all" * 100)
    assert service.box_status()["photos"] == {"count": None}
    found = _done(service, service.photos_rebuild())
    assert found["photos"]["added"] == before == service.box_status()["photos"]["count"]


def test_the_maps_are_fetched_again(service: Service, monkeypatch: pytest.MonkeyPatch) -> None:
    from qfoto import commands

    asked: list[dict[str, Any]] = []
    monkeypatch.setattr(commands, "maps", lambda root, **how: asked.append({"root": root, **how}))
    _done(service, service.photos_maps())
    assert len(asked) == 1 and asked[0]["again"] is True and asked[0]["workers"] >= 1


def test_maps_without_a_network_are_a_failure_that_says_so(service: Service) -> None:
    done = service.wait(service.photos_maps()["id"], 60)
    assert done["status"] == "failed" and "could not be downloaded" in done["error"]


def test_each_says_where_it_is_and_can_be_stopped(service: Service) -> None:
    from caixa.collectors.base import Cancelled, Progress
    from caixa.photos import upkeep

    box = service._require_box()
    for drawn in ("thumbs", "faces"):  # (so that there is something to draw)
        shutil.rmtree(box.root / "Photos/.qfoto" / drawn)
    told: list[Progress] = []
    upkeep.run(box, "photos-rebuild", told.append)
    assert list(dict.fromkeys(step.stage for step in told)) == ["scanning", "thumbnails", "faces"]
    assert told[1].total and told[1].total >= 6

    def stop(step: Progress) -> None:
        if step.current:
            raise Cancelled

    count = service.box_status()["photos"]
    with pytest.raises(Cancelled):
        upkeep.run(box, "photos-rebuild", stop)
    assert service.box_status()["photos"] == count  # the database there was is as it was


def test_only_a_box_with_photos_that_can_be_changed_has_them(tmp_path: Path, service: Service) -> None:
    other = Service(roots=[tmp_path])
    other.box_create(str(tmp_path / "Other"), name="Another", owner="Maria Costa")
    assert other.box_status()["photos"] is None
    for ask in (other.photos_scan, other.photos_rebuild, other.photos_maps):
        with pytest.raises(ServiceError, match="no photos yet"):
            ask()
    other.close()
    reader = Service(roots=[tmp_path], read_only=True)
    reader.box_open(str(tmp_path / "Box"))
    assert reader.box_status()["photos"]["count"]
    for ask in (reader.photos_scan, reader.photos_rebuild, reader.photos_maps):
        with pytest.raises(ReadOnlyError):
            ask()
    reader.close()


def test_a_job_waits_for_what_has_the_library_for_a_moment(service: Service, tmp_path: Path) -> None:
    """A rename, or an album changed in the gallery, has it for a moment: a job that begins just then goes on."""
    import threading
    import time

    from qfoto.library import Library

    more = tmp_path / "more"
    more.mkdir()
    Image.new("RGB", (64, 48), "olive").save(more / "olive.jpg")
    for start in (service.photos_scan, lambda: service.import_start("photos", str(more), {})):
        has, begun = threading.Event(), threading.Event()

        def something_else() -> None:
            with Library.open(tmp_path / "Box" / "Photos"):
                has.set()
                begun.wait(20)
                time.sleep(1)

        other = threading.Thread(target=something_else)
        other.start()
        assert has.wait(20)
        job = start()
        begun.set()
        _done(service, job)
        other.join()


def test_a_job_does_not_wait_for_ever(service: Service, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from qfoto.library import Library

    from caixa import photos

    monkeypatch.setattr(photos, "PATIENCE", 0.3)
    with Library.open(tmp_path / "Box" / "Photos"):
        done = service.wait(service.photos_scan()["id"], 60)
    assert done["status"] == "failed" and "Try again when it is done" in done["error"]
