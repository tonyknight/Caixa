"""Looking up: who is asked about, stopping and going on, turning it off, and choosing."""

from __future__ import annotations

import json
import time
from dataclasses import replace
from pathlib import Path
from typing import Any, Iterator

import pytest
from made_up_sources import Artist, MadeUp, album, link, number
from test_bring import source  # noqa: F401  (a fixture)
from test_rows import song, write

from qaudio import cli, commands, describe, index, lookup
from qaudio.lookup import asking, found
from qaudio.lookup.missing import missing
from qaudio.lookup.wanted import wanted
from qaudio.vault import Vault

LANTERNS, RUI, ANA, OTHER = (number(1, one) for one in range(1, 5))
WIKIDATA = "https://www.wikidata.org/wiki/"


@pytest.fixture
def made(monkeypatch: pytest.MonkeyPatch) -> Iterator[MadeUp]:
    with MadeUp() as sources:
        sources.add(
            Artist(LANTERNS, "The Paper Lanterns", [album(1, "Night Ferry", "1976")], relations=[link("wikidata", f"{WIKIDATA}Q11")]),
            Artist(RUI, "Rui Prado", [album(2, "Salt")]),
            Artist(OTHER, "Rui Prado", [album(3, "Rope")], more={"disambiguation": "a painter", "area": {"name": "Portugal"}}),
        )  # fmt: skip
        sources.entities["Q11"] = {"labels": {}, "pages": {"enwiki": "The Paper Lanterns"}}
        sources.articles["en", "The Paper Lanterns"] = "They were a band."
        monkeypatch.setattr(asking, "SOURCES", sources.sources)
        yield sources


def vault_of(
    folder: Path, *songs: dict[str, Any], purpose: str = "music", **settings: Any
) -> Vault:
    vault = Vault.create(folder, purpose, **settings)
    write(vault, *(song(at, purpose == "spoken", **{"TITLE": f"Song {at}", **one}) for at, one in enumerate(songs, start=1)))  # fmt: skip
    return vault


FERRY = {"ARTIST": "The Paper Lanterns", "ALBUM": "Night Ferry"}
SALT = {"ARTIST": "Rui Prado"}


def names_of(vault: Vault) -> list[str]:
    return [one.name for one in wanted(vault)]


def test_who_is_asked_about(tmp_path: Path) -> None:
    guests = [{**FERRY, "COMPOSER": "Ana Reis"}] * 10 + [{**FERRY, "COMPOSER": "Olle Brandt"}] * 9
    group = number(3, 9)
    many = {"ARTIST": "Inês Lobo", "ALBUM": "Harbour Songs", "ALBUMARTIST": "Various Artists"}
    with vault_of(
        tmp_path / "v", *guests, SALT, many, {**many, "ALBUM": "Quay", "MUSICBRAINZ_RELEASEGROUPID": group},
    ) as vault:  # fmt: skip
        everyone = {one.name: one for one in wanted(vault)}
        # every artist, and who else has ten recordings; the album of many by its number alone
        assert list(everyone) == ["The Paper Lanterns", "Ana Reis", "Inês Lobo", "Rui Prado", "Quay"]  # fmt: skip
        assert [one.name for one in everyone.values() if one.few] == ["Inês Lobo"]
        lanterns, quay = everyone["The Paper Lanterns"], everyone["Quay"]
        assert [one.title for one in lanterns.albums] == [
            "Night Ferry"
        ] and lanterns.recordings == 19
        assert (quay.kind, quay.number) == ("album", group)
        (vault.folder / "names.yaml").write_text("leave: [Rui Prado]\n")
        assert "Rui Prado" not in names_of(vault)


def test_shows_are_asked_about_with_their_years(tmp_path: Path, made: MadeUp) -> None:
    said = [{"SHOW": "The Harbour Watch", "DATE": f"{year}-01-02"} for year in (1942, 1944)]
    with vault_of(tmp_path / "v", *said, purpose="spoken") as vault:
        shows = wanted(vault)
        assert [one.kind for one in shows] == ["show"] and shows[0].name == "The Harbour Watch"
        assert shows[0].years == (1942, 1944)
        made.entities |= {
            "Q1": {"labels": {"en": "radio series"}},
            "Q2": {"labels": {"en": "Harbour Watch"}, "claims": {"P31": ["Q1"], "P580": ["+1941"]}},
        }
        assert lookup.LookingUp(vault).finish().found == 1 and not made.of("MusicBrainz")
        [kept] = found.all(vault)
        assert kept["facts"] == {"began": 1941} and kept["wikidata"] == "Q2"


