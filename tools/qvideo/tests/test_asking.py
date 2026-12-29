"""Asking the sources: their pace, and what happens when one is slow, refuses or is gone."""

from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from typing import Iterator

import pytest
from made_up_video_sources import Artist, MadeUp, number

from qvideo.lookup.asking import SOURCES, Asker, NoAnswer, Stopped

ONE = number(1, 1)


@pytest.fixture
def made() -> Iterator[MadeUp]:
    with MadeUp() as sources:
        sources.add(Artist(ONE, "The Paper Lanterns"))
        yield sources


def asker(made: MadeUp, pace: float | None = None) -> Asker:
    sources = dict(made.sources)
    if pace is not None:
        sources["MusicBrainz"] = replace(sources["MusicBrainz"], pace=pace)
    return Asker(sources, wait=0.05, timeout=0.3)


def test_musicbrainz_is_asked_once_a_second_at_most() -> None:
    assert SOURCES["MusicBrainz"].pace >= 1


def test_slow_answers_do_not_slow_the_questions(made: MadeUp) -> None:
    made.trouble["MusicBrainz"] = "slow"  # a second for each
    asking = Asker(made.sources)
    began = time.monotonic()
    with ThreadPoolExecutor(4) as pool:
        said = pool.map(lambda _: asking.json("MusicBrainz", f"artist/{ONE}", fmt="json"), range(4))
        assert all(said)
    assert 1 < time.monotonic() - began < 2


def test_an_outage_is_waited_out_as_long_with_many_as_with_one(made: MadeUp) -> None:
    """Questions that are under way at once and fail together are one failure, not several."""
    made.trouble["MusicBrainz"] = 503
    asking = Asker(made.sources, wait=0.01)

    def fail(_: int) -> None:
        with pytest.raises(NoAnswer):
            asking.json("MusicBrainz", f"artist/{ONE}", fmt="json")

    many = SOURCES["MusicBrainz"].at_once
    with ThreadPoolExecutor(many) as pool:
        list(pool.map(fail, range(2 * many)))
        assert not asking.gone()
        list(pool.map(fail, range(many)))
    assert asking.gone() == ["MusicBrainz"]


def test_a_pace_is_kept_however_many_ask(made: MadeUp) -> None:
    asking = asker(made, pace=0.1)
    with ThreadPoolExecutor(5) as pool:
        said = list(
            pool.map(lambda _: asking.json("MusicBrainz", f"artist/{ONE}", fmt="json"), range(5))
        )
    assert [one["name"] for one in said] == ["The Paper Lanterns"] * 5
    times = [one.at for one in made.asked]
    assert min(later - sooner for sooner, later in zip(times, times[1:])) > 0.08


def test_qvideo_says_who_it_is_and_nothing_of_its_user(made: MadeUp) -> None:
    asker(made).json("MusicBrainz", f"artist/{ONE}", fmt="json")
    assert (
        made.asked[0].who.startswith("qvideo/")
        and "github.com/tonyknight/qvideo)" in made.asked[0].who
    )


def test_what_there_is_not_is_no_trouble(made: MadeUp) -> None:
    asking = asker(made)
    for _ in range(5):
        assert asking.json("MusicBrainz", f"artist/{number(1, 2)}", fmt="json") is None
    assert not asking.gone() and len(made.asked) == 5
    assert asking.fetch("pictures", "file:///etc/hostname") is None


def test_a_source_that_asks_to_wait_is_waited_for(made: MadeUp) -> None:
    made.trouble["MusicBrainz"], made.later["MusicBrainz"] = [503], "1"
    asking = asker(made)
    assert asking.json("MusicBrainz", f"artist/{ONE}", fmt="json")["id"] == ONE
    first, second = made.asked
    assert second.at - first.at >= 0.95 and not asking.gone()


@pytest.mark.parametrize("trouble", [503, "slow", "cut"])
def test_a_source_in_trouble_is_tried_a_few_times_and_then_left_alone(made: MadeUp, trouble: object) -> None:  # fmt: skip
    made.trouble["Wikidata"] = trouble
    asking = asker(made)
    asked = {
        "action": "wbgetentities",
        "ids": "Q1",
        "props": "labels",
        "format": "json",
        "formatversion": 2,
    }
    begun = time.monotonic()
    for _ in range(3):
        with pytest.raises(NoAnswer, match="Wikidata"):
            asking.json("Wikidata", **asked)
    many = len(made.asked)
    with pytest.raises(NoAnswer):
        asking.json("Wikidata", **asked)
    assert many == 12 and len(made.asked) == many  # not asked again
    assert asking.gone() == ["Wikidata"] and time.monotonic() - begun < 6
    assert asking.json("MusicBrainz", f"artist/{ONE}", fmt="json")["id"] == ONE  # the others go on


