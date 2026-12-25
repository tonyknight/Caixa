"""Copies that browsers can play of files that they cannot, in `.qaudio/playable/` (D10). For what lies in a
folder of which nothing is changed, and for what a person put into a vault by hand."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

from qaudio import convert, ffmpeg, reading, sound
from qaudio.errors import QaudioError
from qaudio.parallel import Workers
from qaudio.reading import Cancelled, Progress, never
from qaudio.vault import FOLDER, Vault

NAME = "playable"


@dataclass
class Copies:
    made: int = 0
    failed: list[tuple[str, str]] = field(default_factory=list)  # and why
    waiting: int = 0  # for FFmpeg to be installed
    stopped: bool = False


def keep(
    vault: Vault,
    workers: Workers,
    changed: set[int],
    progress: Progress | None = None,
    cancelled: Cancelled = never,
) -> Copies:
    """Make those that are missing, and remove those that belong to nothing any more."""
    ask, root = vault.database.execute, vault.root
    copies = Copies()
    wanted: list[tuple[int, str, str]] = []
    used: set[str] = set()
    found: list[tuple[str, int]] = []
    made_before = {file.stem: f"{FOLDER}/{NAME}/{file.name}" for file in vault.playable.glob("*")}
    for number, path, heard, there, why in ask(
        "SELECT recording_id, file_path, sound_sha256, playable_path, read_error FROM cx_recording WHERE NOT plays_as_it_is"
        " AND missing_since IS NULL"
    ).fetchall():
        if there and heard in there and (root / there).is_file():
            used.add(there)
        elif heard in made_before:  # (the database is new)
            used.add(made_before[heard])
            found.append((made_before[heard], number))
        elif why is None:
            wanted.append((number, path, heard))
    with vault.database:
        for there, number in found:
            ask("UPDATE cx_recording SET playable_path = ? WHERE recording_id = ?", (there, number))
            changed.add(number)
        for number, there in ask(
            "SELECT recording_id, playable_path FROM cx_recording WHERE playable_path IS NOT NULL"
        ).fetchall():
            if there not in used:
                ask(
                    "UPDATE cx_recording SET playable_path = NULL WHERE recording_id = ?", (number,)
                )
                changed.add(number)
    if vault.playable.is_dir():
        for file in vault.playable.iterdir():
            if f"{FOLDER}/{NAME}/{file.name}" not in used:
                file.unlink()
    if ffmpeg.tool() is None:
        copies.waiting = len(wanted)
        return copies
    done = 0

    def work(
        piece: Sequence[tuple[int, str, str]],
    ) -> tuple[Sequence[tuple[int, str, str]], list[tuple[str, str]]]:
        given = [(str(root / path), str(vault.playable / heard)) for _number, path, heard in piece]
        return piece, reading.one_by_one(workers, _make, given, lambda one: ("", reading.TOO_MUCH))

    for piece, made in workers.in_order(work, reading.pieces(wanted, reading.KNOW), cancelled):
        with vault.database:
            for (number, path, _heard), (name, why) in zip(piece, made):
                if why:
                    copies.failed.append((path, why))
                    continue
                ask(
                    "UPDATE cx_recording SET playable_path = ? WHERE recording_id = ?",
                    (f"{FOLDER}/{NAME}/{name}", number),
                )
                changed.add(number)
                copies.made += 1
        done += len(piece)
        if progress is not None:
            progress("converting", len(wanted), done, piece[-1][1])
    copies.stopped = done < len(wanted)
    return copies


def _make(files: Sequence[tuple[str, str]]) -> list[tuple[str, str]]:
    """In a worker's process: the name of each copy, or why there is none."""
    done = []
    for source, target in files:
        try:
            said = sound.look(Path(source))
            if said is None:
                raise QaudioError("there is no sound in it that can be read")
            Path(target).parent.mkdir(parents=True, exist_ok=True)
            half = Path(f"{target}.half{convert.ending(said)}")
            try:
                convert.convert(Path(source), said, half)
                made = half.replace(target + convert.ending(said))
            finally:
                half.unlink(missing_ok=True)
            done.append((made.name, ""))
        except (OSError, QaudioError) as error:
            done.append(
                ("", (error.strerror if isinstance(error, OSError) else None) or str(error))
            )
    return done
