"""Who somebody is, told by their songs here; and the cover of an album of their own, for whoever has no photo."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from made_up_sources import Artist, MadeUp, album, link, number, picture, sung
from test_bring import source  # noqa: F401  (a fixture)
from test_lookup import made, run, vault_of  # noqa: F401  (fixtures)

from qaudio import commands, covers, describe, index, lookup
from qaudio.lookup import found
from qaudio.vault import Vault

HITS = {"ALBUM": "Hits of 1985", "ALBUMARTIST": "Various Artists"}
VARIOUS = ["Various Artists"]


def looked_up(vault: Vault) -> lookup.Report:
    report = lookup.LookingUp(vault).finish()
    assert not report.odd and not report.troubles
    describe.written(vault)
    return report


def kept(vault: Vault, key: str) -> dict[str, Any]:
    said = found.read(found.path(vault, "artist", key))
    assert said is not None
    return said


def stands(vault: Vault) -> dict[str, str]:
    """Whose cover is of which made-up album."""
    asked = vault.database.execute("SELECT name, name_key, cover FROM cx_name WHERE cover IS NOT NULL")  # fmt: skip
    there = {name: (kept(vault, key)["record"]["which"], cover) for name, key, cover in asked}
    assert all(cover == covers.mark(picture(which)) for which, cover in there.values())
    return {name: str(int(which[-12:])) for name, (which, _cover) in there.items()}


@pytest.fixture
def aha(made: MadeUp) -> MadeUp:  # noqa: F811
    """A band with an album, a namesake, and a song that is on many records."""
    band = Artist(number(1, 40), "Noon Tide", [album(40, "High and Low", "1985")], relations=[link("wikidata", "https://www.wikidata.org/wiki/Q40")])  # fmt: skip
    other = Artist(number(1, 41), "Noon Tide", [album(41, "Elsewhere", "1970")])
    made.add(band, other)
    made.entities["Q40"] = {"labels": {}, "pages": {"enwiki": "Noon Tide"}}
    made.articles["en", "Noon Tide"] = "They were three."
    made.songs += [
        sung("Take Me On", [band], [
            album(50, "Hits of the 80s", "1984", **{"secondary-types": ["Compilation"]}, by=VARIOUS),
            album(51, "Party Songs", "1983", by=VARIOUS),
            album(52, "The Best of Noon Tide", "1984", **{"secondary-types": ["Compilation"]}),
            album(53, "Take Me On", "1984", "Single"),
            album(40, "High and Low", "1985"),
            album(54, "Low and High", "1990"),
        ]),
        sung("Rope", [other], [album(41, "Elsewhere", "1970")]),
    ]  # fmt: skip
    made.covers |= {number(3, one) for one in (40, 41, 50, 51, 52, 53, 54)}
    return made


def test_a_song_tells_who_it_is_and_which_album_is_theirs(tmp_path: Path, aha: MadeUp) -> None:
    with vault_of(tmp_path / "v", {**HITS, "ARTIST": "Noon Tide", "TITLE": "Take Me On (12\" Version)"}) as vault:  # fmt: skip
        assert looked_up(vault).found == 1
        said = kept(vault, "noontide")
        assert (said["by"], said["musicbrainz"]["id"]) == ("songs", number(1, 40))
        assert said["text"]["text"] == "They were three."
        # An album before a single, an earlier before a later one, and never a compilation.
        assert [one["title"] for one in said["records"]] == ["High and Low", "Low and High", "Take Me On"]  # fmt: skip
        assert stands(vault) == {"Noon Tide": "40"}
        assert len(aha.of("MusicBrainz")) == 2 and len(aha.of("Cover Art Archive")) == 1
        # It is on the page, in both sizes, and stays there; nothing is asked twice.
        [(mark,)] = vault.database.execute("SELECT cover FROM cx_name WHERE cover IS NOT NULL")
        assert all((vault.covers / f"{mark}-{size}.jpg").is_file() for size in ("s", "l"))
        index.write(vault)
        page = (vault.root / ".qaudio/page/data/names.js").read_text("utf-8")
        assert mark in page and '"pictures":{}' in page
        assert not lookup.LookingUp(vault)
        [one] = lookup.missing(vault)
        assert (one.photo, one.text) == ("none", None)  # a cover is no photo


def test_a_photo_goes_before_a_cover(tmp_path: Path, aha: MadeUp) -> None:
    aha.entities["Q40"]["claims"] = {"P18": ["Noon.jpg"]}
    aha.pictures["Noon.jpg"] = {"Artist": "Inês Lobo", "LicenseShortName": "CC0"}
    with vault_of(tmp_path / "v", {**HITS, "ARTIST": "Noon Tide", "TITLE": "Take Me On"}) as vault:
        looked_up(vault)
        assert not stands(vault) and not aha.of("Cover Art Archive")
        assert not lookup.missing(vault)


def test_without_a_cover_there_the_next_album_is_tried(tmp_path: Path, aha: MadeUp) -> None:
    aha.covers -= {number(3, 40), number(3, 54)}
    with vault_of(tmp_path / "v", {**HITS, "ARTIST": "Noon Tide", "TITLE": "Take Me On"}) as vault:
        looked_up(vault)
        assert stands(vault) == {"Noon Tide": "53"}
        many = len(aha.asked)
        looked_up(vault)
        assert len(aha.asked) == many


def test_a_cover_that_could_not_be_had_is_asked_for_the_next_time(tmp_path: Path, aha: MadeUp) -> None:  # fmt: skip
    aha.trouble["Cover Art Archive"] = 403
    with vault_of(tmp_path / "v", {**HITS, "ARTIST": "Noon Tide", "TITLE": "Take Me On"}) as vault:
        assert lookup.LookingUp(vault).finish().waiting == 1
        aha.trouble.clear()
        aha.asked.clear()
        looked_up(vault)
        assert stands(vault) == {"Noon Tide": "40"} and not aha.of("MusicBrainz")


def test_the_right_one_or_none(tmp_path: Path, aha: MadeUp) -> None:
    """Two of one name who both have such a song; a song that somebody of another name has; one that nobody has."""
    aha.songs.append(sung("Angel", [aha.artists[number(1, 40)]], [album(40, "High and Low")]))
    aha.songs.append(sung("Angel", [aha.artists[number(1, 41)]], [album(41, "Elsewhere")]))
    aha.songs.append(sung("Salt", [Artist(number(1, 42), "Noon Tide Trio")], [album(42, "Trio")]))
    for at, title in enumerate(("Angel", "Salt", "Nowhere")):
        with vault_of(tmp_path / str(at), {**HITS, "ARTIST": "Noon Tide", "TITLE": title}) as vault:
            assert looked_up(vault).nobody == 1 and not stands(vault)
            assert not lookup.to_check(vault)  # (a thousand such questions would help nobody)
            assert [(one.photo, one.text) for one in lookup.missing(vault)] == [("few", "few")]
            assert not lookup.LookingUp(vault)
    # The songs together tell what one alone does not.
    two = [{**HITS, "ARTIST": "Noon Tide", "TITLE": title} for title in ("Angel", "Take Me On")]
    with vault_of(tmp_path / "two", *two) as vault:
        looked_up(vault)
        assert kept(vault, "noontide")["musicbrainz"]["id"] == number(1, 40)


def test_who_has_something_of_their_own_here_can_be_chosen(tmp_path: Path, aha: MadeUp) -> None:
    with vault_of(tmp_path / "v", {"ARTIST": "Noon Tide", "TITLE": "Nowhere"}, {**HITS, "ARTIST": "!!!", "TITLE": "?"}) as vault:  # fmt: skip
        assert looked_up(vault).to_check == 1
        [(one, said)] = lookup.to_check(vault)
        assert [it["albums"] for it in said["candidates"]] == [["High and Low"], ["Elsewhere"]]
        assert one.songs == ["Nowhere"]


@pytest.mark.parametrize("name", ["Noon Tide & Ana Reis", "Ana Reis and Noon Tide", "Noon Tide with Ana Reis"])  # fmt: skip
def test_several_together_get_a_cover_and_nobodys_photo(tmp_path: Path, aha: MadeUp, name: str) -> None:  # fmt: skip
    band, ana = aha.artists[number(1, 40)], Artist(number(1, 43), "Ana Reis")
    aha.songs.append(sung("Two Boats", [band, ana], [
        album(55, "Duets", "1980", by=VARIOUS), album(56, "Ana's Own", "1986", by=["Ana Reis"]), album(57, "Someone's", "1979", by=["Rui Prado"]),
    ]))  # fmt: skip
    aha.covers |= {number(3, one) for one in (55, 56, 57)}
    with vault_of(tmp_path / "v", {**HITS, "ARTIST": name, "TITLE": "Two Boats"}) as vault:
        report = looked_up(vault)
        assert (report.found, report.together) == (0, 1)
        assert stands(vault) == {name: "56"}
        assert [(one.photo, one.text) for one in lookup.missing(vault)] == [("together", "together")]  # fmt: skip
        assert not lookup.LookingUp(vault)


def test_who_was_not_told_by_an_older_qaudio_is_asked_about_once_more(tmp_path: Path, aha: MadeUp) -> None:  # fmt: skip
    songs = [{"ARTIST": "Noon Tide", "TITLE": "Take Me On"}]
    with vault_of(tmp_path / "v", *songs) as vault:
        looked_up(vault)
        file = found.path(vault, "artist", "noontide")
        old = {key: value for key, value in kept(vault, "noontide").items() if key in ("version", "kind", "name", "key", "asked_at", "asked_as", "albums")}  # fmt: skip
        for state in ({"state": "check", "candidates": []}, {"state": "nobody"}):
            file.write_text(json.dumps({**old, **state}))
            assert [one.photo for one in lookup.missing(vault)] == ["waiting"]
            assert looked_up(vault).found == 1 and not lookup.LookingUp(vault)
        # So is one who was found, and has neither a photo nor an album with a cover.
        file.write_text(json.dumps({**old, "state": "found", "ways": 2, "language": "en"}))
        assert looked_up(vault).found == 1 and stands(vault) == {"Noon Tide": "40"}


def test_somebody_with_an_album_here_that_is_not_theirs_there(tmp_path: Path, aha: MadeUp) -> None:  # fmt: skip
    """The album tells nothing, as with a collection of one's own: the songs do."""
    with vault_of(tmp_path / "v", {"ARTIST": "Noon Tide", "ALBUM": "My Mix", "TITLE": "Take Me On"}) as vault:  # fmt: skip
        assert looked_up(vault).found == 1
        assert kept(vault, "noontide")["by"] == "songs"


