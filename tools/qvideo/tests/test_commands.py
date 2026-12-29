"""What another program may call, used as another program would. What "Using qvideo from another program" promises is tried here."""

from __future__ import annotations

import csv
import json
import os
import re
import shutil
import threading
import time
from collections import Counter
from dataclasses import fields
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote
from urllib.request import urlopen

import pytest
from made_up_video_sources import MadeUp
from looked_up import OTHER, RUI, made  # noqa: F401  (a fixture)
from video_family import Family, film

from qvideo import commands
from qvideo.commands import Back, Person, QvideoError

DOCUMENT = Path(__file__).resolve().parents[1] / "docs" / "Using qvideo from another program.md"
MANY = 19  # of the made-up home videos come in
BOAT = "2004/(2004-07-04) [Rui Prado] [Lake House] The boat.avi"


@pytest.fixture
def silent(capsys: pytest.CaptureFixture[str]) -> Any:
    yield
    assert capsys.readouterr() == ("", ""), "a call prints nothing"


@pytest.fixture(scope="module")
def ready(family: Family, tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("ready") / "Family"
    commands.take_in(root, family.home, purpose="home")
    return root


@pytest.fixture
def home(ready: Path, tmp_path: Path) -> Path:
    shutil.copytree(ready, tmp_path / "Family")
    return tmp_path / "Family"


def files(root: Path) -> set[str]:
    """Everything a person has in a folder."""
    return {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file() and ".qvideo" not in path.parts and path.name != "index.html"
    }


def music(root: Path, *names: str) -> None:
    for look, name in enumerate(names):
        film(root.parent / f"from/{name}.mp4", "avc", look, 1)
    commands.take_in(root, root.parent / "from", purpose="entertainment")


def tag(root: Path, name: str) -> commands.Tag:
    [one] = [one for one in commands.tags(root) if one.name == name]
    return one


# --- what the command does ---


def test_taking_in(silent: None, own_family: Family, tmp_path: Path) -> None:
    root, told = tmp_path / "Family", []
    said = commands.take_in(root, own_family.home, purpose="home", dry_run=True)
    assert said.dry_run and len(said.of("transferred")) == MANY == said.videos and not root.exists()
    assert 0 < said.needed == said.bytes < said.free
    said = commands.take_in(
        root, own_family.home, purpose="home", language="pt", progress=lambda *how: told.append(how)
    )  # fmt: skip
    assert len(said.of("transferred")) == MANY and not said.stopped and said.log and said.log.is_file()  # fmt: skip
    assert {what for what, *_ in told} >= {"reading", "comparing", "copying"}
    assert all(0 <= done <= total and isinstance(name, str) for _, total, done, name in told)
    assert "language: pt" in (root / ".qvideo/vault.yaml").read_text("utf-8")
    assert not commands.take_in(root, own_family.home).of(
        "transferred"
    )  # (what it is for is known)
    assert commands.vaults(tmp_path) == [root]
    for wrong in (dict(purpose="films"), dict(purpose="home", colour="blue")):
        with pytest.raises(QvideoError, match="There is no"):
            commands.take_in(tmp_path / "other", own_family.home, **wrong)
    for dry in (True, False):
        with pytest.raises(QvideoError, match="Say what it is for: entertainment or home"):
            commands.take_in(tmp_path / "other", own_family.home, dry_run=dry)
    with pytest.raises(QvideoError, match="There is no"):
        commands.take_in(tmp_path / "other", tmp_path / "nowhere", purpose="home")
    assert not (tmp_path / "other").exists()


def test_a_move(silent: None, own_family: Family, tmp_path: Path) -> None:
    file = own_family.home / "regatta.mp4"
    commands.take_in(tmp_path / "Family", file, purpose="home", move=True)
    assert not file.exists() and commands.about(tmp_path / "Family").videos == 1


def test_a_folder_where_it_lies(silent: None, own_family: Family) -> None:
    root, before = own_family.music, files(own_family.music)
    with pytest.raises(QvideoError, match="Say what it is for"):
        commands.use_in_place(root)
    assert len(commands.use_in_place(root, purpose="entertainment").added) == 15
    assert files(root) == before and commands.about(root).in_place
    assert not commands.use_in_place(root)  # again: it is brought up to date
    with pytest.raises(QvideoError, match="where it lies"):
        commands.take_in(root, own_family.home)


def test_long_calls_can_be_stopped_and_go_on(silent: None, own_family: Family, tmp_path: Path) -> None:  # fmt: skip
    root = tmp_path / "Music"
    said = commands.take_in(root, own_family.music, purpose="entertainment", cancelled=lambda: True)
    assert said.stopped
    assert not commands.take_in(root, own_family.music).stopped
    assert commands.about(root).videos == 14
    database = root / ".qvideo/data/qvideo.db"
    before = database.read_bytes()
    assert commands.rebuild(root, cancelled=lambda: True).stopped
    assert database.read_bytes() == before
    assert commands.prepare(root, workers=1, cancelled=lambda: True).stopped
    told: list[tuple[str, int]] = []
    said = commands.prepare(root, progress=lambda what, total, done, name: told.append((what, done)))  # fmt: skip
    assert said.pictures and said.measured and not said.stopped and not said.failed
    assert {what for what, _ in told} == {"making pictures", "measuring"}
    assert commands.prepare(root) == commands.Prepared()
    assert all((root / str(one.still)).is_file() for one in commands.videos(root))


def test_a_scan_and_a_rebuild(silent: None, home: Path) -> None:
    (home / BOAT).rename(home / "here [Lake House].avi")
    said = commands.scan(home)
    assert said.moved == [(BOAT, "here [Lake House].avi")]
    assert not commands.scan(home)
    (home / ".qvideo/data/qvideo.db").unlink()
    assert len(commands.rebuild(home).added) == MANY and commands.about(home).videos == MANY
    with pytest.raises(QvideoError, match="no qvideo vault"):
        commands.scan(home.parent)


def test_only_one_works_on_a_vault_at_a_time(silent: None, home: Path) -> None:
    from qvideo.vault import Vault

    with Vault.open(home):
        with pytest.raises(commands.Busy):
            commands.scan(home)
        assert commands.about(home).videos == MANY  # (looking is always possible)


def test_the_player_is_served(silent: None, home: Path) -> None:
    with commands.Server(home, port=0, read_only=True) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        with urlopen(server.address) as page:
            assert b"qvideo" in page.read()
        server.shutdown()
        thread.join(10)
    assert not thread.is_alive()


# --- artists ---


def test_looking_up_and_choosing(silent: None, made: MadeUp, tmp_path: Path) -> None:  # noqa: F811
    root = tmp_path / "w"
    music(root, "[Rui Prado] [Nowhere]", "[Olle Brandtson] [Fog]", "[Olle Brandtsen] [Quay]")
    said = commands.look_up(root)
    assert said.to_check == 1 and not said.stopped
    [one] = commands.to_check(root)
    assert one.name == "Rui Prado" and {who["id"] for who in one.candidates} >= {RUI, OTHER}
    assert ("Rui Prado", "check") in {(one.name, one.photo) for one in commands.missing(root)}
    commands.choose(root, "Rui Prado", RUI)
    assert not commands.to_check(root)
    assert commands.look_up(root).found == 1

    [pair] = commands.probable(root)
    assert {pair.one, pair.other} == {"Olle Brandtson", "Olle Brandtsen"}
    commands.different(root, pair.one, pair.other)
    assert not commands.probable(root) and len(commands.artists(root)) == 3
    commands.same(root, "Olle Brandtson", "Olle Brandtsen")
    [olle] = [one for one in commands.artists(root) if one.name.startswith("Olle")]
    assert olle.videos == 2 and set(olle.names) == {"Olle Brandtson", "Olle Brandtsen"}
    commands.choose(root, "Olle Brandtson", None)
    assert "- Olle Brandtson" in (root / ".qvideo/names.yaml").read_text("utf-8")


def test_pages_about_an_artist(silent: None, tmp_path: Path) -> None:
    root, who = tmp_path / "w", "The Paper Lanterns"
    music(root, f"[{who}] [Night Ferry feat. Rui Prado]", f"[{who}] [Salt]")
    names = root / ".qvideo/names.yaml"
    commands.write_links(root, {who: ["../../Audio/index.html#artist=Lanterns"]})
    commands.choose(root, who, "Q42")  # who is meant stays when the links are written again
    commands.write_links(root, {who: ["https://one.example/"]})
    first, guest = commands.artists(root)
    assert first.pages == ("https://www.wikidata.org/wiki/Q42", "https://one.example/")
    assert (first.videos, first.guest, guest.name, guest.guest) == (2, 0, "Rui Prado", 1)
    assert first.link == "index.html#artist=The%20Paper%20Lanterns"
    before = names.read_text("utf-8")
    for link in ("javascript:alert(1)", "/etc/passwd", ""):
        with pytest.raises(QvideoError, match="web address"):
            commands.write_links(root, {who: [link]})
    assert names.read_text("utf-8") == before
    commands.write_links(root, {who: []})
    assert commands.artists(root)[0].pages == ("https://www.wikidata.org/wiki/Q42",)
    commands.write_people(
        root, [], Back("My box", "../../index.html")
    )  # the way back is for every kind
    assert '"back":{"name":"My box","link":"../../index.html"}' in (root / ".qvideo/page/data/manifest.js").read_text("utf-8")  # fmt: skip
    with pytest.raises(QvideoError, match="have no tags"):
        commands.say(root, people=[who])


# --- people and subjects ---


def test_who_and_what_the_tags_are(silent: None, home: Path) -> None:
    ana, boat = tag(home, "Ana Cruz"), tag(home, "Harbour Regatta")
    assert (ana.kind, ana.said_by, ana.videos, boat.kind) == ("person", "file", 8, "subject")
    unsaid = {one.name for one in commands.tags(home) if one.kind is None}
    assert unsaid == {"Lake House", "José Árbol", "Ana & Teo"} and commands.about(home).unanswered == 3  # fmt: skip
    commands.say(home, people=["José Árbol"], subjects=["lake house"], none=["Ana & Teo"])
    assert (tag(home, "Lake House").kind, tag(home, "José Árbol").said_by) == ("subject", "owner")
    assert not [one for one in commands.tags(home) if one.name == "Ana & Teo" or one.kind is None]
    many = tag(home, "Ana Cruz").videos
    commands.say(home, same={"José Árbol": "ana cruz"})
    assert tag(home, "Ana Cruz").videos == many + 1 and "José Árbol" in tag(home, "Ana Cruz").names
    with pytest.raises(QvideoError, match="Nobody and nothing here is called"):
        commands.say(home, same={"José Árbol": "Somebody Else"})
    # and an answer is taken back: that of one spelling, or all that was said
    commands.say(home, unanswered=["jose arbol", "LAKE HOUSE", "Ana & Teo", "never heard of"])
    assert tag(home, "Ana Cruz").videos == many and tag(home, "Ana Cruz").said_by == "owner"
    assert {one.name for one in commands.tags(home) if one.kind is None} == unsaid
    commands.say(home, unanswered=["Ana Cruz"])
    assert tag(home, "Ana Cruz").said_by == "file"


def test_the_people_that_another_program_knows(silent: None, home: Path) -> None:
    known = [Person("Ana Cruz Prado", ("Ana Cruz", "Aninhas"), "../../people/ana.html"), Person("Bram Vos")]  # fmt: skip
    assert commands.write_people(home, known, Back("My box", "../../index.html"))
    assert not commands.write_people(home, known, Back("My box", "../../index.html"))
    assert commands.read_people(home) == commands.People(tuple(known), Back("My box", "../../index.html"))  # fmt: skip
    assert commands.tag_key("ANA  CRUZ-PRADO") == commands.tag_key("Ana Cruz Prado")
    ana = tag(home, "Ana Cruz Prado")
    assert (ana.kind, ana.page) == ("person", "../../people/ana.html")
    assert ana.names[0] == "Ana Cruz" and ana.link == "index.html#person=Ana%20Cruz%20Prado"
    hers = commands.videos(home, tag="ana cruz")
    assert len(hers) == ana.videos and all("Ana Cruz Prado" in one.people for one in hers)
    assert (
        commands.by_person(home)["tags"] == commands.by_person(home)["names"]
    )  # (nobody said anything)
    with pytest.raises(QvideoError):
        commands.write_people(home, [Person("Ana", (), "javascript:alert(1)")])
    assert commands.write_people(home, []) and tag(home, "Ana Cruz").page is None


def test_when_everyone_is_in_the_videos(silent: None, home: Path) -> None:
    commands.write_people(home, [Person('Ana "Aninhas" Cruz', ("Ana Cruz",))], None)
    seen = {one.name: one for one in commands.appearances(home, latest=3)}
    assert set(seen) == {one.name for one in commands.tags(home) if one.kind == "person"}
    ana, hers = seen['Ana "Aninhas" Cruz'], commands.videos(home, tag="Ana Cruz")
    assert ana.names[0] == "Ana Cruz" and sum(day.videos for day in ana.days) == len(hers)
    dates = [day.date for day in ana.days]
    assert [date for date in dates if date] == sorted({one.date for one in hers if one.date})
    [day] = [day for day in ana.days if day.date == "2004-07-04"]
    assert day.videos == sum(one.date == "2004-07-04" for one in hers) > 1
    page, _, asked = day.link.partition("#q=")
    assert (page, unquote(asked)) == ("index.html", 'with:"Ana \\"Aninhas\\" Cruz" date:2004-07-04')
    assert ana.link == "index.html#person=Ana%20%22Aninhas%22%20Cruz"
    # the latest first, and they are as `videos` has them
    dated = [one for one in hers if one.date]
    assert list(ana.latest) == dated[:-4:-1]
    assert not any(one.latest for one in commands.appearances(home, latest=0))
    commands.write_people(home, [], None)


# --- what is in a vault ---


def test_what_a_vault_holds(silent: None, home: Path) -> None:
    said, all_of_them = commands.about(home), commands.videos(home)
    assert (said.title, said.purpose, said.kind, said.centre, said.in_place, said.looks_up) == ("Family", "home", "Home videos", "day", False, False)  # fmt: skip
    assert said.videos == len(all_of_them) == MANY and said.seconds > 0
    assert said.bytes == sum((home / one.path).stat().st_size for one in all_of_them)
    assert said.page == home / "index.html" == commands.page(home) and not said.missing
    dates = [one.date for one in all_of_them if one.date]
    assert said.months == dict(sorted(Counter(date[:7] for date in dates).items()))
    assert said.years == (1994, 2023) and said.undated == MANY - len(dates) == 3
    kinds = Counter(one.kind for one in commands.tags(home))
    assert (said.people, said.subjects, said.unanswered) == (kinds["person"], kinds["subject"], kinds[None])  # fmt: skip

    [boat] = [one for one in all_of_them if one.path == BOAT]
    assert (boat.title, boat.date, boat.time, boat.browser) == (
        "The boat",
        "2004-07-04",
        None,
        "no",
    )
    assert boat.people == ("Rui Prado",) and boat.tags == ("Lake House",) and not boat.subjects
    assert re.fullmatch(r"[0-9a-f]{64}", boat.fingerprint)
    assert boat.link == f"index.html#video={boat.fingerprint[:16]}"
    [regatta] = [one for one in all_of_them if one.title == "regatta"]
    assert regatta.caption == "All the boats came home." and regatta.subjects == ("Harbour Regatta", "sailing")  # fmt: skip
    assert [one.date or "9" for one in all_of_them] == sorted(one.date or "9" for one in all_of_them)  # fmt: skip
    assert commands.videos(home, tag="Nobody") == [] == commands.videos(home, by="Nobody")
    commands.prepare(home)
    assert all((home / str(one.still)).is_file() for one in [*commands.videos(home), *commands.tags(home)])  # fmt: skip


def test_what_entertainment_holds(silent: None, own_family: Family, tmp_path: Path) -> None:
    root = tmp_path / "Music"
    commands.take_in(root, own_family.music, purpose="entertainment")
    said, artists = commands.about(root), commands.artists(root)
    assert said.artists == len([one for one in artists if one.videos > one.guest]) == 5
    assert (said.people, said.unanswered, said.looks_up) == (0, 0, True) and not commands.tags(root)
    rui = commands.videos(root, by="rui prado")
    assert [(one.title, one.by, one.guests) for one in rui] == [("Salt", ("The Paper Lanterns",), ("Rui Prado",)), ("1999", ("Rui Prado",), ())]  # fmt: skip
    for one in artists:
        assert one.link == f"index.html#artist={quote(one.name, safe='')}"
        assert len(commands.videos(root, by=one.name)) == one.videos


# --- undoing an import ---


def test_an_import_is_taken_back(silent: None, own_family: Family, tmp_path: Path) -> None:
    root, kept = tmp_path / "v", tmp_path / "kept"
    commands.take_in(root, own_family.home / "2004", purpose="home")
    there, before = {one.fingerprint for one in commands.videos(root)}, files(root)
    commands.take_in(root, own_family.home, move=True)
    first, second = commands.imports(root)
    assert (first.how, second.how) == ("copy", "move") and first.source == str(own_family.home / "2004")  # fmt: skip
    came = commands.videos(root)
    said = commands.take_back(root, second.number, kept)
    assert not said.failed and not said.missing and not said.stopped
    assert len(said.taken) == second.videos == len(came) - len(there)
    assert {one.fingerprint for one in commands.videos(root)} == there and files(root) == before
    assert all(where == kept / path and where.is_file() for path, where in said.taken)
    assert commands.imports(root) == [first]
    assert not commands.scan(root) and commands.about(root).missing == 0
    commands.rebuild(root)
    assert [one.number for one in commands.imports(root)] == [first.number]
    # It can come in again, and is then of that import.
    commands.take_in(root, kept)
    commands.rebuild(root)
    [_, third] = commands.imports(root)
    assert third.videos == second.videos and third.number != second.number


def test_a_stop_and_files_that_are_gone(silent: None, home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    from qvideo import undo

    put = undo._put
    monkeypatch.setattr(undo, "BATCH", 2)
    monkeypatch.setattr(undo, "_put", lambda *paths: (time.sleep(0.03), put(*paths))[1])
    [one] = commands.imports(home)
    gone = commands.videos(home)[0].path
    (home / gone).unlink()
    said = commands.take_back(
        home, one.number, tmp_path / "back", workers=1, cancelled=lambda: True
    )
    done = len(said.taken) + len(said.missing)
    assert said.stopped and 0 < done < MANY
    assert commands.about(home).videos == MANY - done
    rest = commands.take_back(home, one.number, tmp_path / "back")
    assert said.missing + rest.missing == [gone] and not commands.imports(home)
    assert commands.about(home).videos == 0 and files(home) == set()
    assert commands.take_in(home, tmp_path / "back").of("transferred")


@pytest.mark.skipif(not os.path.isdir("/dev/shm"), reason="there is no second disk")
def test_taken_back_to_another_disk(silent: None, home: Path) -> None:
    to = Path("/dev/shm") / f"qvideo test {os.getpid()}"
    if to.parent.stat().st_dev == home.stat().st_dev:
        pytest.skip("there is no second disk")
    before = {name: (home / name).read_bytes() for name in files(home)}
    try:
        [one] = commands.imports(home)
        commands.take_back(home, one.number, to)
        assert {name: (to / name).read_bytes() for name in before} == before
        assert files(to) == set(before) and files(home) == set()
    finally:
        shutil.rmtree(to, ignore_errors=True)


# --- the document ---


def test_the_document_names_every_call_and_every_value() -> None:
    text = DOCUMENT.read_text("utf-8")
    calls = {one for one in commands.__all__ if one[0].islower()} | {"Player", "Server"}
    assert set(re.findall(r"^\| `(\w+)\(", text, re.M)) == calls
    for kind in (commands.About, commands.Artist, commands.Tag, commands.Video, commands.Import, commands.Unsure, commands.Missing, commands.Pair, commands.Prepared, commands.Copied, commands.Removed):  # fmt: skip
        [said] = re.findall(rf"^- `{kind.__name__}`: (.*?)(?=^- `|^\*\*|^$)", text, re.M | re.S)
        assert set(re.findall(r"`(\w+)`", said)) >= {one.name for one in fields(kind)}, kind


def test_the_example_of_the_document_runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    [example] = re.findall(r"```python\n(.*?)```", DOCUMENT.read_text("utf-8"), re.S)
    (tmp_path / "from").mkdir()
    film(tmp_path / "from/(2004-07-04) 18-30-05 [Ana Cruz] [Lake House].mp4", "avc", 1, 1)
    monkeypatch.chdir(tmp_path)
    exec(example.replace("/Volumes/OLD DISK/Videos", str(tmp_path / "from")), {})
    said = capsys.readouterr().out
    assert "1 came in" in said and "index.html#person=Ana%20Cruz" in said


def test_the_log_of_an_import_is_a_table(home: Path) -> None:
    [log] = (home / ".qvideo/logs").glob("*import.csv")
    with open(log, encoding="utf-8", newline="") as file:
        assert {"source", "outcome", "action", "destination", "reason"} <= set(next(csv.DictReader(file)))  # fmt: skip


def test_nothing_else_is_promised() -> None:
    assert json.dumps(sorted(commands.__all__)) == json.dumps(sorted(set(commands.__all__)))
    assert all(hasattr(commands, one) for one in commands.__all__)
