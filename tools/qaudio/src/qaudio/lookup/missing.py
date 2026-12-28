"""Who has no photo or no text, and why (Rules, section 14)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from qaudio import answers
from qaudio.lookup import found
from qaudio.vault import Vault

# Why there is none, in the order in which something can be done about it. What each means in words is in `telling.py`.
WHY = ("check", "left", "waiting", "off", "none", "nobody", "few", "together", "gone", "leave")
OF_TEXTS = {"Wikidata", "Wikipedia"}  # the sources that a text needs
OF_PHOTOS = OF_TEXTS | {"Wikimedia Commons", "pictures"}
EVERYONE = """
    SELECT name_id, name, name_key, (SELECT count(DISTINCT recording_id) FROM cx_credit c JOIN cx_recording USING (recording_id)
        WHERE c.name_id = n.name_id AND role = :centre AND missing_since IS NULL) AS many,
        EXISTS (SELECT 1 FROM cx_portrait p WHERE p.name_id = n.name_id AND picture IS NOT NULL)
            OR (:centre = 'show' AND cover IS NOT NULL),
        EXISTS (SELECT 1 FROM cx_about a WHERE a.name_id = n.name_id AND trim(body) != '')
    FROM cx_name n WHERE many OR EXISTS (SELECT 1 FROM cx_release a JOIN cx_recording USING (release_id)
        WHERE a.name_id = n.name_id AND missing_since IS NULL)
    ORDER BY sort_name COLLATE NOCASE, name_id"""


@dataclass(frozen=True)
class Missing:
    """An artist, or a show, without a photo or without a text."""

    kind: str
    name: str
    recordings: int
    photo: str | None  # why there is none, one of `WHY`; None: there is one
    text: str | None


def missing(vault: Vault, owed: dict[tuple[str, str], bool]) -> list[Missing]:
    """All of them, by the alphabet. `owed`: who would be asked about now, by kind and key, and whether they are new."""
    kind = vault.purpose.centre
    said_so = answers.read(vault.folder / answers.FILE)
    all = []
    for _number, name, key, many, photo, text in vault.database.execute(EVERYONE, {"centre": kind}):
        if photo and text:
            continue
        if said_so.leaves(key):
            why = "leave", "leave"
        else:
            said = found.read(found.path(vault, kind, key))
            why = _why(vault, said, owed.get((kind, key)))
        all.append(Missing(kind, name, many, None if photo else why[0], None if text else why[1]))
    return all


def _why(vault: Vault, said: dict[str, Any] | None, owed: bool | None) -> tuple[str, str]:
    """Why there is no photo, and why no text, of one who is looked up. `owed`: True when all is to be asked, False when
    only the texts and the picture are."""
    if owed is None and said is None and vault.config.look_up:
        return "few", "few"  # (not even a title is known, by which to ask)
    if owed or said is None:
        return ("waiting", "waiting") if vault.config.look_up else ("off", "off")
    if said["state"] != "found":
        why = "few" if said.get("by") == "songs" else str(said["state"])
        return why, why
    left, mine = set(said.get("left", [])), said.get("written") or {}
    photo = "left" if left & OF_PHOTOS else "gone" if "picture" in mine else "waiting" if owed is False else "none"  # fmt: skip
    text = "left" if left & OF_TEXTS else "none" if "text" not in said else "gone" if "fields" in mine else "waiting"  # fmt: skip
    return photo, text
