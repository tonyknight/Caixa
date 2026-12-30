"""Looking up the artists of music videos, beside the other jobs (Istanbul/QVideo, D16, D39)."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterator

import pytest

from caixa.service import Service, ServiceError
from caixa.vaults import upkeep
from fixtures import family
from home_videos import videos

commands = pytest.importorskip("qvideo.commands")

from qvideo.lookup import asking  # noqa: E402

import made_up_video_sources as made_up  # noqa: E402

FOLDER = {"into": "new:entertainment", "name": "Music Videos"}
CLIPS = (
    "[The Paper Lanterns] [Night Ferry] [1976].mp4",
    "[Ana Reis] [Ropes] [1998].mp4",
    "[Olle Brandt] [Tapes].mp4",
)


class Sources(made_up.MadeUp):
    """MusicBrainz answers only so many questions, and then waits."""

    def __init__(self) -> None:
        super().__init__()
        self._go, self._left = threading.Condition(), 10**6

    def answer_only(self, many: int) -> None:
        with self._go:
            self._left = many
            self._go.notify_all()

    def _musicbrainz(self, path: str, given: dict[str, str]) -> Any:
        with self._go:
            self._go.wait_for(lambda: self._left > 0, 60)
            self._left -= 1
        return super()._musicbrainz(path, given)


@pytest.fixture
def sources(monkeypatch: pytest.MonkeyPatch) -> Iterator[Sources]:
    number, album = made_up.number, made_up.album
    page = made_up.link("wikidata", "https://www.wikidata.org/wiki/Q11")
    band = made_up.Artist(
        number(1, 1), "The Paper Lanterns", [album(1, "Night Ferry")], relations=[page]
    )
    ana = made_up.Artist(number(1, 2), "Ana Reis", [album(2, "Ropes")])
    olle = made_up.Artist(number(1, 3), "Olle Brandt", [album(3, "Tapes")])
    with Sources() as made:
        made.add(band, ana, olle)
        made.songs += [
            made_up.sung("Night Ferry", band),
            made_up.sung("Ropes", ana),
            made_up.sung("Tapes", olle),
        ]
        made.entities["Q11"] = {"labels": {}, "pages": {"enwiki": "The Paper Lanterns"}}
        made.articles["en", "The Paper Lanterns"] = "They were a band."
        monkeypatch.setattr(asking, "SOURCES", made.sources)
        yield made
        made.answer_only(10**6)


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
    yield made
    made.close()


@pytest.fixture
def clips(tmp_path: Path) -> Path:
    return videos(tmp_path / "clips", *CLIPS)


def finish(service: Service, job: dict[str, Any], status: str = "done") -> dict[str, Any]:
    done = service.wait(job["id"], 120)
    assert done["status"] == status, done["error"] or done["status"]
    return done


def take(service: Service, collector: str, source: Path, options: dict[str, Any]) -> dict[str, Any]:
    return dict(finish(service, service.import_start(collector, str(source), options))["result"])


def until(true: Callable[[], Any]) -> None:
    end = time.monotonic() + 30
    while not true():
        assert time.monotonic() < end
        time.sleep(0.02)


def the_job(service: Service, kind: str = "video-lookup") -> dict[str, Any]:
    return next(job for job in service.jobs_list() if job["kind"] == kind)


def test_it_begins_by_itself_after_a_plain_folder(
    service: Service, sources: Sources, clips: Path, tmp_path: Path
) -> None:
    sources.answer_only(0)
    result = take(service, "video", clips, FOLDER)
    job = the_job(service)
    assert result["look_up_job"] == job["id"] and "look_up" not in result
    assert job["options"] == {"vault": "Music Videos"} and job["status"] in ("queued", "running")
    until(lambda: the_job(service)["stage"] == "asking")
    sources.answer_only(10**6)
    assert finish(service, job)["result"]["looked_up"] == {
        "found": 3,
        "to_check": 0,
        "nobody": 0,
        "together": 0,
        "waiting": 0,
    }
    vault = tmp_path / "Box" / "Video" / "Music Videos"
    assert any(
        "They were a band." in one.read_text(encoding="utf-8") for one in vault.rglob("*.md")
    )
    assert {ask.who for ask in sources.asked} == {asking.WHO}
    # Its undo takes out what was looked up too, and it is nothing that somebody did.
    assert service.import_undo_info()["since"] == []
    finish(service, service.import_undo())
    assert not (tmp_path / "Box" / "Video").exists()


def test_nobody_is_asked_about_home_videos(
    service: Service, sources: Sources, tmp_path: Path, clips: Path
) -> None:
    home = videos(tmp_path / "camera", "(2023-07-04) 18-30-05 [Ana Reis].mp4")
    result = take(service, "video", home, {"into": "new:home", "name": "Home Videos"})
    with pytest.raises(ServiceError, match="Nobody is ever asked"):
        service.video_lookup("Home Videos")
    # Nor about a vault that is turned off.
    take(service, "video", clips, FOLDER)
    finish(service, the_job(service))
    asked = len(sources.asked)
    file = tmp_path / "Box" / "Video" / "Music Videos" / ".qvideo" / "vault.yaml"
    file.write_text(
        file.read_text(encoding="utf-8").replace("look_up: on", "look_up: off"), encoding="utf-8"
    )
    assert [one["looks_up"] for one in service.box_status()["video"]["vaults"]] == [None, False]
    with pytest.raises(ServiceError, match="turned off for Music Videos"):
        service.video_lookup("Music Videos")
    take(
        service,
        "video",
        videos(tmp_path / "more", "[Rui Prado] [Salt].mp4"),
        {"into": "in:Music Videos"},
    )
    assert len(sources.asked) == asked and "look_up_job" not in result
    assert [job["kind"] for job in service.jobs_list()].count("video-lookup") == 1


def test_a_job_with_the_videos_has_them_to_itself_and_one_with_the_audio_goes_on(
    service: Service,
    sources: Sources,
    clips: Path,
    audio_vaults: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sources.answer_only(0)
    take(service, "video", clips, FOLDER)
    until(lambda: sources.of("MusicBrainz"))
    job, began = the_job(service), list[str]()
    look_up = upkeep.look_up
    monkeypatch.setattr(
        upkeep, "look_up", lambda kind, *of: (began.append(kind.key), look_up(kind, *of))[1]
    )
    # What has the audio does not hold it up: it need not begin again.
    take(service, "audio", audio_vaults / "Old Time Radio", {})
    finish(service, service.audio_scan("Old Time Radio"))
    assert not began and the_job(service)["status"] == "running"
    # An import of videos and a scan of them have them to themselves, and then it goes on: it is one job all the while.
    home = videos(tmp_path / "camera", "(2023-07-04) 18-30-05 [Ana Reis].mp4")
    take(service, "video", home, {"into": "new:home", "name": "Home Videos"})
    finish(service, service.video_scan("Music Videos"))
    assert the_job(service)["id"] == job["id"] and the_job(service)["status"] == "running"
    until(lambda: began)
    assert set(began) == {"video"}
    assert service.video_lookup("music videos")["id"] == job["id"]
    sources.answer_only(10**6)
    assert finish(service, job)["result"]["looked_up"]["found"] == 3


def test_it_can_be_stopped_and_goes_on_from_there(
    service: Service, sources: Sources, clips: Path, tmp_path: Path
) -> None:
    sources.answer_only(0)
    take(service, "video", clips, FOLDER)
    job = the_job(service)
    until(lambda: sources.of("MusicBrainz"))
    service.import_cancel(job["id"])
    finish(service, job, "cancelled")
    sources.answer_only(10**6)
    again = service.video_lookup("Music Videos")
    assert again["id"] != job["id"] and finish(service, again)["result"]["looked_up"]["found"] == 3
    # Closed meanwhile, it goes on when the box is opened in the window again.
    sources.answer_only(0)
    take(
        service,
        "video",
        videos(tmp_path / "more", "[Rui Prado] [Salt].mp4"),
        {"into": "in:Music Videos"},
    )
    until(lambda: the_job(service)["status"] == "running")
    service.close(cancel=True)
    assert the_job(service)["status"] == "interrupted"
    window = Service(roots=[tmp_path], batch_pages=True)
    window.box_open(str(tmp_path / "Box"))
    sources.answer_only(10**6)
    assert finish(window, the_job(window))["result"]["looked_up"]["nobody"] == 1
    window.close()


def test_without_a_network_it_says_so_and_the_videos_play(service: Service, clips: Path) -> None:
    result = take(service, "video", clips, FOLDER)
    failed = finish(service, the_job(service), "failed")["error"]
    assert "Nobody could be looked up." in failed and "MusicBrainz did not answer" in failed
    assert (
        "Look up again in Settings once that is put right. The videos play as they are." in failed
    )
    assert service.box_status()["video"]["vaults"][0]["count"] == result["inserted"] == 3


def test_the_commands_end_with_the_import_and_say_where_looking_up_goes_on(
    service: Service, sources: Sources, clips: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An import, and the same import again: neither waits for the sources, which can take hours."""
    from caixa import cli

    sources.answer_only(0)
    service.close()
    box = ["--box", str(tmp_path / "Box")]
    asked = [word for name, value in FOLDER.items() for word in ("-o", f"{name}={value}")]
    assert cli.main(["import", "video", str(clips), *asked, "--json", *box]) == 0
    first = capsys.readouterr()
    number = json.loads(first.out)["look_up_job"]  # (what a program reads is as it was)
    videos(clips, "[Rui Prado] [Salt] [1987].mp4")
    with sqlite3.connect(tmp_path / "Box" / ".caixa" / "jobs.sqlite") as jobs:
        [(done,)] = jobs.execute("SELECT id FROM jobs WHERE kind = 'import'").fetchall()
    assert cli.main(["again", str(done), *box]) == 0
    again = capsys.readouterr()
    for one in first, again:
        assert "Looking up its artists goes on in Caixa's window: caixa serve." in one.err
        assert "This can take long" in one.err
    opened = Service(roots=[tmp_path])
    opened.box_open(str(tmp_path / "Box"))
    assert opened._job(number)["status"] == "interrupted"
    opened.close()
