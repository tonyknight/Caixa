"""An artist in the audio and in the videos: linked both ways, and what is known of them is asked once (Istanbul/QVideo, D37)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Iterator

import pytest
from qaudio import commands as qaudio
from qvideo import commands as qvideo

from caixa.service import Service
from fixtures import family

BOTH = "The Paper Lanterns"


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
    yield made
    made.close()


def take(service: Service, collector: str, source: Path) -> None:
    done = service.wait(service.import_start(collector, str(source), {})["id"], 300)
    others = [said for said in done["result"]["warnings"] if "Names to match" not in said]
    assert done["status"] == "done" and not others, done


def heard(box: Path) -> Any:
    return next(one for one in qaudio.everyone(box / "Audio" / "Songs") if one.name == BOTH)


def seen(box: Path) -> Any:
    return next(one for one in qvideo.artists(box / "Video" / "Music Videos") if one.name == BOTH)


def test_each_leads_to_the_other_and_back_again(
    service: Service, audio_vaults: Path, video_vaults: Path, tmp_path: Path
) -> None:
    box = tmp_path / "Box"
    take(service, "audio", audio_vaults)
    assert heard(box).pages == ()
    qaudio.write_links(
        box / "Audio" / "Songs",
        {BOTH: ["https://one.example/"]},
        qaudio.Back("Our box", "../../index.html"),
    )
    take(service, "video", video_vaults)
    to_videos = "../../Video/index.html#vault=Music%20Videos&artist=The%20Paper%20Lanterns"
    to_songs = "../../Audio/index.html#vault=Songs&artist=The%20Paper%20Lanterns"
    assert heard(box).pages == ("https://one.example/", to_videos)
    assert seen(box).pages == (to_songs,)
    assert (
        box / "Audio" / "Songs" / to_videos.partition("#")[0]
    ).resolve() == box / "Video" / "index.html"
    # Nobody else has a link, and the way back is still there.
    others = [one for one in qaudio.everyone(box / "Audio" / "Songs") if one.name != BOTH]
    known = {one.key for one in qvideo.artists(box / "Video" / "Music Videos")}
    assert all(bool(one.pages) == (one.key in known and "artist" in one.roles) for one in others)
    manifest = (box / "Audio/Songs/.qaudio/page/data/manifest.js").read_text(encoding="utf-8")
    assert '"back":{"name":"Our box"' in manifest
    # It is Caixa that wrote them, and nobody else: an undo says of nothing that a person did it.
    assert service.import_undo_info()["since"] == []
    before = (box / "Audio/Songs/.qaudio/names.yaml").stat().st_mtime_ns
    service.wait(service._refresh_job("pages")["id"], 300)
    assert (box / "Audio/Songs/.qaudio/names.yaml").stat().st_mtime_ns == before
    # When the videos go, the link to them goes, and the person's own stays.
    done = service.wait(service.import_undo()["id"], 300)
    assert done["status"] == "done", done["error"]
    assert heard(box).pages == ("https://one.example/",)


def test_what_qaudio_found_out_is_not_asked_again(
    service: Service, audio_vaults: Path, video_vaults: Path, tmp_path: Path
) -> None:
    box, songs = tmp_path / "Box", tmp_path / "Songs"
    shutil.copytree(audio_vaults / "Songs", songs)
    folder = songs / ".qaudio" / "found" / "artists"
    folder.mkdir(parents=True, exist_ok=True)
    key = next(one.key for one in qaudio.everyone(songs) if one.name == BOTH)
    (folder / f"{key}.json").write_text(json.dumps({
        "version": 1, "kind": "artist", "name": BOTH, "key": key, "asked_at": "2026-12-01T10:00:00Z", "asked_as": None, "albums": {},
        "state": "found", "by": "songs", "language": "en", "wikidata": "Q1",
        "text": {"text": "They were a band.", "language": "en", "title": BOTH, "link": "https://en.wikipedia.org/wiki/X"},
    }), encoding="utf-8")  # fmt: skip
    take(service, "audio", songs)
    take(service, "video", video_vaults)
    vault = box / "Video" / "Music Videos"
    assert "They were a band." in (vault / BOTH / "about.md").read_text(encoding="utf-8")
    assert BOTH not in [one.name for one in qvideo.missing(vault) if one.text]
