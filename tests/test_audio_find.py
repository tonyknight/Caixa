"""Artists, albums and songs in the box's find box (Phase1-QaudioIntegration, D3, D4, D17, R7, R8, R10)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import parse_qs

import pytest
from qaudio import commands

from caixa.audio import find
from caixa.service import Service
from fixtures import family


@pytest.fixture
def service(tmp_path: Path, fixture_family: Any) -> Iterator[Service]:
    """A box with a chat in it."""
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
    take(
        made,
        "whatsapp",
        fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt",
    )
    yield made
    made.close()


def take(service: Service, collector: str, source: Path) -> None:
    done = service.wait(service.import_start(collector, str(source), {})["id"], 300)
    assert done["status"] == "done" and not done["result"]["warnings"], done["error"]


def piece(file: Path) -> list[dict[str, Any]]:
    text = file.read_text(encoding="utf-8")
    return json.loads(text[len("Caixa.piece(") : -3])["rows"]


def under(box: Path, letter: str) -> list[dict[str, Any]]:
    """What the page finds under a letter, as it reads it from the folder."""
    names = [
        name
        for row in piece(box / ".data" / "find-1.js")
        if row["l"] == letter
        for name in row["p"]
    ]
    return [row for name in names for row in piece(box / name)]


def said(link: str) -> dict[str, str]:
    page, _, rest = link.partition("#")
    assert page == "Audio/index.html"
    return {name: value for name, [value] in parse_qs(rest).items()}


def test_all_is_found_with_its_vault_and_leads_there(
    service: Service, audio_vaults: Path, tmp_path: Path
) -> None:
    box = tmp_path / "Box"
    chat = {letter: under(box, letter) for letter in "abcdefghijklmnopqrstuvwxyz"}
    take(service, "audio", audio_vaults)
    for name, centre, one in (("Songs", "artist", "song"), ("Old Time Radio", "show", "episode")):
        vault = box / "Audio" / name
        for who in commands.everyone(vault):
            rows = [
                row
                for row in under(box, who.name[0].lower())
                if row["k"] == centre and row["n"] == who.name
            ]
            assert len(rows) == (centre in who.roles)
            for row in rows:
                assert said(row["h"]) == {"vault": name, centre: who.name} and row["s"].endswith(
                    f" · {name}"
                )
        for album in commands.albums(vault):
            [row] = [
                row for row in under(box, find_letter(album.title))
                if row["k"] == "album" and row["n"] == album.title and row.get("w") == album.by
            ]  # fmt: skip
            assert (
                said(row["h"])["album"] == album.title and said(row["h"]).get("artist") == album.by
            )
        for song in commands.recordings(vault):
            [row] = [
                row for row in under(box, find_letter(song.title))
                if row["k"] == one and said(row["h"])["recording"] == song.fingerprint[:16]
            ]  # fmt: skip
            assert row["n"] == song.title and row.get("w", "") == ", ".join(song.by)
    # What was there is as it was, and the page itself loads none of this before something is typed.
    for letter, rows in chat.items():
        assert [
            row
            for row in under(box, letter)
            if row["k"] not in ("artist", "show", "album", "song", "episode")
        ] == rows
    assert (
        "find-1.js" not in (box / "index.html").read_text(encoding="utf-8").split("<script", 1)[0]
    )
    # Undone, none of it is left.
    done = service.wait(service.import_undo()["id"], 300)
    assert done["status"] == "done"
    assert {letter: under(box, letter) for letter in chat} == chat


def find_letter(title: str) -> str:
    """A letter that a title is under: that of its last word (which is not one of the small ones here)."""
    from chattr import find as pieces

    return pieces.letter(title.split()[-1])


def test_nobody_in_it_becomes_an_identity(service: Service, audio_vaults: Path) -> None:
    def all_of_it() -> dict[str, list[Any]]:
        with service._require_box().master(read_only=True) as master:
            ask = master.connection.execute
            tables = [
                str(name)
                for name, in ask("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY 1")
            ]
            return {name: [tuple(row) for row in ask(f'SELECT * FROM "{name}"')] for name in tables}

    before = all_of_it()
    take(service, "audio", audio_vaults)
    after = all_of_it()
    # That it was imported is all the box's own database says of it.
    assert {name for name in after if after[name] != before.get(name)} <= {
        "imports",
        "sqlite_sequence",
    }
    assert len(after["imports"]) == len(before["imports"]) + 2
    assert not {"found_names", "people"} & {name for name in after if after[name] != before[name]}


def test_a_vault_that_cannot_be_read_is_passed_over(
    service: Service, audio_vaults: Path, tmp_path: Path
) -> None:
    take(service, "audio", audio_vaults)
    box = service._require_box()
    both = find.rows(box)
    (tmp_path / "Box" / "Audio" / "Songs" / ".qaudio" / "data" / "qaudio.db").write_bytes(
        b"no database"
    )
    radio = find.rows(box)
    assert radio == [row for row in both if "vault=Old%20Time%20Radio" in row["h"]] != []
    shutil.rmtree(tmp_path / "Box" / "Audio")
    assert find.rows(box) == []
