"""Who has no photo or no text, and why (Rules, section 15)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from qvideo import answers
from qvideo.lookup import found
from qvideo.vault import Vault

# Why there is none, in the order in which something can be done about it. What each means in words is in `telling.py`.
WHY = ("check", "left", "waiting", "off", "none", "nobody", "together", "gone", "leave")
OF_TEXTS = {"Wikidata", "Wikipedia"}  # the sources that a text needs
OF_PHOTOS = OF_TEXTS | {"Wikimedia Commons", "pictures"}
EVERYONE = """
    SELECT name, name_key, count(DISTINCT video_id),
        EXISTS (SELECT 1 FROM cx_portrait p WHERE p.name_id = n.name_id AND picture IS NOT NULL),
        EXISTS (SELECT 1 FROM cx_about a WHERE a.name_id = n.name_id AND trim(body) != '')
    FROM cx_name n JOIN cx_credit USING (name_id) JOIN cx_video USING (video_id)
    WHERE role = 'artist' AND missing_since IS NULL
    GROUP BY name_id ORDER BY sort_name COLLATE NOCASE, name_id"""


@dataclass(frozen=True)
class Missing:
    """An artist without a photo or without a text."""

    name: str
    videos: int
    photo: str | None  # why there is none, one of `WHY`; None: there is one
    text: str | None


def missing(vault: Vault, owed: dict[str, bool]) -> list[Missing]:
    """All of them, by the alphabet. `owed`: who would be asked about now, by key, and whether they are new."""
    said_so = answers.read(vault.folder / answers.FILE)
    all = []
    for name, key, many, photo, text in vault.database.execute(EVERYONE):
        if photo and text:
            continue
        if said_so.leaves(key):
            why = "leave", "leave"
        else:
            why = _why(vault, found.read(found.path(vault, key)), owed.get(key))
        all.append(Missing(name, many, None if photo else why[0], None if text else why[1]))
    return all


def _why(vault: Vault, said: dict[str, Any] | None, owed: bool | None) -> tuple[str, str]:
    """Why there is no photo, and why no text, of one who is looked up. `owed`: True when all is to be asked, False when
    only the texts and the picture are."""
    if owed or said is None:
        return ("waiting", "waiting") if vault.config.look_up else ("off", "off")
    if said["state"] != "found":
        return str(said["state"]), str(said["state"])
    left, mine = set(said.get("left", [])), said.get("written") or {}
    photo = "left" if left & OF_PHOTOS else "gone" if "picture" in mine else "none"
    text = "left" if left & OF_TEXTS else "none" if "text" not in said else "gone" if "fields" in mine else "waiting"  # fmt: skip
    return photo, text
