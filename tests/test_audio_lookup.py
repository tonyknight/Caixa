"""Looking up artists and albums, beside the other jobs (Phase1-QaudioIntegration, D12, D22)."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterator

import pytest
from made_up_sources import Artist, MadeUp, album, link, number
from qaudio import commands
from qaudio.lookup import asking

from caixa import audio
from caixa.service import Service, ServiceError
from fixtures import family

FOLDER = {"into": "new:music", "name": "Songs"}


class Sources(MadeUp):
    """The made-up sources, which can be made to wait: MusicBrainz then answers only so many questions."""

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
    with Sources() as made:
        made.add(
            Artist(number(1, 1), "The Paper Lanterns", [album(1, "Night Ferry", "1976")], relations=[link("wikidata", "https://www.wikidata.org/wiki/Q11")]),
            Artist(number(1, 2), "Ana Reis", [album(2, "Ropes", "1998")]),
            Artist(number(1, 3), "Olle Brandt", [album(3, "Tapes", "1999")]),
        )  # fmt: skip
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


def finish(service: Service, job: dict[str, Any], status: str = "done") -> dict[str, Any]:
    done = service.wait(job["id"], 120)
    assert done["status"] == status, done["error"] or done["status"]
    return done


def take(service: Service, collector: str, source: Path, options: dict[str, Any]) -> dict[str, Any]:
    done = finish(service, service.import_start(collector, str(source), options))
    return dict(done["result"])


def until(true: Callable[[], Any]) -> None:
    end = time.monotonic() + 30
    while not true():
        assert time.monotonic() < end
        time.sleep(0.02)


def the_job(service: Service) -> dict[str, Any]:
    return next(job for job in service.jobs_list() if job["kind"] == "audio-lookup")


def shown(vault: Path) -> set[str]:
    return {
        f.relative_to(vault).as_posix()
        for f in vault.rglob("*")
        if f.is_file() and ".qaudio" not in f.parts
    }


def chat(fixture_family: Any) -> Path:
    return Path(fixture_family.paths["whatsapp"]) / "WhatsApp Chat - Ana Costa" / "_chat.txt"


def test_it_begins_by_itself_after_a_plain_folder(
    service: Service, sources: Sources, audio_family: Any, tmp_path: Path
) -> None:
    sources.answer_only(0)
    result = take(service, "audio", audio_family.music, FOLDER)
    job = the_job(service)
    assert result["look_up_job"] == job["id"] and "look_up" not in result
    assert job["options"] == {"vault": "Songs"} and job["status"] in ("queued", "running")
    vault = tmp_path / "Box" / "Audio" / "Songs"
    before = shown(vault)
    sources.answer_only(10**6)
    done = finish(service, job)["result"]
    assert done["looked_up"]["found"] == 3 and done["looked_up"]["waiting"] == 0
    [band] = [one for one in commands.everyone(vault) if one.name == "The Paper Lanterns"]
    assert shown(vault) > before and any(
        "They were a band." in (vault / one).read_text(encoding="utf-8")
        for one in shown(vault) - before
        if one.endswith(".md")
    ), band
    assert {ask.who for ask in sources.asked} == {asking.WHO}


def test_other_jobs_go_on_meanwhile(
    service: Service, sources: Sources, audio_family: Any, fixture_family: Any
) -> None:
    sources.answer_only(0)
    take(service, "audio", audio_family.music, FOLDER)
    until(lambda: the_job(service)["status"] == "running")
    take(service, "whatsapp", chat(fixture_family), {})
    finish(service, service.import_undo())  # (of the messages: looking up does not hold it up)
    assert the_job(service)["status"] == "running"
    sources.answer_only(10**6)
    assert finish(service, the_job(service))["result"]["looked_up"]["found"] == 3


def test_another_job_with_the_audio_has_it_to_itself_and_then_it_goes_on(
    service: Service, sources: Sources, audio_family: Any, audio_vaults: Path
) -> None:
    sources.answer_only(0)
    take(service, "audio", audio_family.music, FOLDER)
    until(lambda: sources.of("MusicBrainz"))
    job = the_job(service)
    take(service, "audio", audio_vaults / "Old Time Radio", {})
    finish(service, service.audio_scan("Songs"))
    assert the_job(service)["id"] == job["id"] and the_job(service)["status"] == "running"
    assert service.audio_lookup("Songs")["id"] == job["id"]  # it is on it already
    sources.answer_only(10**6)
    assert finish(service, job)["result"]["looked_up"]["found"] == 3
    assert [one["name"] for one in service.box_status()["audio"]["vaults"]] == [
        "Old Time Radio",
        "Songs",
    ]


@pytest.mark.parametrize("finished", [True, False])
def test_the_undo_of_the_import_takes_out_what_was_looked_up_too(
    service: Service, sources: Sources, audio_family: Any, tmp_path: Path, finished: bool
) -> None:
    before = shown(tmp_path / "Box")
    sources.answer_only(10**6 if finished else 4)
    take(service, "audio", audio_family.music, FOLDER)
    if finished:
        finish(service, the_job(service))
    else:
        until(lambda: sources._left == 0)
    assert service.import_undo_info()["since"] == []  # (a text that was fetched is nobody's note)
    finish(service, service.import_undo())
    assert finish(service, the_job(service), "done" if finished else "cancelled")
    assert not audio.root(service._require_box()).exists()
    assert {name for name in shown(tmp_path / "Box") if ".caixa" not in name} == {
        n for n in before if ".caixa" not in n
    }


def test_it_can_be_stopped_and_goes_on_from_there(
    service: Service, sources: Sources, audio_family: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    take(service, "audio", audio_family.music, FOLDER | {"name": "First"})
    finish(service, the_job(service))
    asked = len(sources.of("MusicBrainz"))
    assert finish(service, service.audio_lookup("First"))["result"]["looked_up"]["found"] == 0
    assert (
        len(sources.of("MusicBrainz")) == asked
    )  # who is found, or not there, is not asked about again
    sources.answer_only(0)
    take(service, "audio", audio_family.music, FOLDER)
    job = the_job(service)
    until(
        lambda: the_job(service)["status"] == "running" and len(sources.of("MusicBrainz")) > asked
    )
    service.import_cancel(job["id"])
    finish(service, job, "cancelled")
    sources.answer_only(10**6)
    again = service.audio_lookup("songs")  # (in capitals or not)
    assert again["id"] != job["id"] and finish(service, again)["result"]["looked_up"]["found"] == 3


def test_when_caixa_is_closed_it_goes_on_the_next_time(
    service: Service, sources: Sources, audio_family: Any, tmp_path: Path
) -> None:
    sources.answer_only(0)
    take(service, "audio", audio_family.music, FOLDER)
    until(lambda: the_job(service)["status"] == "running")
    began = time.monotonic()
    service.close(cancel=True)
    assert time.monotonic() - began < 10 and the_job(service)["status"] == "interrupted"
    command = Service(roots=[tmp_path])  # a command does what it was asked to, and no more
    command.box_open(str(tmp_path / "Box"))
    assert len([job for job in command.jobs_list() if job["kind"] == "audio-lookup"]) == 1
    command.close()
    window = Service(roots=[tmp_path], batch_pages=True)
    window.box_open(str(tmp_path / "Box"))
    sources.answer_only(10**6)
    assert finish(window, the_job(window))["result"]["looked_up"]["found"] == 3
    window.box_open(str(tmp_path / "Box"))  # and once it is done, no more
    assert len([job for job in window.jobs_list() if job["kind"] == "audio-lookup"]) == 2
    window.close()


def test_a_reset_leaves_the_vault_and_what_is_going_on_with_it(
    service: Service, sources: Sources, audio_family: Any
) -> None:
    sources.answer_only(0)
    take(service, "audio", audio_family.music, FOLDER)
    until(lambda: the_job(service)["status"] == "running")
    service.box_reset()
    sources.answer_only(10**6)
    assert finish(service, the_job(service))["result"]["looked_up"]["found"] == 3


def test_a_whole_vault_has_what_it_has_and_one_that_is_turned_off_asks_nobody(
    service: Service, sources: Sources, audio_vaults: Path, audio_family: Any, tmp_path: Path
) -> None:
    result = take(service, "audio", audio_vaults / "Songs", {})
    assert "look_up_job" not in result and [job["kind"] for job in service.jobs_list()] == [
        "import"
    ]
    file = tmp_path / "Box" / "Audio" / "Songs" / ".qaudio" / "vault.yaml"
    said = file.read_text(encoding="utf-8")
    assert "look_up: on" in said
    file.write_text(said.replace("look_up: on", "look_up: off"), encoding="utf-8")
    assert service.box_status()["audio"]["vaults"][0]["looks_up"] is False
    with pytest.raises(ServiceError, match="turned off for Songs"):
        service.audio_lookup("Songs")
    with pytest.raises(ServiceError, match="no vault that is called Jazz"):
        service.audio_lookup("Jazz")
    take(service, "audio", audio_family.radio, {"into": "in:Songs"})
    assert not sources.asked and "audio-lookup" not in [job["kind"] for job in service.jobs_list()]


def test_without_a_network_it_says_so_and_nothing_else_fails(
    service: Service, audio_family: Any, tmp_path: Path
) -> None:
    result = take(service, "audio", audio_family.music, FOLDER)
    failed = finish(service, the_job(service), "failed")
    assert (
        "Nobody could be looked up." in failed["error"]
        and "MusicBrainz did not answer" in failed["error"]
    )
    assert "Look up again in Settings" in failed["error"]
    assert service.box_status()["audio"]["vaults"][0]["count"] == result["inserted"]
