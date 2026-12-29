"""The Video importer: qvideo vaults into `Video/`, whole, by their names and purposes (Istanbul/QVideo, D32, R17)."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from qvideo import commands

from caixa import dashboard, video
from caixa.box import Box
from caixa.collectors.base import Asks, Cancelled, Collector, Progress
from caixa.collectors.inputs import InputError
from caixa.collectors.video import Video
from caixa.service import Service


@pytest.fixture
def box(tmp_path: Path) -> Box:
    return Box.create(tmp_path / "box", "Our Family")


def quiet(step: Progress) -> None:
    pass


def files(folder: Path) -> dict[str, bytes]:
    """All of it but what is made anew or is only momentary."""
    return {
        str(f.relative_to(folder)): f.read_bytes()
        for f in folder.rglob("*")
        if f.is_file() and f.suffix not in (".js", ".html") and f.name not in ("lock", "copied.json", "qvideo.db")
        and "logs" not in f.parts
    }  # fmt: skip


def test_it_is_an_importer_like_the_others() -> None:
    importer = Video()
    assert isinstance(importer, Collector) and isinstance(importer, Asks)
    assert (importer.info.id, importer.info.name, importer.info.inputs) == (
        "video",
        "Video",
        ("folder",),
    )
    assert importer.info.options_schema["properties"]["move"]["default"] is False
    assert "No file is renamed" in importer.info.how_to_export


def test_a_vault_says_its_name_and_purpose_before_anything_is_asked(
    box: Box, video_vaults: Path
) -> None:
    asked = Video().ask(video_vaults / "Home Videos", box)
    about = commands.about(video_vaults / "Home Videos")
    assert asked.about[0] == "Home Videos: a qvideo vault of home videos."
    assert f"{about.videos} videos" in asked.about[1] and f"{about.people} people" in asked.about[1]
    assert asked.about[2] == f"From {about.years[0]} to {about.years[1]}."
    assert list(asked.options_schema["properties"]) == ["name", "move", "workers"]
    music = Video().ask(video_vaults / "Music Videos", box)
    assert music.about[0] == "Music Videos: a qvideo vault of entertainment."
    assert "artists and" in music.about[1]


def test_a_vault_comes_in_whole_with_what_a_person_did(box: Box, video_vaults: Path) -> None:
    there = video_vaults / "Home Videos"
    source, was, about = files(there), commands.videos(there), commands.about(there)
    said = Video().preview(there, {}, box)
    assert not video.root(box).exists() and said.items == about.videos and not said.blocked
    assert said.about[-1].startswith("It takes ") and said.first == str(about.years[0])
    told: list[Progress] = []
    result = Video().run(box, there, {"name": "Our Films"}, told.append)
    films = video.root(box) / "Our Films"
    assert video.vaults(box) == [films] and files(there) == source and not result.warnings
    assert result.inserted == len(was) and not result.originals_removed
    came = files(films)
    assert came.pop(
        ".qvideo/people.json"
    )  # (the page leads back to the box: that is all it has more)
    assert came == source and commands.videos(films) == was
    assert any(one.stars == 5 and one.plays for one in was)
    page = video.root(box) / "index.html"  # above the vault, though it is the only one
    assert commands.page(video.root(box)) == page
    library = (video.root(box) / ".qvideo" / "library.js").read_text(encoding="utf-8")
    assert '"vaults":["Our Films"]' in library
    # how far it is, is said in bytes, as one film can be longer than a hundred others
    copied = [step for step in told if step.stage == "copying"]
    assert copied[-1].total == copied[-1].current and "MB of" in copied[-1].message + " MB of"
    assert dashboard.recent(box)[0]["name"] == "Video"
    assert "`Video/`" in (box.root / "README.md").read_text(encoding="utf-8")


def test_a_name_that_is_taken_is_refused(box: Box, video_vaults: Path) -> None:
    Video().run(box, video_vaults / "Home Videos", {"name": "Films"}, quiet)
    said = Video().preview(video_vaults / "Music Videos", {"name": "films"}, box)
    assert "another vault called films already" in said.blocked and said.items
    with pytest.raises(InputError, match="Nothing was brought in"):
        Video().run(box, video_vaults / "Music Videos", {"name": "films"}, quiet)
    assert [one.name for one in video.vaults(box)] == ["Films"]


def test_a_folder_with_several_vaults_brings_all_of_them_and_again_only_what_is_new(
    box: Box, video_vaults: Path, video_family: object, tmp_path: Path
) -> None:
    mine = tmp_path / "Mine"
    shutil.copytree(video_vaults, mine)
    asked = Video().ask(mine, box)
    assert asked.about[0].startswith("2 qvideo vaults") and "of home videos" in asked.about[1]
    many = sum(commands.about(one).videos for one in video.within(mine))
    assert Video().preview(mine, {}, box).items == many
    assert Video().run(box, mine, {}, quiet).inserted == many
    assert [one.name for one in video.vaults(box)] == ["Home Videos", "Music Videos"]
    asked = Video().ask(mine / "Home Videos", box)
    assert "very vault already (Video/Home Videos)" in asked.about[-1]
    assert "move" not in asked.options_schema["properties"]
    from video_family import film

    film(mine / "Home Videos" / "2025" / "(2025-07-21) 20-26-47 [Ana Cruz].mp4", "avc", 90, 1)
    said = Video().preview(mine / "Home Videos", {}, box)
    assert said.items == 1
    result = Video().run(box, mine / "Home Videos", {}, quiet)
    assert result.inserted == 1
    new = video.root(box) / "Home Videos" / "2025" / "(2025-07-21) 20-26-47 [Ana Cruz].mp4"
    assert new.is_file()
    [one] = [one for one in commands.videos(video.root(box) / "Home Videos") if one.date == "2025-07-21"]  # fmt: skip
    assert one.still and (video.root(box) / "Home Videos" / one.still).is_file()


def test_a_move_and_what_cannot_be_moved(
    box: Box, video_vaults: Path, video_family: object, tmp_path: Path
) -> None:
    shutil.copytree(video_vaults / "Music Videos", tmp_path / "Mine")
    result = Video().run(box, tmp_path / "Mine", {"move": True}, quiet)
    assert not (tmp_path / "Mine").exists() and result.originals_removed == result.inserted
    kept = tmp_path / "Kept"
    shutil.copytree(video_family.home, kept)  # type: ignore[attr-defined]
    commands.use_in_place(kept, purpose="home")
    assert "move" not in Video().ask(kept, box).options_schema["properties"]
    with pytest.raises(InputError, match="copied, not moved"):
        Video().preview(kept, {"move": True}, box)


def test_without_room_it_says_first_what_it_found(
    box: Box, video_vaults: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from qvideo import whole

    little = shutil.disk_usage(box.root)._replace(free=5000)
    monkeypatch.setattr(whole.shutil, "disk_usage", lambda _: little)
    said = Video().preview(video_vaults / "Home Videos", {}, box)
    assert said.items and "not enough room" in said.blocked and "needs none" in said.blocked
    assert not Video().preview(video_vaults / "Home Videos", {"move": True}, box).blocked


def test_stopped_it_goes_on_from_there(box: Box, video_vaults: Path) -> None:
    def stop(step: Progress) -> None:
        if step.stage == "copying" and step.current > 0:
            raise Cancelled()

    with pytest.raises(Cancelled):
        Video().run(box, video_vaults / "Home Videos", {"workers": 1}, stop)
    assert not video.there(box)
    Video().run(box, video_vaults / "Home Videos", {}, quiet)
    was = commands.about(video_vaults / "Home Videos").videos
    assert commands.about(video.root(box) / "Home Videos").videos == was


def test_through_the_service_no_artist_becomes_an_identity(
    tmp_path: Path, video_vaults: Path
) -> None:
    service = Service(roots=[tmp_path])
    service.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    [described] = [one for one in service.collectors_list() if one["id"] == "video"]
    assert described["asks"] and described["name"] == "Video"
    done = service.wait(
        service.import_start("video", str(video_vaults / "Music Videos"), {})["id"], 60
    )
    assert done["status"] == "done", done["error"]
    assert done["result"]["warnings"] == []
    assert [one["name"] for one in service.people_list()["people"]] == ["Maria Costa"]
    service.close()