def test_an_artist_found_by_an_album_without_a_cover(tmp_path: Path, aha: MadeUp) -> None:
    aha.covers -= {number(3, 40)}
    aha.artists[number(1, 40)].albums += [album(58, "Best", "1980", **{"secondary-types": ["Compilation"]}), album(59, "Third", "1992")]  # fmt: skip
    aha.covers |= {number(3, 58), number(3, 59)}
    with vault_of(tmp_path / "v", {"ARTIST": "Noon Tide", "ALBUM": "High and Low"}) as vault:
        looked_up(vault)
        assert stands(vault) == {"Noon Tide": "59"}


def test_the_owner_can_leave_it(tmp_path: Path, aha: MadeUp) -> None:
    with vault_of(tmp_path / "v", {**HITS, "ARTIST": "Noon Tide", "TITLE": "Take Me On"}) as vault:
        (vault.folder / "names.yaml").write_text("leave: [Noon Tide]\n")
        assert not lookup.LookingUp(vault)


def test_the_cover_outlives_a_rebuild(
    tmp_path: Path, aha: MadeUp, source: Any
) -> None:  # noqa: F811
    source("Take Me On", "Noon Tide", "Hits of 1985", owner="Various Artists")
    assert run("import", source.folder, "--to", tmp_path / "v") == 0
    with Vault.open(tmp_path / "v", read_only=True) as vault:
        before = stands(vault)
    assert before == {"Noon Tide": "40"}
    commands.rebuild(tmp_path / "v")
    with Vault.open(tmp_path / "v", read_only=True) as vault:
        assert stands(vault) == before
