"""Names brought together and apart in a vault that has them already."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from mutagen.id3 import ID3, TALB, TIT2, TPE1, TPE2, TRCK, TXXX, UFID
from audio_family import Family

from qaudio import answers, bring, cli, importer, lookup, scan
from qaudio.answers import Answers
from qaudio.vault import Vault

NUMBER = "11111111-aaaa-4aaa-8aaa-00000000000"


@pytest.fixture
def source(tmp_path: Path, family: Family) -> Any:
    """Makes a song: its own sound, and the tags that are asked for."""
    base = (family.music / "Loose" / "recording 14.mp3").read_bytes()
    folder = tmp_path / "from"
    folder.mkdir()
    made: list[Path] = []

    def song(
        title: str,
        artist: str,
        album: str = "",
        number: str = "",
        owner: str = "",
        place: Path | None = None,
    ) -> Path:
        path = place or folder / album / f"{title}.mp3"
        path.parent.mkdir(exist_ok=True)
        made.append(path)
        path.write_bytes(base[:-40] + title.encode().ljust(40, b"."))
        tags = ID3()
        for frame, value in ((TIT2, title), (TPE1, artist), (TALB, album), (TPE2, owner)):
            if value:
                tags.add(frame(3, value))
        if number:
            tags.add(TXXX(3, "MusicBrainz Artist Id", number))
        tags.save(path)
        return path

    song.folder = folder  # type: ignore[attr-defined]
    return song


def who(vault: Vault) -> dict[str, list[str]]:
    """The titles under each name."""
    found: dict[str, list[str]] = {}
    for name, title in vault.database.execute(
        "SELECT name, cx_title FROM cx_credit JOIN cx_name USING (name_id) JOIN cx_recording USING (recording_id) ORDER BY 1, 2"
    ):
        found.setdefault(name, []).append(title)
    assert set(found) >= {
        name
        for name, in vault.database.execute(
            "SELECT name FROM cx_name JOIN cx_credit USING (name_id)"
        )
    }
    return found


def albums(vault: Vault) -> list[tuple[str, str | None, int]]:
    return vault.database.execute(
        "SELECT cx_album, name, count(*) FROM cx_release LEFT JOIN cx_name USING (name_id) JOIN cx_recording USING (release_id) GROUP BY release_id ORDER BY 1, 2"
    ).fetchall()


def say(vault: Vault, **said: Any) -> None:
    answers.write(vault.folder / answers.FILE, Answers(**said))


def test_an_answer_is_followed_and_taken_back(tmp_path: Path, source: Any) -> None:
    source("a", "The Lanterns", "Rain")
    source("b", "Paper Lanterns", "Rain")
    source("c", "Paper Lanterns", "Fog")
    source("d", "The Lanterns", "Fog 2")
    with Vault.create(tmp_path / "v") as vault:
        assert (vault.folder / answers.FILE).read_text("utf-8").count("#") == 8
        importer.take_in(vault, source.folder)
        places = {path for path, in vault.database.execute("SELECT file_path FROM cx_recording")}
        assert who(vault) == {"Paper Lanterns": ["b", "c"], "The Lanterns": ["a", "d"]}
        assert albums(vault) == [
            ("Fog", "Paper Lanterns", 1),
            ("Fog 2", "The Lanterns", 1),
            ("Rain", None, 2),
        ]

        say(
            vault,
            same={"The Paper Lanterns": ["The Lanterns"]},
            links={"Paper Lanterns": ["x.html", "y.html"]},
        )
        report = scan.scan(vault)
        assert len(report.again) == 4 and not report.changed
        assert who(vault) == {"The Paper Lanterns": ["a", "b", "c", "d"]}
        assert albums(vault) == [
            ("Fog", "The Paper Lanterns", 1),
            ("Fog 2", "The Paper Lanterns", 1),
            ("Rain", "The Paper Lanterns", 2),
        ]
        assert vault.database.execute("SELECT link, sort_name FROM cx_name").fetchall() == [
            ("x.html\ny.html", "Paper Lanterns, The")
        ]
        assert "The Paper Lanterns" in (vault.page / "data" / "names.js").read_text("utf-8")
        assert not scan.scan(vault)

        # Another page about them: nothing has to be read again for it. The page has it, but not what only says who is meant.
        said = answers.read(vault.folder / answers.FILE)
        said.links = {"Paper Lanterns": [lookup.page_of("Q5"), "../People/Lanterns.html"]}
        said.back = answers.Back("Caixa", "../index.html")
        answers.write(vault.folder / answers.FILE, said)
        assert not scan.scan(vault).again
        written = (vault.page / "data" / "names.js").read_text("utf-8")
        assert '"../People/Lanterns.html"' in written and "wikidata" not in written
        written = (vault.page / "data" / "manifest.js").read_text("utf-8")
        assert '"back":{"name":"Caixa","link":"../index.html"}' in written

        say(vault)
        scan.scan(vault)
        assert who(vault) == {"Paper Lanterns": ["b", "c"], "The Lanterns": ["a", "d"]}
        assert albums(vault) == [
            ("Fog", "Paper Lanterns", 1),
            ("Fog 2", "The Lanterns", 1),
            ("Rain", None, 2),
        ]
        assert {
            path for path, in vault.database.execute("SELECT file_path FROM cx_recording")
        } == places  # no file moves for it


def test_a_name_that_stands_for_several_and_two_written_alike(tmp_path: Path, source: Any) -> None:
    source("a", "Rui Prado & Ana Reis", "Rain")
    source("b", "Rui Prado", "Rain")
    source("c", "Ana Reís", "Fog")
    source("d", "Ana Reis", "Salt")
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, source.folder)
        assert set(who(vault)) == {
            "Rui Prado & Ana Reis",
            "Rui Prado",
            "Ana Reís",
        }  # (the one with more accents)
        say(
            vault,
            several={"Rui Prado & Ana Reis": ["Rui Prado", "Ana Reis"]},
            different=[["Ana Reis", "Ana Reís"]],
        )
        scan.scan(vault)
        assert who(vault) == {"Ana Reis": ["a", "d"], "Ana Reís": ["c"], "Rui Prado": ["a", "b"]}
        say(vault)
        scan.scan(vault)
        assert who(vault) == {
            "Ana Reís": ["c", "d"],
            "Rui Prado": ["b"],
            "Rui Prado & Ana Reis": ["a"],
        }


def test_two_there_already_turn_out_to_be_one(tmp_path: Path, source: Any) -> None:
    first = [
        source("a", "Olof Brandt", "Rain", NUMBER + "1"),
        source("b", "Olle Brandt", "Fog"),
        source("c", "Olle Brandt", "Rain", owner="Olle Brandt"),
    ]
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, source.folder)
        assert who(vault) == {"Olle Brandt": ["b", "c", "c"], "Olof Brandt": ["a"]}
        for path in first:
            path.unlink()
        source("d", "Olle Brandt", "Salt", NUMBER + "1")
        importer.take_in(vault, source.folder)
        assert who(vault) == {"Olle Brandt": ["a", "b", "c", "c", "d"]}
        assert albums(vault) == [
            ("Fog", "Olle Brandt", 1),
            ("Rain", "Olle Brandt", 2),
            ("Salt", "Olle Brandt", 1),
        ]
        assert not bring.marked(vault.database)
        assert vault.database.execute("SELECT count(*) FROM cx_name").fetchone() == (1,)
        assert not scan.scan(vault)


def test_the_same_when_a_tag_is_corrected_by_hand(tmp_path: Path, source: Any) -> None:
    source("a", "Olof Brandt", "Rain", NUMBER + "1")
    source("b", "Olle Brandt", "Fog")
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, source.folder)
        [path] = vault.root.glob("Olle Brandt/Fog/*.mp3")
        source("b", "Olle Brandt", "Fog", NUMBER + "1", place=path)
        scan.scan(vault)
        assert list(who(vault).values()) == [["a", "b"]]
        say(
            vault,
            same={"Olle B.": []},
            links={"Olle Brandt": ["x.html"], "Olof Brandt": ["x.html"]},
        )
        scan.scan(vault)
        assert list(who(vault).values()) == [["a", "b"]]
        assert vault.database.execute("SELECT link FROM cx_name").fetchall() == [("x.html",)]
        say(vault, different=[["Olle Brandt", "Olof Brandt"]], links={"Olle Brandt": ["x.html"]})
        scan.scan(vault)
        assert who(vault) == {"Olle Brandt": ["b"], "Olof Brandt": ["a"]}
        assert vault.database.execute("SELECT link FROM cx_name ORDER BY name").fetchall() == [
            ("x.html",),
            (None,),
        ]
        say(vault, same={"O. Brandt": ["Olle Brandt"]})
        scan.scan(vault)
        assert who(vault) == {"O. Brandt": ["a", "b"]}


def test_what_is_probably_one(tmp_path: Path, source: Any) -> None:
    for n, name in enumerate(["Paper Lanterns", "Paper Lanterns", "Paper Lantern", "Prado, Rui", "Rui Prado", "Orchestra of the Quay", "Orchestre of the Quai", "Sola", "Solo",
                              "Harbour 81 Band", "Harbour 82 Band", "Tomás Vale", "Thomas Vale"]):  # fmt: skip
        source(f"s{n}", name)
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, source.folder)
        found = {frozenset((pair.one, pair.other)) for pair in bring.probable(vault)}
        assert found == {
            frozenset(("Paper Lanterns", "Paper Lantern")), frozenset(("Prado, Rui", "Rui Prado")), frozenset(("Tomás Vale", "Thomas Vale")),
            frozenset(("Orchestra of the Quay", "Orchestre of the Quai")),
        }  # fmt: skip
        first = bring.probable(vault)[0]
        assert (first.one, first.other, first.uses) == ("Paper Lanterns", "Paper Lantern", (2, 1))
        say(vault, different=[["Paper Lanterns", "Paper Lantern"]])
        scan.scan(vault)
        assert len(bring.probable(vault)) == 3


def test_the_questions(
    tmp_path: Path, source: Any, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for n, name in enumerate(
        [
            "Paper Lanterns",
            "Paper Lanterns",
            "Paper Lantern",
            "Rui Prado",
            "Prado, Rui",
            "Tomás Vale",
            "Thomas Vale",
        ]
    ):
        source(f"s{n}", name)
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, source.folder)
    assert cli.main(["names", str(tmp_path / "v")]) == 0  # nobody is there to answer: a list
    assert "Paper Lanterns  (2)" in capsys.readouterr().out
    said = iter(["y", "n", "2"])
    monkeypatch.setattr("builtins.input", lambda text="": next(said))
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    assert cli.main(["names", str(tmp_path / "v")]) == 0
    with Vault.open(tmp_path / "v") as vault:
        assert set(who(vault)) == {
            "Paper Lanterns",
            "Prado, Rui",
            "Rui Prado",
            "Tomás Vale",
        } and not bring.probable(vault)


def test_many_names_are_compared_quickly() -> None:
    import random
    import time

    random.seed(5)
    parts = ["ma", "ri", "to", "ven", "sol", "ke", "bra", "lin", "do", "ter", "us", "ana"]
    keys = list({"".join(random.choices(parts, k=random.randint(4, 8))) for _ in range(20_000)})
    begun = time.perf_counter()
    found = bring._alike(keys)
    assert time.perf_counter() - begun < 8
    some = [one for one in keys if len(one) >= bring.SHORTEST][:400]
    slow = {
        (min(a, b), max(a, b))
        for a in some
        for b in some
        if a != b and bring._differ(a, b, 2 if min(len(a), len(b)) >= bring.LONG else 1)
    }
    assert slow <= found
