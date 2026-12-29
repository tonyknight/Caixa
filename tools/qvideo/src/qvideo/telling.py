"""How an import or a scan ended, in a few plain lines. What is no video is nobody's concern."""

from __future__ import annotations

from typing import Iterable, Sequence

from qvideo import playlists
from qvideo.files import size_in_words
from qvideo.importer import SAME, THERE, Result
from qvideo.purposes import Purpose
from qvideo.reading import CLIP, PROTECTED
from qvideo.scan import Report

PLAYLISTS = ("playlist", "playlists")
SOME = 10  # lines of a long list that are shown


def count(number: int, words: tuple[str, str] = ("file", "files")) -> str:
    return f"{number:,} {words[0] if number == 1 else words[1]}"


def left(took: float, done: int, total: int) -> str:
    """How long the rest takes, when as many were done in so many seconds; nothing while that cannot be judged."""
    if took < 3 or not 0 < done < total:
        return ""
    minutes = took / done * (total - done) / 60
    if minutes < 1:
        return ", less than a minute left"
    if minutes < 90:
        return f", about {count(round(minutes), ('minute', 'minutes'))} left"
    return f", about {round(minutes / 60)} hours left"


def _some(lines: Iterable[str]) -> list[str]:
    lines = list(lines)
    more = [f"  and {len(lines) - SOME:,} more, all in the log"] if len(lines) > SOME + 1 else []
    return [f"  {line}" for line in (lines[:SOME] if more else lines)] + more


def coming(result: Result, purpose: Purpose) -> str:
    """What is about to come in, and the room it takes."""
    if not result.videos:
        return ""
    said = f"{count(result.videos, purpose.words['video'])}, {size_in_words(result.bytes)}."
    if result.move and result.needed < result.bytes // 2:
        return f"{said} They are on the same disk, so moving them takes almost no room."
    return f"{said} The disk has {size_in_words(result.free)} free."


def imported(result: Result, purpose: Purpose) -> str:
    """How an import ended, or would end."""
    words, would = purpose.words["video"], result.dry_run
    done = result.of("transferred")
    lines = [coming(result, purpose)] if would and done else []
    if done:
        lines.append(f"{count(len(done), words)} {'would come' if would else 'came'} in.")
    else:
        lines.append("Nothing new would come in." if would else "Nothing new came in.")
    for folder, one_says, several_say in (
        ("Unsorted", "1 of them says not whose it is, and is", "of them say not whose they are, and are"),
        ("Undated", "1 of them has no date, and is", "of them have no date, and are"),
    ):  # fmt: skip
        if many := sum(one.destination.startswith(f"{folder}/") for one in done):
            lines.append(f"  {one_says if many == 1 else f'{many:,} {several_say}'} in {folder}.")
    if named := [one for one in done if one.renamed]:
        lines.append(f"  {'1 of them has' if len(named) == 1 else f'{len(named):,} of them have'} a number behind the name now, as another there is called the same:")  # fmt: skip
        lines += _some(one.destination for one in named)
    if not_played := sum(one.plays == "no" for one in done):
        lines.append(
            "  1 of them is of a kind that browsers do not play. It is on the page, and opens in another program."
            if not_played == 1
            else f"  {not_played:,} of them are of kinds that browsers do not play. They are on the page, and open in another program."
        )
    reasons = result.reasons
    if again := [*reasons.pop(THERE, []), *reasons.pop(SAME, [])]:
        lines.append(
            f"{count(len(again), words)} {'was' if len(again) == 1 else 'were'} there already."
        )
        if more := [one for one in again if one.tags]:
            lines.append("  The name of the one that was left has a tag that the other lacks:")
            lines += _some(f"{', '.join(one.tags)}: {one.source}  (there: {one.destination})" for one in more)  # fmt: skip
    if kept := reasons.pop(PROTECTED, []):
        one = len(kept) == 1
        lines.append(
            f"{count(len(kept), words)} {'is' if one else 'are'} copy-protected: no browser can play {'it' if one else 'them'}, so {'it was' if one else 'they were'} left where {'it is' if one else 'they are'}."
        )
        lines += _some(str(left.source) for left in kept)
    if clips := reasons.pop(CLIP, []):
        one = len(clips) == 1
        lines.append(
            f"{count(len(clips), ('clip', 'clips'))} of {'a Live Photo' if one else 'Live Photos'} stayed with {'its photo' if one else 'their photos'}."
        )
    for reason, others in reasons.items():
        lines.append(f"{count(len(others))} left where they are: {reason}")
    lines += _playlists(result.playlists, purpose)
    lines += _failed(
        [(str(one.source), one.reason) for one in result.of("failed")] + result.playlists.failed
    )
    if result.stopped:
        lines.append(
            "Stopped before the end. What came in is safe; the same import again goes on from there."
        )
    if would:
        lines.append("Nothing was written.")
    elif result.log:
        lines.append(f"The log: {result.log}")
    return "\n".join(lines)


def scanned(report: Report, purpose: Purpose) -> str:
    """What a scan found."""
    words = purpose.words["video"]
    lines = [
        f"{count(len(paths), words)} {what}"
        for paths, what in (
            (report.added, "new."), (report.changed, "changed, and read again."), (report.again, "read again."), (report.moved, "moved or renamed."),
            (report.filed, "out of Unsorted or Undated: now they have a place."), (report.found_again, "there again."),
            (report.missing, "missing. They are kept in mind, in case they are only elsewhere for now."),
        ) if paths
    ]  # fmt: skip
    lines += _playlists(report.playlists, purpose)
    if not lines and not report.stopped:
        lines.append("Nothing has changed.")
    if protected := sum(why == PROTECTED for _path, why in report.left):
        lines.append(
            f"{count(protected, words)} copy-protected, so not in the list: no browser can play {'it' if protected == 1 else 'them'}."
        )
    lines += _failed(report.failed + report.playlists.failed)
    if report.stopped:
        lines.append("Stopped before the end. Run it again to go on.")
    if report.log:
        lines.append(f"The log: {report.log}")
    return "\n".join(lines)


def rebuilt(report: Report, purpose: Purpose) -> str:
    """What came of making the database again."""
    if report.stopped:
        return "Stopped. The database there was is as it was."
    lines = [f"The database is made again: {count(len(report.added), purpose.words['video'])}."]
    lines += _failed(report.failed + report.playlists.failed)
    if report.log:
        lines.append(f"The log: {report.log}")
    return "\n".join(lines)


def _playlists(report: playlists.Report, purpose: Purpose) -> list[str]:
    lines = []
    if report.changed:
        them = "it" if len(report.changed) == 1 else "them"
        lost = (
            f"; {count(report.lost, purpose.words['video'])} in {them} not here"
            if report.lost
            else ""
        )
        lines.append(f"{count(len(report.changed), PLAYLISTS)} new or changed{lost}.")
    if report.gone:
        lines.append(f"{count(len(report.gone), PLAYLISTS)} removed.")
    return lines


def _failed(files: Sequence[tuple[str, str]]) -> list[str]:
    if not files:
        return []
    return [
        f"{count(len(files))} could not be read:",
        *_some(f"{path}: {why}" for path, why in files),
    ]
