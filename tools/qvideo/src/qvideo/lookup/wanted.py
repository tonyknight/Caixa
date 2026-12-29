"""Who is looked up: every artist, and any guest on ten videos or more. Nobody of a vault of home videos."""

from __future__ import annotations

from collections import defaultdict

from qvideo import answers, names
from qvideo.lookup.matching import Wanted, choice, page
from qvideo.vault import Vault

MANY = 10  # videos of a guest
SONGS = 3  # of an artist, by which they are told from others
SHOWN = "missing_since IS NULL"


def wanted(vault: Vault) -> list[Wanted]:
    """Those with the most videos first."""
    if "artist" not in vault.purpose.look_up:
        return []
    ask, said = vault.database.execute, answers.read(vault.folder / answers.FILE)
    own: dict[int, int] = defaultdict(int)
    many: dict[int, int] = defaultdict(int)
    titles: dict[int, list[str]] = defaultdict(list)
    for who, role, title in ask(
        f"SELECT name_id, role, cx_title FROM cx_credit JOIN cx_video USING (video_id) WHERE {SHOWN} ORDER BY video_id"
    ):
        own[who] += role == "artist"
        many[who] += 1
        if title:
            titles[who].append(title)
    keys: dict[int, set[str]] = defaultdict(set)
    for who, spelling in ask("SELECT name_id, spelling FROM cx_spelling"):
        keys[who].add(names.key(spelling))
    pictures = dict(ask("SELECT name_id, picture FROM cx_portrait"))
    found = []
    for who, name, key, number, link in ask("SELECT name_id, name, name_key, musicbrainz_id, link FROM cx_name"):  # fmt: skip
        if not (own[who] or many[who] >= MANY) or said.leaves(key):
            continue
        pages = filter(any, map(page, (link or "").splitlines()))
        chosen, entity = next(pages, (None, None))
        found.append(Wanted(
            name, key, frozenset({names.key(name), *keys[who]}), many[who], chosen or (None if entity else number), entity,
            chosen=bool(chosen or entity), songs=choice(titles[who], SONGS), picture=pictures.get(who),
        ))  # fmt: skip
    return sorted(found, key=lambda one: (-one.videos, one.key))
