"""Looking up: who is asked about, stopping and going on, turning it off, and choosing."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Iterator

import pytest
from artists import add, vault_of
from made_up_sources import Artist, MadeUp, album, link, number, sung
from video_family import film

from qvideo import cli, describe, lookup
from qvideo.lookup import asking, found
from qvideo.lookup.wanted import wanted
from qvideo.vault import Vault

LANTERNS, RUI, ANA, OTHER = (number(1, one) for one in range(1, 5))
WIKIDATA = "https://www.wikidata.org/wiki/"
FERRY = ("The Paper Lanterns", "Night Ferry")
SALT = ("Rui Prado", "Nowhere")  # (two have this name, and neither has this song)


@pytest.fixture
def made(monkeypatch: pytest.MonkeyPatch) -> Iterator[MadeUp]:
    with MadeUp() as sources:
        band = Artist(LANTERNS, "The Paper Lanterns", relations=[link("wikidata", f"{WIKIDATA}Q11")])  # fmt: skip
        painter = Artist(OTHER, "Rui Prado", [album(3, "Rope")], more={"disambiguation": "a painter", "area": {"name": "Portugal"}})  # fmt: skip
        sources.add(band, Artist(RUI, "Rui Prado", [album(2, "Salt")]), painter)
        sources.songs.append(sung("Night Ferry", band))
        sources.entities["Q11"] = {"labels": {}, "pages": {"enwiki": "The Paper Lanterns"}}
        sources.articles["en", "The Paper Lanterns"] = "They were a band."
        monkeypatch.setattr(asking, "SOURCES", sources.sources)
        yield sources


def test_who_is_asked_about(tmp_path: Path) -> None:
    guests = [(*FERRY, "Ana Reis")] * 10 + [(*FERRY, "Olle Brandt")] * 9
    with vault_of(tmp_path / "v", *guests, SALT, ("Rui Prado", "A longer title"), ("Rui Prado", "Go")) as vault:  # fmt: skip
        everyone = {one.name: one for one in wanted(vault)}
        # every artist, and who else is on ten videos
        assert list(everyone) == ["The Paper Lanterns", "Ana Reis", "Rui Prado"]
        assert everyone["Ana Reis"].videos == 10 and everyone["Ana Reis"].songs == ["Night Ferry"]
        assert everyone["Rui Prado"].songs == ["A longer title", "Nowhere", "Go"]
        (vault.folder / "names.yaml").write_text("leave: [Rui Prado]\n")
        assert "Rui Prado" not in [one.name for one in wanted(vault)]


def test_nothing_is_ever_asked_for_home_videos(tmp_path: Path, made: MadeUp, capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    source, root = tmp_path / "from", tmp_path / "v"
    source.mkdir()
    film(source / "(2004-07-04) 18-30-05 [The Paper Lanterns].mp4", "avc", 1, 1)
    assert run("import", source, "--to", root, "--purpose", "home") == 0 and run("scan", root) == 0
    assert "asking" not in capsys.readouterr().out
    assert run("lookup", root) == 2 and "nothing is ever looked up" in capsys.readouterr().err
    assert run("lookup", root, "--missing") == 2 and run("rebuild", root) == 0
    with Vault.open(root) as vault:
        vault.config.look_up = True  # whatever its settings say
        assert not lookup.LookingUp(vault, again=True) and not lookup.missing(vault)
    assert not made.asked and not (root / ".qvideo/found").exists()
    assert not list(root.rglob("*.md"))


def test_it_goes_on_where_it_was(tmp_path: Path, made: MadeUp) -> None:
    with vault_of(tmp_path / "v", FERRY, SALT) as vault:
        report = lookup.LookingUp(vault).finish()
        assert (report.found, report.to_check, report.nobody, report.waiting, report.odd) == (1, 1, 0, 0, {})  # fmt: skip
        file = found.path(vault, "paperlanterns")
        said = json.loads(file.read_text())
        assert file.name == "paperlanterns.json" and said["text"]["text"] == "They were a band."
        assert said["name"] == "The Paper Lanterns" and said["asked_as"] is None
        many = len(made.asked)
        assert not lookup.LookingUp(vault) and len(made.asked) == many  # nothing is asked twice
        add(vault, ("Rui Prado", "Beacon"), ("The Paper Lanterns", "Rain"))
        looking = lookup.LookingUp(vault)  # another song may tell who it is, when nobody knows yet
        assert [task.wanted.name for task in looking.tasks] == ["Rui Prado"]
        made.songs.append(sung("Beacon", made.artists[OTHER]))
        assert looking.finish().found == 1
        file.write_text("{")  # what cannot be read is asked again
        assert len(lookup.LookingUp(vault).tasks) == 1
        assert len(lookup.LookingUp(vault, again=True).tasks) == 2


def test_only_the_texts_are_asked_for_when_only_they_are_missing(tmp_path: Path, made: MadeUp) -> None:  # fmt: skip
    made.trouble["Wikipedia"] = 503
    with vault_of(tmp_path / "v", FERRY) as vault:
        report = lookup.LookingUp(vault).finish()
        assert (report.found, report.waiting) == (1, 1) and "503" in report.troubles["Wikipedia"]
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


def test_with_everything_gone_nothing_is_lost(tmp_path: Path) -> None:
    with vault_of(tmp_path / "v", FERRY, SALT) as vault:
        report = lookup.LookingUp(vault).finish()  # (nobody answers without made-up sources)
        assert (report.found, report.waiting, report.stopped) == (0, 2, False)
        assert "refused" in report.troubles["MusicBrainz"] and not list(found.all(vault))
        assert len(lookup.LookingUp(vault).tasks) == 2


def test_an_answer_that_makes_no_sense_stops_nothing(tmp_path: Path, made: MadeUp) -> None:
    made.artists[LANTERNS].more["genres"] = 5
    with vault_of(tmp_path / "v", FERRY, ("Ana Reis", "X")) as vault:
        report = lookup.LookingUp(vault).finish()
        assert list(report.odd) == ["The Paper Lanterns"] and (report.nobody, report.waiting) == (1, 1)  # fmt: skip


def test_musicbrainz_is_asked_about_several_at_once(tmp_path: Path, made: MadeUp) -> None:
    made.trouble["MusicBrainz"] = "slow"  # a second for each answer
    with vault_of(tmp_path / "v", *((f"Somebody {one}", "Rain") for one in range(8))) as vault:
        began = time.monotonic()
        assert lookup.LookingUp(vault).finish().nobody == 8
        assert time.monotonic() - began < 8  # (for 16 answers)
    assert len({(one.path, one.given["query"]) for one in made.asked}) == len(made.asked) == 16


def test_it_can_be_stopped(tmp_path: Path, made: MadeUp) -> None:
    with vault_of(tmp_path / "v", *((f"Somebody {one}", "Rain") for one in range(60))) as vault:
        seen: list[str] = []
        report = lookup.LookingUp(vault).finish(
            progress=lambda what, total, done, name: seen.append(name), cancelled=lambda: len(seen) > 5
        )  # fmt: skip
        assert report.stopped and 5 < report.nobody < 40
        left = len(lookup.LookingUp(vault).tasks)
        assert 20 < left < 60
        assert lookup.LookingUp(vault).finish().nobody == left


def test_what_is_found_is_shown_meanwhile(tmp_path: Path, made: MadeUp, monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    """At once after the first, and then again and again; never while something is being written down."""
    monkeypatch.setattr(lookup, "OFTEN", 0.0)
    monkeypatch.setattr(lookup, "PART", 0)
    for one in range(12):
        band = Artist(number(4, one), f"Band {one}", relations=[link("wikidata", f"{WIKIDATA}Q11")])
        made.add(band)
        made.songs.append(sung(f"Song {one}", band))
    with vault_of(tmp_path / "v", *((f"Band {one}", f"Song {one}") for one in range(12))) as vault:
        many: list[int] = []

        def meanwhile() -> None:
            def there() -> dict[Path, int]:
                return {one: one.stat().st_mtime_ns for one in found.folder(vault).glob("*.json")}

            files = there()
            time.sleep(0.1)
            assert files == there()
            describe.written(vault, workers=1)
            many.append(len(files))
            assert len(list(vault.root.glob("*/about.md"))) == len(files)

        report = lookup.LookingUp(vault).finish(meanwhile=meanwhile)
        assert (report.found, report.odd) == (12, {}) and len(many) > 2 and many[0] < 12
        assert describe.written(vault, workers=1).written == 12 - many[-1]


# --- By the command --------------------------------------------------------------------------------------


def run(*given: str | Path) -> int:
    return cli.main([str(one) for one in given])


@pytest.fixture
def source(tmp_path: Path) -> Path:
    (tmp_path / "from").mkdir()
    film(tmp_path / "from/[The Paper Lanterns] [Night Ferry] [1981].mp4", "avc", 1, 1)
    return tmp_path / "from"


NEW = ("--purpose", "entertainment")


def test_by_itself_after_an_import(tmp_path: Path, made: MadeUp, source: Path, capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    root = tmp_path / "v"
    assert run("import", source, "--to", root, *NEW) == 0
    said = capsys.readouterr().out
    assert "Now asking MusicBrainz, Wikidata, Wikipedia and Wikimedia Commons about 1 artist." in said  # fmt: skip
    assert "Only names, titles and numbers are sent." in said and "look_up: off" in said
    assert "1 artist found." in said and len(list((root / ".qvideo/found").rglob("*.json"))) == 1
    assert "1 about.md file written." in said
    assert all("tmp" not in json.dumps(one.given) for one in made.asked)
    many = len(made.asked)
    film(source / "[Rui Prado] [Fog].mp4", "avc", 2, 1)
    run("import", source, "--to", root)
    said = capsys.readouterr().out
    assert "Now asking" not in said and "To choose: qvideo lookup --check" in said
    assert len(made.asked) > many and run("lookup", root) == 0
    assert "Everyone here is looked up." in capsys.readouterr().out


def test_turned_off_nobody_is_asked(tmp_path: Path, made: MadeUp, source: Path, capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    root = tmp_path / "v"
    Vault.create(root, "entertainment", look_up=False).close()
    assert run("import", source, "--to", root) == 0 and run("scan", root) == 0
    assert run("lookup", root) == 2 and "look_up: off" in capsys.readouterr().err
    assert not made.asked and not (root / ".qvideo/found").exists()


def test_the_owner_chooses(
    tmp_path: Path, made: MadeUp, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:  # fmt: skip
    root, source = tmp_path / "v", tmp_path / "from"
    made.songs.clear()
    for look, one in enumerate((SALT, FERRY)):
        film(source / f"[{one[0]}] [{one[1]}].mp4", "avc", look, 1)
    assert run("import", source, "--to", root, *NEW) == 0
    capsys.readouterr()
    assert run("lookup", root, "--check") == 0  # not on a screen: only the list
    said = capsys.readouterr().out
    assert "Rui Prado (Nowhere)\n  1  Rui Prado · Salt\n" in said
    assert f"  2  Rui Prado · a painter · Portugal · Rope\n     https://musicbrainz.org/artist/{OTHER}" in said  # fmt: skip
    answers = iter(["2", "n"] if said.index("Rui") < said.index("Lanterns") else ["n", "2"])
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda asked: next(answers))
    assert run("lookup", root, "--check") == 0
    names = (root / ".qvideo/names.yaml").read_text()
    assert f"Rui Prado: https://musicbrainz.org/artist/{OTHER}" in names
    assert "leave:\n- The Paper Lanterns" in names
    with Vault.open(root) as vault:
        kept = found.read(found.path(vault, "ruiprado"))
        assert kept and (kept["state"], kept["by"]) == ("found", "chosen")
        assert kept["musicbrainz"]["id"] == OTHER
        assert not lookup.to_check(vault) and not lookup.LookingUp(vault)
