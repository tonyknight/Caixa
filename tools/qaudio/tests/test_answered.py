"""Notes and choices that somebody makes in the served page: they are in the files of the vault, and on its page."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from made_up_sources import MadeUp
from qaudio import about, answers, index
from qaudio.changes import Keeper
from qaudio.lookup import found
from qaudio.vault import Vault
from test_bring import source  # noqa: F401  (a fixture)
from test_describe import ALBUM, FERRY, LANTERN, known, root  # noqa: F401  (fixtures)
from test_lookup import LANTERNS, OTHER, RUI, made, run  # noqa: F401  (a fixture)


@pytest.fixture
def keeper(root: Path) -> Keeper:  # noqa: F811
    return Keeper(root)


def do(keeper: Keeper, **asked: Any) -> tuple[int, dict[str, Any]]:
    status, said = keeper.do(json.dumps(asked).encode())
    with Vault.open(keeper.root) as vault:
        assert index.write(vault) == 0, "the page is as if all of it was written anew"
    return status, said


def id_of(keeper: Keeper, name: str) -> tuple[str, int, str]:
    with Vault.open(keeper.root, read_only=True) as vault:
        ask = vault.database.execute
        for part, sql in (("names", "SELECT name_id FROM cx_name WHERE name = ?"), ("albums", "SELECT release_id FROM cx_release WHERE cx_album = ?")):  # fmt: skip
            for (number,) in ask(sql, (name,)):
                return part, number, name
    raise AssertionError(name)


def note(keeper: Keeper, name: str, text: str, before: str = "") -> tuple[int, dict[str, Any]]:
    return do(keeper, note={"of": id_of(keeper, name), "text": text, "before": before})


def on_page(keeper: Keeper, name: str) -> dict[str, Any]:
    part, number, _ = id_of(keeper, name)
    text = (keeper.root / f".qaudio/page/data/about/{part}-{number // index.TOGETHER}.js").read_text("utf-8")  # fmt: skip
    said: dict[str, Any] = json.loads(text[len("qaudio.take(") : -len(");\n")])[str(number)]
    return said


# --- notes ---


def test_notes_go_into_the_file_that_is_there(keeper: Keeper) -> None:
    path = keeper.root / LANTERN / "about.md"
    before = path.read_text("utf-8")
    status, said = note(keeper, LANTERN, "Seen in *Porto*,\r\nin the rain.")
    assert (status, said["about"]) == (200, index.texts(keeper.root))
    assert path.read_text("utf-8") == before + "\nSeen in *Porto*,\nin the rain.\n"
    shown = on_page(keeper, LANTERN)
    assert (
        "<em>Porto</em>" in shown["notes"] and shown["written"] == "Seen in *Porto*,\nin the rain."
    )
    assert note(keeper, LANTERN, "", shown["written"])[0] == 200
    assert path.read_text("utf-8") == before and "written" not in on_page(keeper, LANTERN)


def test_without_a_file_one_is_made(keeper: Keeper) -> None:
    assert note(keeper, "Olle Brandt", "A neighbour.")[0] == 200
    said = about.read((keeper.root / "Olle Brandt/about.md").read_text("utf-8"))
    assert (said.fields, said.text, said.notes) == ({"artist": "Olle Brandt"}, "", "A neighbour.")
    assert note(keeper, "Rope", "His last.")[0] == 200
    said = about.read((keeper.root / "Olle Brandt/Rope/about.md").read_text("utf-8"))
    assert said.fields == {"album": "Rope", "artist": "Olle Brandt"} and said.notes == "His last."
    assert run("scan", keeper.root) == 0  # and a scan finds nothing else in them
    assert on_page(keeper, "Rope")["written"] == "His last."


def test_what_is_known_later_is_written_beside_the_notes(keeper: Keeper) -> None:
    assert note(keeper, "Olle Brandt", "A neighbour.")[0] == 200
    with Vault.open(keeper.root) as vault:
        path = vault.folder / answers.FILE
        said_so = answers.read(path)
        said_so.say_link("Olle Brandt", f"https://musicbrainz.org/artist/{RUI}")
        answers.write(path, said_so)
    assert run("scan", keeper.root) == 0
    said = about.read((keeper.root / "Olle Brandt/about.md").read_text("utf-8"))
    assert said.notes == "A neighbour." and "musicbrainz" in said.fields


def test_notes_of_someone_else_or_changed_meanwhile_are_not_written_over(keeper: Keeper) -> None:
    path = keeper.root / LANTERN / "about.md"
    path.write_text(path.read_text("utf-8") + "\nBy hand.\n", "utf-8")
    status, said = note(keeper, LANTERN, "From the page.")
    assert status == 409 and "changed" in said["wrong"] and "By hand." in path.read_text("utf-8")
    assert note(keeper, LANTERN, "Both.", "By hand.")[0] == 200
    part, number, _ = id_of(keeper, LANTERN)
    assert do(keeper, note={"of": [part, number, "Olle Brandt"], "text": "x", "before": ""})[0] == 409  # fmt: skip
    path.write_text("---\nartist: [\n---\n", "utf-8")
    status, said = note(keeper, LANTERN, "x", "Both.")
    assert status == 409 and "about.md" in said["wrong"]
    assert path.read_text("utf-8") == "---\nartist: [\n---\n"
    other = keeper.root / ALBUM / "about.md"
    other.write_text("---\nalbum: Rope\nartist: Olle Brandt\n---\n", "utf-8")
    assert note(keeper, FERRY, "x")[0] == 409


@pytest.mark.parametrize(
    "asked",
    [
        {"note": 1}, {"note": {}}, {"note": {"of": ["names", 1], "text": "", "before": ""}}, {"note": {"of": ["cx_name", 1, "x"], "text": "", "before": ""}},
        {"note": {"of": ["names", "1", "x"], "text": "", "before": ""}}, {"who": 1}, {"who": {"kind": "artist"}}, {"who": {"kind": "artist", "name": "x", "is": 3}},
    ],
)  # fmt: skip
def test_what_makes_no_sense_changes_nothing(keeper: Keeper, asked: Any) -> None:
    assert do(keeper, **asked)[0] == 400


# --- of several with one name ---


@pytest.fixture
def several(tmp_path: Path, known: MadeUp, source: Any) -> Keeper:  # noqa: F811
    source("Fog", "Rui Prado", "Nowhere")
    source("Boat", "The Paper Lanterns", "Another")
    assert run("import", source.folder, "--to", tmp_path / "w") == 0
    return Keeper(tmp_path / "w")


def test_the_one_that_is_chosen_is_looked_up(several: Keeper) -> None:
    status, said = do(several, check=True)
    waiting = {one["name"]: one for one in said["waiting"]}
    assert status == 200 and set(waiting) == {"Rui Prado", LANTERN}
    rui = waiting["Rui Prado"]
    assert (rui["kind"], rui["recordings"], rui["albums"]) == ("artist", 1, ["Nowhere"])
    assert rui["candidates"] == [
        {"id": RUI, "name": "Rui Prado", "said": ["Salt"], "page": f"https://musicbrainz.org/artist/{RUI}"},
        {"id": OTHER, "name": "Rui Prado", "said": ["a painter", "Portugal", "Rope"], "page": f"https://musicbrainz.org/artist/{OTHER}"},
    ]  # fmt: skip
    lanterns = {"kind": "artist", "name": LANTERN, "is": LANTERNS}
    if LANTERNS not in [one["id"] for one in waiting[LANTERN]["candidates"]]:
        lanterns["is"] = waiting[LANTERN]["candidates"][0]["id"]
    status, said = do(several, who=lanterns)
    assert (status, said["state"]) == (200, "found")
    assert said["about"] == index.texts(several.root) and said["picture"]
    assert "They were a band." in on_page(several, LANTERN)["text"]
    names = (several.root / ".qaudio/names.yaml").read_text("utf-8")
    assert f"{LANTERN}: https://musicbrainz.org/artist/" in names
    assert [one["name"] for one in do(several, check=True)[1]["waiting"]] == ["Rui Prado"]
    assert do(several, who=lanterns)[0] == 409  # that was answered


def test_who_is_missing_something(several: Keeper) -> None:
    status, said = do(several, missing=True)
    assert status == 200 and set(said["missing"]) == {"photo", "text"}
    [one] = said["missing"]["photo"]
    assert (one["why"], one["names"]) == ("check", [LANTERN, "Rui Prado"])
    assert one["title"] == "Only you can say who is meant" and "To choose" in one["about"]


def test_none_of_them(several: Keeper) -> None:
    assert do(several, who={"kind": "artist", "name": "Rui Prado", "is": "x"})[0] == 409
    status, said = do(several, who={"kind": "artist", "name": "Rui Prado", "is": None})
    assert (status, said["state"]) == (200, "left")
    assert "leave:\n- Rui Prado" in (several.root / ".qaudio/names.yaml").read_text("utf-8")
    assert [one["name"] for one in do(several, check=True)[1]["waiting"]] == [LANTERN]


def test_what_was_chosen_stays_when_nobody_answers(several: Keeper, known: MadeUp, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811  # fmt: skip
    from qaudio.lookup import asking

    nowhere = {name: one.__class__(**{**one.__dict__, "address": "http://127.0.0.1:9/"}) for name, one in asking.SOURCES.items()}  # fmt: skip
    monkeypatch.setattr(asking, "SOURCES", nowhere)
    monkeypatch.setattr(asking, "WAIT", 0)
    status, said = do(several, who={"kind": "artist", "name": "Rui Prado", "is": OTHER})
    assert (status, said["state"]) == (200, "waiting")
    monkeypatch.undo()
    monkeypatch.setattr(asking, "SOURCES", known.sources)
    assert run("lookup", several.root) == 0
    with Vault.open(several.root) as vault:
        kept = found.read(found.path(vault, "artist", "ruiprado"))
    assert kept and kept["musicbrainz"]["id"] == OTHER
