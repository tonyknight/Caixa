"""The Audio importer: qaudio vaults into `Audio/`, whole, by their names and types (Phase1-QaudioIntegration, D6 to
D10, R2 to R5)."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

import pytest
from qaudio import commands

from caixa import audio, dashboard
from caixa.audio import names
from caixa.box import Box
from caixa.collectors.audio import Audio
from caixa.collectors.base import Asks, Cancelled, Collector, Progress
from caixa.collectors.inputs import InputError
from caixa.service import Service, ServiceError


@pytest.fixture
def box(tmp_path: Path) -> Box:
    return Box.create(tmp_path / "box", "Our Family")


@pytest.fixture
def songs(audio_vaults: Path, tmp_path: Path) -> Path:
    shutil.copytree(audio_vaults / "Songs", tmp_path / "from" / "Songs")
    return tmp_path / "from" / "Songs"


def quiet(step: Progress) -> None:
    pass


def files(folder: Path) -> dict[str, bytes]:
    """All of it but what is made anew or is only momentary."""
    return {
        str(f.relative_to(folder)): f.read_bytes()
        for f in folder.rglob("*")
        if f.is_file() and f.suffix not in (".js", ".html") and f.name not in ("lock", "copied.json", "qaudio.db")
        and "logs" not in f.parts
    }  # fmt: skip


def test_it_is_an_importer_like_the_others() -> None:
    importer = Audio()
    assert isinstance(importer, Collector) and isinstance(importer, Asks)
    assert (importer.info.id, importer.info.name, importer.info.inputs) == (
        "audio",
        "Audio",
        ("folder",),
    )
    move = importer.info.options_schema["properties"]["move"]
    assert move["default"] is False and "cannot be undone" in move["description"]


def test_a_vault_says_its_name_and_type_before_anything_is_asked(
    box: Box, audio_vaults: Path
) -> None:
    asked = Audio().ask(audio_vaults / "Old Time Radio", box)
    about = commands.about(audio_vaults / "Old Time Radio")
    assert asked.about[0] == "Old Time Radio: a qaudio vault of spoken word."
    assert (
        f"{about.names} shows" in asked.about[1]
        and f"{about.recordings} episodes" in asked.about[1]
    )
    assert asked.about[2] == f"From {about.years[0]} to {about.years[1]}."
    assert list(asked.options_schema["properties"]) == ["name", "move", "workers"]
    assert asked.options_schema["properties"]["name"]["default"] == "Old Time Radio"
    assert Audio().ask(audio_vaults / "Songs", box).about[0] == "Songs: a qaudio vault of music."


def test_a_preview_says_what_would_come_and_writes_nothing(box: Box, audio_vaults: Path) -> None:
    before, there = files(box.root), files(audio_vaults)
    about = commands.about(audio_vaults / "Songs")
    said = Audio().preview(audio_vaults / "Songs", {}, box)
    assert (
        files(box.root) == before and files(audio_vaults) == there and not audio.root(box).exists()
    )
    assert said.items == about.recordings and not said.blocked and not said.warnings
    assert said.about[:2] == ["Songs: a qaudio vault of music.", f"{names.holds(about)}."]
    assert "2 playlists" in said.about[1] and said.about[-1].startswith("It takes ")
    assert said.first == str(about.years[0]) and said.last == str(about.years[1])
    moved = Audio().preview(audio_vaults / "Songs", {"move": True}, box)
    assert "cannot be undone" in moved.warnings[-1]


def test_a_vault_comes_in_whole_under_the_name_it_is_given(box: Box, audio_vaults: Path) -> None:
    source, was = files(audio_vaults / "Songs"), commands.recordings(audio_vaults / "Songs")
    told: list[Progress] = []
    result = Audio().run(box, audio_vaults / "Songs", {"name": "Music"}, told.append)
    music = audio.root(box) / "Music"
    assert audio.vaults(box) == [music] and files(audio_vaults / "Songs") == source
    assert result.inserted == len(was) and not result.originals_removed and not result.warnings
    came = files(music)
    led = came.pop(
        ".qaudio/names.yaml"
    ).decode()  # (the player leads back to the box: that is all it says more)
    assert (
        led.replace("  name: Our Family\n  link: ../../index.html\n", "")
        == source.pop(".qaudio/names.yaml").decode()
    )
    assert {
        name: came.get(name) for name in source
    } == source  # playlists, stars, plays, texts and settings too
    assert commands.recordings(music) == was and any(one.stars == 5 and one.plays for one in was)
    page = audio.root(box) / "index.html"  # above the vault, though it is the only one
    assert commands.page(audio.root(box)) == page
    assert '"vaults":["Music"]' in (audio.root(box) / ".qaudio" / "library.js").read_text(
        encoding="utf-8"
    )
    assert dashboard.recent(box)[0]["name"] == "Audio" and told[-1].current == told[-1].total
    assert "`Audio/`" in (box.root / "README.md").read_text(encoding="utf-8")


def test_a_name_that_is_taken_is_refused(box: Box, audio_vaults: Path) -> None:
    Audio().run(box, audio_vaults / "Songs", {"name": "Radio"}, quiet)
    radio = audio_vaults / "Old Time Radio"
    for name in ("Radio", "radio"):
        said = Audio().preview(radio, {"name": name}, box)
        assert (
            f"another vault called {name} already" in said.blocked
            and "spoken word" in said.about[0]
        )
        with pytest.raises(InputError, match="Nothing was brought in"):
            Audio().run(box, radio, {"name": name}, quiet)
    assert [one.name for one in audio.vaults(box)] == ["Radio"]
    for name, why in (
        (" .", "begin or end"),
        ("AC/DC", "cannot have /"),
        (".x", "begin or end"),
        ("x" * 101, "too long"),
    ):
        with pytest.raises(InputError, match=why):
            Audio().preview(radio, {"name": name}, box)
    Audio().run(box, radio, {}, quiet)
    shutil.copytree(radio, box.root.parent / "Radio")
    config = (
        box.root.parent / "Radio" / ".qaudio" / "vault.yaml"
    )  # another vault, with a name that is taken
    config.write_text(
        config.read_text().replace(commands.about(radio).id, "1" * 32), encoding="utf-8"
    )
    asked = Audio().ask(box.root.parent / "Radio", box).options_schema
    assert asked["required"] == ["name"] and "default" not in asked["properties"]["name"]
    assert "another vault that is called Radio" in asked["properties"]["name"]["description"]


def test_the_very_vault_again_adds_only_its_new_songs(box: Box, songs: Path) -> None:
    Audio().run(box, songs, {"name": "Music"}, quiet)
    before = commands.about(audio.root(box) / "Music")
    asked = Audio().ask(songs, box)
    assert (
        "name" not in asked.options_schema["properties"]
        and "move" not in asked.options_schema["properties"]
    )
    assert (
        "very vault already (Audio/Music)" in asked.about[-1] and "do not come" in asked.about[-1]
    )
    again = Audio().preview(songs, {}, box)
    assert again.items == 0 and f"{before.recordings:,} there already" in again.warnings[0]
    old = next(songs.rglob("recording 14.mp3"), None) or next(songs.rglob("*.mp3"))
    fresh = old.with_name("one more.mp3")
    data = bytearray(old.read_bytes())
    data[-60:-20] = b"another sound, as far as bytes tell it..."[:40]
    fresh.write_bytes(bytes(data))
    said = Audio().preview(songs, {}, box)
    assert said.items == 1
    result = Audio().run(box, songs, {}, quiet)
    assert result.inserted == 1 and result.unchanged == before.recordings
    assert commands.about(audio.root(box) / "Music").recordings == before.recordings + 1
    with pytest.raises(InputError, match="copied, not moved"):
        Audio().run(box, songs, {"move": True}, quiet)


def test_a_folder_with_several_vaults_brings_all_of_them(box: Box, audio_vaults: Path) -> None:
    asked = Audio().ask(audio_vaults, box)
    assert "name" not in asked.options_schema["properties"] and asked.about[0].startswith(
        "2 qaudio vaults"
    )
    assert "of spoken word" in asked.about[1] and "of music" in asked.about[2]
    said = Audio().preview(audio_vaults, {}, box)
    many = sum(commands.about(one).recordings for one in audio.within(audio_vaults))
    assert said.items == many and said.about[-1].startswith("They take")
    told: list[Progress] = []
    assert Audio().run(box, audio_vaults, {}, told.append).inserted == many
    assert [one.name for one in audio.vaults(box)] == ["Old Time Radio", "Songs"]
    assert {step.message.split(":")[0] for step in told if step.stage == "importing"} == {
        "Old Time Radio",
        "Songs",
    }
    with pytest.raises(InputError, match="point at its own folder"):
        Audio().preview(audio_vaults, {"name": "All"}, box)


def test_a_move_and_what_cannot_be_moved(
    box: Box, songs: Path, audio_family: Any, tmp_path: Path
) -> None:
    result = Audio().run(box, songs, {"move": True}, quiet)
    assert not songs.exists() and result.originals_removed == result.inserted
    kept = tmp_path / "kept elsewhere"
    shutil.copytree(audio_family.music, kept)
    (kept / "iTunes Library.itl").write_text("its own", encoding="utf-8")
    commands.use_in_place(kept)
    assert "move" not in Audio().ask(kept, box).options_schema["properties"]
    assert any("Another program keeps" in line for line in Audio().preview(kept, {}, box).about)
    with pytest.raises(InputError, match="copied, not moved"):
        Audio().preview(kept, {"move": True}, box)
    Audio().run(box, kept, {}, quiet)
    assert not (audio.root(box) / kept.name / "iTunes Library.itl").exists()


def test_without_room_it_says_first_what_it_found(
    box: Box, songs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from qaudio import whole

    little = shutil.disk_usage(box.root)._replace(free=5000)
    monkeypatch.setattr(whole.shutil, "disk_usage", lambda _: little)
    said = Audio().preview(songs, {}, box)
    assert said.about[0] == "Songs: a qaudio vault of music." and said.items
    assert "not enough room" in said.blocked and "needs none" in said.blocked
    assert not Audio().preview(songs, {"move": True}, box).blocked
    monkeypatch.setattr(whole, "_same_disk", lambda *_: False)
    assert "needs none" not in Audio().preview(songs, {}, box).blocked
    with pytest.raises(InputError, match="not enough room"):
        Audio().run(box, songs, {}, quiet)


def test_stopped_it_goes_on_from_there(box: Box, songs: Path) -> None:
    def stop(step: Progress) -> None:
        if step.stage == "importing" and step.current > 5:
            raise Cancelled()

    with pytest.raises(Cancelled):
        Audio().run(box, songs, {"workers": 1}, stop)
    assert not audio.there(box) and (audio.root(box) / "Songs").is_dir()
    came = {
        name: (audio.root(box) / "Songs" / name).stat().st_ino
        for name in files(audio.root(box) / "Songs")
    }
    Audio().run(box, songs, {}, quiet)
    assert audio.there(box)
    assert {name: (audio.root(box) / "Songs" / name).stat().st_ino for name in came} == came


def test_through_the_service(tmp_path: Path, audio_vaults: Path) -> None:
    service = Service(roots=[tmp_path])
    service.box_create(str(tmp_path / "Box"), name="Our box", owner="Maria Costa")
    [described] = [one for one in service.collectors_list() if one["id"] == "audio"]
    assert described["asks"] and not [
        one for one in service.collectors_list() if one["asks"] and one["id"] not in ("audio", "obsidian", "photos", "video")
    ]
    asked = service.import_ask("audio", str(audio_vaults / "Songs"))
    assert asked["options_schema"]["properties"]["name"]["default"] == "Songs"
    assert service.import_ask("photos", str(tmp_path))["options_schema"]["properties"]["move"]
    with pytest.raises(ServiceError, match="That is in this box already"):
        (tmp_path / "Box" / "Audio").mkdir()
        service.import_ask("audio", str(tmp_path / "Box" / "Audio"))
    with pytest.raises(ServiceError, match="There is no folder"):
        service.import_ask("audio", str(tmp_path / "nowhere"))
    done = service.wait(service.import_start("audio", str(audio_vaults), {})["id"], 60)
    assert done["status"] == "done", done["error"]
    assert done["result"]["warnings"] == []
    # nobody in the vaults became an identity, nor a name to match
    assert [one["name"] for one in service.people_list()["people"]] == ["Maria Costa"]
    service.close()