@pytest.mark.parametrize("own", [None, "aaaa"])
def test_no_picture_is_fetched_for_a_show_whose_files_have_one(tmp_path: Path, made: MadeUp, own: str | None) -> None:  # fmt: skip
    with vault_of(tmp_path / "v", {"ARTIST": "Harbour Watch"}, purpose="spoken") as vault:
        vault.database.execute("UPDATE cx_name SET cover = ?", (own,))
        made.entities |= {
            "Q1": {"labels": {"en": "radio series"}},
            "Q2": {"labels": {"en": "Harbour Watch"}, "claims": {"P31": ["Q1"], "P18": ["Watch.png"]}},
        }  # fmt: skip
        made.pictures["Watch.png"] = {"LicenseShortName": "Public domain"}
        assert lookup.LookingUp(vault).finish().found == 1
        assert bool(made.of("pictures")) == (own is None)
        [who] = missing(vault, {})
        assert who.text and bool(who.photo) == (own is None)


def test_it_goes_on_where_it_was(tmp_path: Path, made: MadeUp) -> None:
    with vault_of(tmp_path / "v", FERRY, SALT) as vault:
        report = lookup.LookingUp(vault).finish()
        assert (report.found, report.to_check, report.nobody, report.waiting, report.odd) == (1, 1, 0, 0, {})  # fmt: skip
        file = found.path(vault, "artist", "paperlanterns")
        said = json.loads(file.read_text())
        assert file.name == "paperlanterns.json" and said["text"]["text"] == "They were a band."
        assert said["name"] == "The Paper Lanterns" and said["asked_as"] is None
        many = len(made.asked)
        assert not lookup.LookingUp(vault) and len(made.asked) == many  # nothing is asked twice
        write(vault, song(9, TITLE="Rain", ARTIST="The Paper Lanterns", ALBUM="Low Tide"), begin=9)
        looking = lookup.LookingUp(vault)
        assert [task.wanted.name for task in looking.tasks] == [
            "The Paper Lanterns"
        ]  # for a new album
        assert looking.finish().found == 1 and len(json.loads(file.read_text())["albums"]) == 2
        file.write_text("{")  # what cannot be read is asked again
        assert len(lookup.LookingUp(vault).tasks) == 1
        assert len(lookup.LookingUp(vault, again=True).tasks) == 2


def test_only_the_texts_are_asked_for_when_only_they_are_missing(
    tmp_path: Path, made: MadeUp
) -> None:
    made.trouble["Wikipedia"] = 503
    with vault_of(tmp_path / "v", FERRY) as vault:
        report = lookup.LookingUp(vault).finish()
        assert (report.found, report.waiting) == (
            1,
            1,
        ) and "503" in report.troubles["Wikipedia"]
        made.trouble.clear()
        made.asked.clear()
        report = lookup.LookingUp(vault).finish()
        assert (report.found, report.waiting) == (1, 0) and not made.of("MusicBrainz")
        made.articles["pt", "Paper Lanterns"] = "Uma banda."
        made.entities["Q11"]["pages"]["ptwiki"] = "Paper Lanterns"
        vault.config.language = "pt"  # and when another language is wanted
        lookup.LookingUp(vault).finish()
        [said] = found.all(vault)
        assert said["text"]["text"] == "Uma banda." and not made.of("MusicBrainz")


def test_whoever_was_looked_up_by_an_older_qaudio_is_asked_about_once_more_for_a_picture(
    tmp_path: Path, made: MadeUp
) -> None:
    made.shown["en", "The Paper Lanterns"] = "On the quay.jpg"
    with vault_of(tmp_path / "v", FERRY, SALT) as vault:
        lookup.LookingUp(vault).finish()
        file = found.path(vault, "artist", "paperlanterns")
        said = json.loads(file.read_text())
        assert "picture" not in said and not lookup.LookingUp(vault)
        made.pictures["On the quay.jpg"] = {"Artist": "Inês Lobo", "LicenseShortName": "CC0"}
        assert not lookup.LookingUp(vault)  # it was asked for: there was none
        del said["ways"]
        file.write_text(json.dumps(said))
        made.asked.clear()
        looking = lookup.LookingUp(vault)
        assert len(looking.tasks) == 1 and looking.finish().found == 1
        assert not made.of("MusicBrainz") and len(made.of("pictures")) == 1
        describe.written(vault)
        there = vault.root / ".qaudio/about/The Paper Lanterns"  # (these songs are in no folder)
        assert there.with_suffix(".jpg").is_file()
        assert "Inês Lobo" in there.with_suffix(".md").read_text("utf-8")
        assert not lookup.LookingUp(vault)


