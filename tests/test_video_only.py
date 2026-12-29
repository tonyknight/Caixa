"""A box with videos and nothing else is a whole box (Istanbul/QVideo, R19)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa import video
from caixa.documents.view import chattrs_index
from caixa.service import Service
from fixtures import family

commands = pytest.importorskip("qvideo.commands")


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
    yield made
    made.close()


def take(service: Service, collector: str, source: Path) -> None:
    done = service.wait(service.import_start(collector, str(source), {})["id"], 300)
    assert done["status"] == "done", done["error"]
    said = done["result"]["warnings"]
    assert not [one for one in said if "Names to match" not in one]


def undo_it(service: Service) -> None:
    done = service.wait(service.import_undo()["id"], 300)
    assert done["status"] == "done", done["error"]


def index(box: Path) -> str:
    return (box / "index.html").read_text(encoding="utf-8")


def files(box: Path) -> dict[str, bytes]:
    return {
        one.relative_to(box).as_posix(): one.read_bytes()
        for one in box.rglob("*")
        if one.is_file() and ".caixa" not in one.relative_to(box).parts
    }


def tiles(page: str) -> list[str]:
    return re.findall(r'<a class="tile".*?<span class="name">([^<]*)</span>', page, re.S)


def chat(fixture_family: Any) -> Path:
    return Path(fixture_family.paths["whatsapp"]) / "WhatsApp Chat - Ana Costa" / "_chat.txt"


def whole(service: Service, page: str) -> None:
    """The index has all that one of a box with messages has, and is not said to be empty."""
    box = service._require_box()
    assert chattrs_index(box) and '<nav class="sidebar"' in page and 'class="find-input"' in page
    assert (box.root / ".data" / "find-1.js").is_file()
    dashboard = page.split('<div class="ov-totals">', 1)[1].split("<h2", 1)[0]
    assert "empty" not in page.split('<div class="brand">', 1)[1].split("</div>", 1)[0] + dashboard
    assert len(re.findall(r'<a class="ov-box ov-source"', page)) == 1  # (one card for all vaults)
    keys = re.findall(r'<span class="k">([^<]*)</span>', dashboard)
    assert keys[:6] == ["items", "identities", "on disk", "years", "Across the years", "Video"]


def test_home_videos_alone_have_the_whole_index_and_peoples_pages(
    service: Service, video_vaults: Path, tmp_path: Path
) -> None:
    box = tmp_path / "Box"
    before = files(box)
    assert service.box_status()["video"] is None
    take(service, "video", video_vaults)
    page = index(box)
    whole(service, page)
    # Everyone in them is somebody of the box: with a tile, a page of their own, and found in the find box.
    people = {one.name for one in commands.read_people(box / "Video" / "Home Videos").people}
    assert people and set(tiles(page)) == people
    found = "".join(one.read_text(encoding="utf-8") for one in (box / ".data").glob("find-*.js"))
    for name in people:
        assert (box / "People" / name / f"{name}.html").is_file()
        assert (
            json.dumps(name, ensure_ascii=False)[1:-1] in found or json.dumps(name)[1:-1] in found
        )
    # And nothing of it is left once the import is undone.
    undo_it(service)
    assert files(box) == before


def test_entertainment_alone_has_the_whole_index_and_nobody(
    service: Service, video_vaults: Path, tmp_path: Path
) -> None:
    box = tmp_path / "Box"
    before = files(box)
    take(service, "video", video_vaults / "Music Videos")
    page = index(box)
    whole(service, page)
    assert not tiles(page) and not [name for name in files(box) if name.startswith("People/")]
    assert "Video/index.html#vault=Music%20Videos" in page
    undo_it(service)
    assert files(box) == before


def test_messages_that_come_later_join_them(
    service: Service, video_vaults: Path, fixture_family: Any, tmp_path: Path
) -> None:
    box = tmp_path / "Box"
    take(service, "video", video_vaults / "Home Videos")
    alone = index(box)
    take(service, "whatsapp", chat(fixture_family))
    page = index(box)
    assert set(tiles(alone)) < set(tiles(page)) and family.ANA.name in tiles(page)
    assert "Across the years" in page and "Video/index.html#vault=Home%20Videos" in page
    undo_it(service)
    drop = re.compile(r'<div class="ov-box"><span class="k">Recently added.*?</div></div>', re.S)
    assert drop.sub("", index(box)) == drop.sub("", alone)


def test_a_reset_keeps_the_vaults_and_the_way_to_them(
    service: Service, video_vaults: Path, fixture_family: Any, tmp_path: Path
) -> None:
    box = tmp_path / "Box"
    take(service, "video", video_vaults)
    alone = tiles(index(box))
    take(service, "whatsapp", chat(fixture_family))
    before = {name: text for name, text in files(box).items() if name.endswith(".mp4")}
    service.box_reset()
    assert {name: text for name, text in files(box).items() if name.endswith(".mp4")} == before
    assert chattrs_index(service.box) and "Video/index.html#vault=Music%20Videos" in index(box)
    assert tiles(index(box)) == alone and len(video.vaults(service._require_box())) == 2
    service.box_open(str(box))  # opened again, nothing waits to be drawn
    assert not [job for job in service.jobs_list() if job["status"] in ("queued", "running")]


def test_a_vault_with_a_broken_database_is_said_to_be_there(
    service: Service, video_vaults: Path, tmp_path: Path
) -> None:
    take(service, "video", video_vaults / "Music Videos")
    data = tmp_path / "Box" / "Video" / "Music Videos" / ".qvideo" / "data"
    (data / "qvideo.db").write_bytes(b"no database" * 100)
    said = {"name": "Music Videos", "type": None, "count": None, "holds": None, "size": None}
    assert service.box_status()["video"] == {"vaults": [{**said, "looks_up": False}]}
    done = service.wait(service._refresh_job("all")["id"], 120)
    assert done["status"] == "done", done["error"]
    assert "Video/index.html#vault=Music%20Videos" in index(tmp_path / "Box")