def test_one_that_refuses_is_left_alone_at_once(made: MadeUp) -> None:
    made.trouble["Wikidata"] = 403
    asking = asker(made)
    with pytest.raises(NoAnswer, match="403"):
        asking.json("Wikidata", action="x")
    assert len(made.asked) == 1 and asking.troubles() == {"Wikidata": "it answers 403"} == {
        asking.gone()[0]: "it answers 403"
    }


def test_one_that_is_gone(made: MadeUp) -> None:
    nobody = replace(made.sources["Wikidata"], address="http://127.0.0.1:9/")
    asking = Asker({"Wikidata": nobody}, wait=0.01, timeout=0.3)
    with pytest.raises(NoAnswer, match="refused"):
        asking.json("Wikidata", action="x")
    assert asking.gone()  # there is no use in trying long


def test_an_answer_that_is_none(made: MadeUp) -> None:
    made.trouble["MusicBrainz"] = "nonsense"
    with pytest.raises(NoAnswer, match="cannot be read"):
        asker(made).json("MusicBrainz", f"artist/{ONE}", fmt="json")


def test_whoever_waits_can_be_stopped(made: MadeUp) -> None:
    asking = asker(made, pace=30)
    asking.json("MusicBrainz", f"artist/{ONE}", fmt="json")
    threading.Timer(0.1, asking.stop).start()
    begun = time.monotonic()
    with pytest.raises(Stopped):
        asking.json("MusicBrainz", f"artist/{ONE}", fmt="json")
    assert time.monotonic() - begun < 1


# --- what Wikimedia asks of a program -----------------------------------------------------------------------

WIKIS = ("Wikidata", "Wikipedia", "Wikimedia Commons")


def test_the_wikis_are_asked_one_question_at_a_time_all_together(made: MadeUp) -> None:
    made.trouble |= {wiki: "slow" for wiki in WIKIS}  # a second for each
    asking = Asker(made.sources)
    began = time.monotonic()
    with ThreadPoolExecutor(3) as pool:
        for one in [pool.submit(asking.json, wiki, wiki="en") for wiki in WIKIS]:
            one.result()  # (it is no question for them; that does not matter here)
    assert time.monotonic() - began >= 3
    assert 60 / SOURCES["Wikidata"].pace <= 200  # a minute


def test_pictures_come_two_at_a_time(made: MadeUp) -> None:
    made.pictures = {"Shot.jpg": {}}
    made.trouble["pictures"] = "slow"
    asking = Asker(made.sources)
    began = time.monotonic()
    with ThreadPoolExecutor(4) as pool:
        got = pool.map(
            lambda _: asking.fetch("pictures", f"{made.base}/pictures/Shot.jpg"), range(5)
        )
        assert all(got)
    assert 3 <= time.monotonic() - began < 4


def test_told_that_it_is_too_much_it_waits_longer(made: MadeUp) -> None:
    made.trouble["pictures"], made.pictures = [429, 503], {"Shot.jpg": {}}
    asking = Asker(made.sources, wait=0.1)
    assert asking.fetch("pictures", f"{made.base}/pictures/Shot.jpg")
    first, second, third = (one.at for one in made.of("pictures"))
    assert second - first >= 0.25  # five seconds, when it is two after other failures
    assert 0.2 <= third - second < 0.25


def test_a_few_pictures_that_fail_do_not_end_all_of_them(made: MadeUp) -> None:
    made.trouble["pictures"], made.pictures = 429, {"Shot.jpg": {}}
    asking = Asker(made.sources, wait=0.001)
    for number_of_failures in range(1, 7):
        with pytest.raises(NoAnswer):
            asking.fetch("pictures", f"{made.base}/pictures/Shot.jpg")
        assert bool(asking.gone()) == (number_of_failures == 6)


def test_one_picture_that_is_refused_is_one_only(made: MadeUp) -> None:
    made.trouble["pictures"], made.pictures = [403], {"Shot.jpg": {}}
    asking = Asker(made.sources, wait=0.001)
    with pytest.raises(NoAnswer, match="403"):
        asking.fetch("pictures", f"{made.base}/pictures/Shot.jpg")
    assert asking.fetch("pictures", f"{made.base}/pictures/Shot.jpg")
