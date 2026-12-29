"""Following what the owner says of names, in `.qvideo/names.yaml` (Rules, section 8). It may be changed by hand at any time; the
next import or scan does what it says."""

from __future__ import annotations

import json
from typing import Iterator

from qvideo import answers, names
from qvideo.answers import Answers
from qvideo.vault import Vault


def follow(vault: Vault) -> bool:
    """Do what the answers say, when that is not what they said the last time; whether it is. The videos that this concerns are
    marked, to be read again."""
    ask = vault.database.execute
    [(before,)] = ask("SELECT answers_said FROM cx_vault")
    said = answers.read(vault.folder / answers.FILE)
    was = json.loads(before) if before else {}
    if was.get("names", Answers().text()) == said.text():
        return False
    old = answers.of(was.get("names", ""))
    keys = {names.key(one) for one in _concerned(old, said)}
    with vault.database:
        who = {
            name_id for name_id, spelling in ask("SELECT name_id, spelling FROM cx_spelling").fetchall()
            if names.key(spelling) in keys
        }  # fmt: skip
        for name_id in who:
            ask(
                "UPDATE cx_video SET reader_version = 0 WHERE video_id IN (SELECT video_id FROM cx_credit WHERE name_id = ?)",
                (name_id,),
            )
        # They are found anew as their videos are read: who is one may be another now.
        vault.database.executemany("DELETE FROM cx_name WHERE name_id = ?", ((one,) for one in who))
        for name_id, key, link in ask("SELECT name_id, name_key, link FROM cx_name").fetchall():
            if said.link(key) != link:
                ask("UPDATE cx_name SET link = ? WHERE name_id = ?", (said.link(key), name_id))
        now = json.dumps({**was, "names": said.text()}, ensure_ascii=False)
        ask("UPDATE cx_vault SET answers_said = ?", (now,))
    return True


def _concerned(old: Answers, new: Answers) -> Iterator[str]:
    """Every name of which something else is said now, but for its pages."""

    def facts(said: Answers) -> set[tuple[str, ...]]:
        return {
            *(("same", shown, *sorted(others)) for shown, others in said.same.items()),
            *(("different", *some) for some in said.different),
            *(("several", name, *who) for name, who in said.several.items()),
        }

    for fact in facts(old) ^ facts(new):
        yield from fact[1:]


def marked(vault: Vault) -> list[str]:
    """The videos that are there and are to be read again."""
    return [path for (path,) in vault.database.execute(
        "SELECT file_path FROM cx_video WHERE reader_version = 0 AND missing_since IS NULL ORDER BY video_id")]  # fmt: skip
