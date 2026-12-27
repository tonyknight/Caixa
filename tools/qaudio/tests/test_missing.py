"""Who has no photo or no text, and why."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from made_up_sources import Artist, MadeUp, album, link, number, picture
from test_bring import source  # noqa: F401  (a fixture)
from test_lookup import made, run  # noqa: F401  (a fixture)

from qaudio import commands, lookup
from qaudio.vault import Vault

PAGE = "https://www.wikidata.org/wiki/"


def known(made: MadeUp, one: int, name: str, title: str, *, page: bool = True, shot: bool = True, text: bool = True) -> None:  # fmt: skip  # noqa: F811
    links = [link("wikidata", f"{PAGE}Q{500 + one}")] if page else []
    made.add(Artist(number(5, one), name, [album(500 + one, title)], relations=links))
    claims = {"P18": [f"{name}.jpg"]} if shot else {}
    made.entities[f"Q{500 + one}"] = {
        "labels": {},
        "claims": claims,
        "pages": {"enwiki": name} if text else {},
    }
    made.articles["en", name] = f"About {name}."
    made.pictures[f"{name}.jpg"] = {"Artist": "Inês Lobo", "LicenseShortName": "CC BY 4.0"}


@pytest.fixture
def root(tmp_path: Path, made: MadeUp, source: Any) -> Path:  # noqa: F811
    known(made, 1, "Ana Reis", "Beacon")
    known(made, 2, "Bo Vale", "Salt", page=False)
    known(made, 3, "Cy Lund", "Rope", shot=False)
    known(made, 4, "Di Falk", "Tide", text=False)
    known(made, 5, "Ed Moor", "Another")
    for title, artist, record, owner in (
        ("One", "Ana Reis", "Beacon", ""), ("Two", "Bo Vale", "Salt", ""), ("Three", "Cy Lund", "Rope", ""), ("Four", "Di Falk", "Tide", ""),
        ("Five", "Ed Moor", "Mine", ""), ("Six", "Gus Nobody", "Nowhere", ""), ("Seven", "Hal Guest", "Hits", "Various Artists"),
    ):  # fmt: skip
        source(title, artist, record, owner=owner)
    assert run("import", source.folder, "--to", tmp_path / "v") == 0
    return tmp_path / "v"


def why(root: Path) -> dict[str, tuple[str | None, str | None]]:
    return {one.name: (one.photo, one.text) for one in commands.missing(root)}


def test_who_has_none_and_why(root: Path, made: MadeUp, source: Any) -> None:  # noqa: F811
    assert why(root) == {
        "Bo Vale": ("none", "none"),
        "Cy Lund": ("none", None),
        "Di Falk": (None, "none"),
        "Ed Moor": ("check", "check"),
        "Gus Nobody": ("nobody", "nobody"),
        "Hal Guest": ("few", "few"),
    }
    # The owner says that nobody there is meant, takes a photo away, and adds two.
    commands.choose(root, "Ed Moor", None)
    (root / "Ana Reis" / "artist.jpg").unlink()
    (root / "Gus Nobody" / "artist.jpg").write_bytes(picture("one"))
    (root / ".qaudio/about").mkdir(exist_ok=True)
    (root / ".qaudio/about/Hal Guest.jpg").write_bytes(picture("two"))
    commands.scan(root)
    now = why(root)
    assert now["Ed Moor"] == ("leave", "leave") and now["Ana Reis"] == ("gone", None)
    assert now["Gus Nobody"] == (None, "nobody") and now["Hal Guest"] == (None, "few")
    # Someone new, whom nobody was asked about; then a source that does not answer.
    known(made, 6, "Ida Holm", "Fjord")
    source("Eight", "Ida Holm", "Fjord")
    commands.take_in(root, source.folder)
    assert why(root)["Ida Holm"] == ("waiting", "waiting")
    made.trouble["pictures"] = 404 + 25
    commands.look_up(root)
    assert why(root)["Ida Holm"] == ("left", None)
    # Turned off, it says so of whom nobody was asked about.
    settings = root / ".qaudio/vault.yaml"
    settings.write_text(settings.read_text("utf-8").replace("look_up: on", "look_up: off"))
    source("Nine", "Jon Ask", "Hay")
    commands.take_in(root, source.folder)
    assert why(root)["Jon Ask"] == ("off", "off") and why(root)["Bo Vale"] == ("none", "none")


def test_everyone_on_the_page_without_a_photo_is_there_once(root: Path) -> None:
    with Vault.open(root, read_only=True) as vault:
        ask = vault.database.execute
        artists = {name for (name,) in ask("SELECT DISTINCT name FROM cx_name JOIN cx_credit USING (name_id) WHERE role = 'artist'")}  # fmt: skip
        with_photo = {name for (name,) in ask("SELECT name FROM cx_portrait JOIN cx_name USING (name_id)")}  # fmt: skip
        names = [one.name for one in lookup.missing(vault) if one.photo]
    assert sorted(names) == sorted(artists - with_photo)


def test_the_command_says_it(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run("lookup", root, "--missing") == 0
    said = capsys.readouterr().out
    assert "5 artists have no photo" in said and "5 artists have no text" in said
    assert "  No free photo: 2\n" in said and "    Bo Vale · Cy Lund\n" in said
    assert "  Not known to MusicBrainz: 1\n" in said and "    Gus Nobody\n" in said
    assert "Hal Guest" in said and "qaudio lookup --check" in said


def test_a_look_up_ends_with_how_many_and_where_to_read_why(
    root: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    capsys.readouterr()
    assert run("lookup", root, "--again") == 0
    said = capsys.readouterr().out
    assert "5 artists have no photo, and 5 no text." in said
    assert f"Who, and why: qaudio lookup --missing {root}" in said


def test_shows(tmp_path: Path, made: MadeUp, own_family: Any) -> None:  # noqa: F811
    root = tmp_path / "Radio"
    commands.take_in(root, own_family.radio, purpose="spoken")
    before = commands.missing(root)
    assert before and {(one.kind, one.photo, one.text) for one in before} == {("show", "waiting", "waiting")}  # fmt: skip
    commands.look_up(root)
    assert {(one.photo, one.text) for one in commands.missing(root)} == {("nobody", "nobody")}
