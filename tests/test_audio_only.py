"""A box with audio and nothing else is a whole box (Phase1-QaudioIntegration, D19)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterator

import pytest
from qaudio import commands

from caixa import audio
from caixa.audio import pages
from caixa.documents.view import chattrs_index
from caixa.service import Service
from fixtures import family


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
    yield made
    made.close()


def take(service: Service, collector: str, source: Path) -> None:
    done = service.wait(service.import_start(collector, str(source), {})["id"], 300)
    assert done["status"] == "done" and not done["result"]["warnings"], done["error"]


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


def test_audio_alone_has_the_whole_index(
    service: Service, audio_vaults: Path, tmp_path: Path
) -> None:
    box = tmp_path / "Box"
    before = files(box)
    assert service.box_status()["audio"] is None
    take(service, "audio", audio_vaults)
    page = index(box)
    assert (
        chattrs_index(service.box)
        and '<nav class="sidebar"' in page
        and 'class="find-input"' in page
    )
    assert (box / ".data" / "find-1.js").is_file()
    assert len(re.findall(r'<a class="ov-box ov-source"', page)) == 1  # (one card for both vaults)
    assert not re.findall(r'<a class="tile"', page)
    # It is not said to be empty, and it says over how many years it goes.
    dashboard = page.split('<div class="ov-totals">', 1)[1].split("<h2", 1)[0]
    assert "empty" not in page.split('<div class="brand">', 1)[1].split("</div>", 1)[0] + dashboard
    assert re.findall(r'<span class="k">([^<]*)</span>', dashboard)[:6] == [
        "items",
        "identities",
        "on disk",
        "years",
        "Across the years",
        "Audio",
    ]
    said = service.box_status()["audio"]["vaults"]
    songs = commands.about(box / "Audio" / "Songs")
    assert [one["name"] for one in said] == ["Old Time Radio", "Songs"]
    assert said[1] == {
        "name": "Songs", "type": "music", "count": songs.recordings, "missing": 0,
        "looks_up": True, "size": pages.size(songs.bytes),
        "holds": f"{songs.names} artists, {songs.albums} albums, {songs.recordings} songs and {songs.playlists} playlists",
    }  # fmt: skip
    # And nothing of it is left once the import is undone.
    undo_it(service)
    assert files(box) == before


def test_messages_that_come_later_join_it(
    service: Service, audio_vaults: Path, fixture_family: Any, tmp_path: Path
) -> None:
    box = tmp_path / "Box"
    take(service, "audio", audio_vaults / "Songs")
    alone = index(box)
    take(
        service,
        "whatsapp",
        fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt",
    )
    page = index(box)
    assert (
        'class="tile"' in page
        and "Across the years" in page
        and "Audio/index.html#vault=Songs" in page
    )
    undo_it(service)
    drop = re.compile(r'<div class="ov-box"><span class="k">Recently added.*?</div></div>', re.S)
    assert drop.sub("", index(box)) == drop.sub("", alone)


def test_a_reset_keeps_the_vaults_and_the_way_to_them(
    service: Service, audio_vaults: Path, fixture_family: Any, tmp_path: Path
) -> None:
    box = tmp_path / "Box"
    take(service, "audio", audio_vaults)
    take(
        service,
        "whatsapp",
        fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt",
    )
    before = {name: text for name, text in files(box).items() if name.startswith("Audio/")}
    service.box_reset()
    assert {name: text for name, text in files(box).items() if name.startswith("Audio/")} == before
    assert chattrs_index(service.box) and "Audio/index.html#vault=Songs" in index(box)
    assert 'class="tile"' not in index(box) and len(audio.vaults(service._require_box())) == 2
    service.box_open(str(box))  # opened again, nothing waits to be drawn
    assert not [job for job in service.jobs_list() if job["status"] in ("queued", "running")]


def test_a_vault_with_a_broken_database_is_said_to_be_there(
    service: Service, audio_vaults: Path, tmp_path: Path
) -> None:
    take(service, "audio", audio_vaults / "Songs")
    (tmp_path / "Box" / "Audio" / "Songs" / ".qaudio" / "data" / "qaudio.db").write_bytes(
        b"no database" * 100
    )
    assert service.box_status()["audio"] == {
        "vaults": [
            {
                "name": "Songs",
                "type": None,
                "count": None,
                "holds": None,
                "size": None,
                "looks_up": False,
            }
        ]
    }