def test_with_everything_gone_nothing_is_lost(tmp_path: Path) -> None:
    with vault_of(
        tmp_path / "v", FERRY, SALT
    ) as vault:  # (nobody answers in the tests without made-up sources)
        report = lookup.LookingUp(vault).finish()
        assert (report.found, report.waiting, report.stopped) == (0, 2, False)
        assert "refused" in report.troubles["MusicBrainz"] and not list(found.all(vault))
        assert len(lookup.LookingUp(vault).tasks) == 2


def test_an_answer_that_makes_no_sense_stops_nothing(tmp_path: Path, made: MadeUp) -> None:
    made.artists[RUI].more["id"] = None
    del made.artists[LANTERNS].albums[0]["title"]
    with vault_of(tmp_path / "v", FERRY, {"ARTIST": "Ana Reis", "ALBUM": "X"}) as vault:
        report = lookup.LookingUp(vault).finish()
        assert list(report.odd) == ["The Paper Lanterns"] and (report.nobody, report.waiting) == (
            1,
            1,
        )


def test_musicbrainz_is_asked_about_several_at_once(tmp_path: Path, made: MadeUp) -> None:
    made.trouble["MusicBrainz"] = "slow"  # a second for each answer
    with vault_of(tmp_path / "v", *({"ARTIST": f"Somebody {one}"} for one in range(8))) as vault:
        began = time.monotonic()
        assert lookup.LookingUp(vault).finish().nobody == 8
        assert time.monotonic() - began < 8  # (for 16 answers)
    assert len({(one.path, one.given["query"]) for one in made.asked}) == len(made.asked) == 16


def test_it_can_be_stopped(tmp_path: Path, made: MadeUp) -> None:
    songs = [{"ARTIST": f"Somebody {one}"} for one in range(60)]
    with vault_of(tmp_path / "v", *songs) as vault:
        seen: list[str] = []
        report = lookup.LookingUp(vault).finish(
            progress=lambda what, total, done, name: seen.append(name), cancelled=lambda: len(seen) > 5
        )  # fmt: skip
        assert report.stopped and 5 < report.nobody < 40
        left = len(lookup.LookingUp(vault).tasks)
        assert 20 < left < 60
        assert lookup.LookingUp(vault).finish().nobody == left


def texts(vault: Vault) -> dict[str, str]:
    """The `about.md` files, by the folder that each is in, or its name."""
    return {
        one.stem if one.stem != "about" else one.parent.name: one.read_text("utf-8")
        for one in vault.root.rglob("*.md")
    }


