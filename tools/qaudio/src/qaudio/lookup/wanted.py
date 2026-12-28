"""Who and what is looked up (D24): every artist and show, their albums, and anyone else who is credited on ten recordings
or more."""

from __future__ import annotations

from collections import defaultdict

from qaudio import answers, names
from qaudio.lookup.matching import Here, Wanted, choice, page
from qaudio.vault import Vault

MANY = 10  # recordings
SONGS = 3  # of an artist, by which they are told from others
SHOWN = "missing_since IS NULL"


def wanted(vault: Vault) -> list[Wanted]:
    """Those with the most recordings first, and those with a folder before the others."""
    asked = vault.purpose.look_up
    found = _people(vault) if "artist" in asked else []
    if "album" in asked:
        found += _of_many(vault)
    if "show" in asked:
        found += _shows(vault)
    return found


def _people(vault: Vault) -> list[Wanted]:
    ask = vault.database.execute
    albums: dict[int, list[Here]] = defaultdict(list)
    for who, *album in ask(
        "SELECT name_id, release_key, cx_album, cx_year, musicbrainz_release_group_id, cover FROM cx_release WHERE name_id IS NOT NULL"
        f" AND release_id IN (SELECT release_id FROM cx_recording WHERE {SHOWN}) ORDER BY release_id"
    ):
        albums[who].append(Here(*album))
    alone = {
        who for (who,) in ask(
            "SELECT DISTINCT name_id FROM cx_credit JOIN cx_recording USING (recording_id)"
            f" WHERE role = 'artist' AND release_id IS NULL AND {SHOWN}"
        )
    }  # fmt: skip
    many = dict(
        ask(
            "SELECT name_id, count(DISTINCT recording_id) FROM cx_credit JOIN cx_recording USING (recording_id)"
            f" WHERE role NOT IN ('show', 'station') AND {SHOWN} GROUP BY 1"
        )
    )
    titles: dict[int, list[str]] = defaultdict(list)
    for who, title in ask(
        "SELECT name_id, cx_title FROM cx_credit JOIN cx_recording USING (recording_id)"
        f" WHERE role = 'artist' AND cx_title IS NOT NULL AND {SHOWN}"
    ):
        titles[who].append(title)
    found = []
    for who, recordings in many.items():
        few = who not in albums and who not in alone and recordings < MANY
        if not few or who in titles:
            one = _one(vault, "artist", who, recordings, albums.get(who, []))
            one.songs, one.few = choice(titles[who], SONGS), few
            found.append(one)
    has = {one.key for one in found if one.albums}
    return sorted(
        _kept(vault, found), key=lambda one: (one.key not in has, -one.recordings, one.key)
    )


def _of_many(vault: Vault) -> list[Wanted]:
    """Albums of many artists: by their number only, as nobody's albums tell which is meant."""
    return [
        Wanted(
            "album", title, key, frozenset({names.key(title)}), recordings, number, picture=cover
        )
        for key, title, number, cover, recordings in vault.database.execute(
            "SELECT release_key, cx_album, musicbrainz_release_group_id, a.cover, count(*) FROM cx_release a JOIN cx_recording USING (release_id)"
            f" WHERE of_many_artists AND musicbrainz_release_group_id IS NOT NULL AND {SHOWN} GROUP BY release_id ORDER BY 5 DESC, 1"
        )
    ]


def _shows(vault: Vault) -> list[Wanted]:
    found = []
    for who, recordings, first, last in vault.database.execute(
        f"SELECT show_id, count(*), min(cx_year), max(cx_year) FROM cx_recording WHERE show_id IS NOT NULL AND {SHOWN} GROUP BY 1"
    ):
        one = _one(vault, "show", who, recordings, [])
        one.years = (first, last) if first else None
        if one.picture is None:  # that of its files is its picture: none is fetched
            [(one.picture,)] = vault.database.execute("SELECT cover FROM cx_name WHERE name_id = ?", (who,))  # fmt: skip
        found.append(one)
    return sorted(_kept(vault, found), key=lambda one: (-one.recordings, one.key))


def _one(vault: Vault, kind: str, who: int, recordings: int, albums: list[Here]) -> Wanted:
    ask = vault.database.execute
    [(name, key, number, link)] = ask(
        "SELECT name, name_key, musicbrainz_id, link FROM cx_name WHERE name_id = ?", (who,)
    )
    written = ask("SELECT spelling FROM cx_spelling WHERE name_id = ?", (who,))
    keys = frozenset({names.key(name), *(names.key(one) for (one,) in written)})
    pages = filter(any, map(page, (link or "").splitlines()))
    chosen, entity = next(pages, (None, None))
    picture = ask("SELECT picture FROM cx_portrait WHERE name_id = ?", (who,)).fetchone()
    return Wanted(
        kind, name, key, keys, recordings, chosen or (None if entity else number), entity,
        chosen=bool(chosen or entity), albums=albums, picture=picture and picture[0],
    )  # fmt: skip


def _kept(vault: Vault, all: list[Wanted]) -> list[Wanted]:
    """Without those about whom the owner wants nothing looked up."""
    said = answers.read(vault.folder / answers.FILE)
    return [one for one in all if not said.leaves(one.key)]