def test_what_is_found_can_be_shown_meanwhile(
    tmp_path: Path, made: MadeUp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """At once after the first, and then again and again; never while something is being written down."""
    monkeypatch.setattr(lookup, "OFTEN", 0.0)
    monkeypatch.setattr(lookup, "PART", 0)
    for one in range(12):
        made.add(Artist(number(4, one), f"Band {one}", [album(100 + one, f"Album {one}", "1980")]))
    songs = [{"ARTIST": f"Band {one}", "ALBUM": f"Album {one}"} for one in range(12)]
    with vault_of(tmp_path / "v", *songs) as vault:
        many: list[int] = []

        def meanwhile() -> None:
            files = {one: one.stat().st_mtime_ns for one in found.folder(vault).rglob("*.json")}
            many.append(len(files))
            time.sleep(0.1)
            assert files == {one: one.stat().st_mtime_ns for one in found.folder(vault).rglob("*.json")}  # fmt: skip
            describe.written(vault, workers=1)
            assert len([one for one in texts(vault) if " - " not in one]) == len(files)

        report = lookup.LookingUp(vault).finish(meanwhile=meanwhile)
        assert (report.found, report.odd) == (12, {}) and len(many) > 2 and many[0] < 12


def test_an_answer_that_changed_is_shown_too_when_it_is_shown_meanwhile(
    tmp_path: Path, made: MadeUp, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What qaudio wrote meanwhile is known to be its own."""
    monkeypatch.setattr(lookup, "OFTEN", 0.0)
    monkeypatch.setattr(lookup, "PART", 0)
    with vault_of(tmp_path / "v", FERRY, SALT, {"ARTIST": "Nobody Known"}) as vault:
        for text in ("They were a band.", "They were a band of five.", "They are a band again."):
            made.articles["en", "The Paper Lanterns"] = text
            lookup.LookingUp(vault, again=True).finish(meanwhile=lambda: (describe.written(vault, workers=1), None)[1])  # fmt: skip
            describe.written(vault, workers=1)
            assert any(text in one for one in texts(vault).values())
            assert describe.written(vault, workers=1).written == 0


# --- By the command --------------------------------------------------------------------------------------


def run(*given: str | Path) -> int:
    return cli.main([str(one) for one in given])


def test_by_itself_after_an_import(
    tmp_path: Path, made: MadeUp, source: Any, capsys: pytest.CaptureFixture[str]  # noqa: F811
) -> None:
    source("Rain", "The Paper Lanterns", "Night Ferry")
    root = tmp_path / "v"
    assert run("import", source.folder, "--to", root) == 0
    said = capsys.readouterr().out
    assert (
        "Now asking MusicBrainz, Wikidata, Wikipedia and Wikimedia Commons about 1 artist." in said
    )
    assert "Only names, titles and numbers are sent." in said and "look_up: off" in said
    assert "1 artist found." in said and len(list((root / ".qaudio/found").rglob("*.json"))) == 1
    assert all("tmp" not in json.dumps(one.given) for one in made.asked)
    many = len(made.asked)
    source("Fog", "Rui Prado", "Nowhere")
    run("import", source.folder, "--to", root)
    said = capsys.readouterr().out
    assert "Now asking" not in said and "To choose: qaudio lookup --check" in said
    assert len(made.asked) > many and run("lookup", root) == 0
    assert "Everyone here is looked up." in capsys.readouterr().out


def test_turned_off_nobody_is_asked(
    tmp_path: Path, made: MadeUp, source: Any, capsys: pytest.CaptureFixture[str]  # noqa: F811
) -> None:
    source("Rain", "The Paper Lanterns", "Night Ferry")
    root = tmp_path / "v"
    Vault.create(root, look_up=False).close()
    assert run("import", source.folder, "--to", root) == 0 and run("scan", root) == 0
    assert run("lookup", root) == 2 and "look_up: off" in capsys.readouterr().err
    assert not made.asked and not (root / ".qaudio/found").exists()


def test_the_owner_chooses(
    tmp_path: Path,
    made: MadeUp,
    source: Any,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,  # noqa: F811
) -> None:
    source("Fog", "Rui Prado", "Nowhere")
    source("Boat", "The Paper Lanterns", "Another")
    root = tmp_path / "v"
    run("import", source.folder, "--to", root)
    capsys.readouterr()
    assert run("lookup", root, "--check") == 0  # not on a screen: only the list
    said = capsys.readouterr().out
    assert "Rui Prado (Nowhere)\n  1  Rui Prado · Salt\n" in said
    assert (
        f"  2  Rui Prado · a painter · Portugal · Rope\n     https://musicbrainz.org/artist/{OTHER}"
        in said
    )
    answers = iter(["2", "n"] if said.index("Rui") < said.index("Lanterns") else ["n", "2"])
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda asked: next(answers))
    assert run("lookup", root, "--check") == 0
    names = (root / ".qaudio/names.yaml").read_text()
    assert (
        f"Rui Prado: https://musicbrainz.org/artist/{OTHER}" in names
        and "leave:\n- The Paper Lanterns" in names
    )
    with Vault.open(root) as vault:
        said = found.read(found.path(vault, "artist", "ruiprado"))
        assert said and (said["state"], said["by"], said["musicbrainz"]["id"]) == (
            "found",
            "chosen",
            OTHER,
        )
        assert not lookup.to_check(vault) and not lookup.LookingUp(vault)


@pytest.mark.parametrize("by", ["the command", "another program"])
def test_the_page_has_it_before_the_end(
    tmp_path: Path, made: MadeUp, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], by: str
) -> None:  # fmt: skip
    monkeypatch.setattr(lookup, "OFTEN", 0.0)
    monkeypatch.setattr(lookup, "PART", 0)
    slower = replace(made.sources["MusicBrainz"], pace=0.05)  # than all that is asked of the others
    monkeypatch.setattr(lookup.asking, "SOURCES", made.sources | {"MusicBrainz": slower})
    songs = [FERRY, *({"ARTIST": f"Somebody {one}"} for one in range(20))]
    root = tmp_path / "v"
    with vault_of(root, *songs) as vault:
        vault.database.commit()
    real, seen = describe.written, []

    def written(vault: Vault, workers: int | None = None) -> describe.Report:
        report = real(vault, workers=1)
        seen.append((len(list(found.all(vault))), index.texts(root)))
        return report

    monkeypatch.setattr(describe, "written", written)
    if by == "the command":
        assert run("lookup", root) == 0
        said = capsys.readouterr().out
        assert "1 artist found." in said and "2 about.md files written." in said
    else:
        assert commands.look_up(root).found == 1
    (sooner, first), (later, last) = seen[0], seen[-1]
    assert len(seen) == 2 and sooner < later == 21  # (only when there is something new to show)
    assert first == last and any(first.values())
