"""How an import or a scan ended, in a few plain lines. What is no video is nobody's concern."""

from __future__ import annotations

import shlex
import textwrap
from typing import Any, Iterable, Sequence

from qvideo import describe, lookup, playlists, tags
from qvideo.files import size_in_words
from qvideo.importer import SAME, THERE, Result
from qvideo.lookup import Wanted
from qvideo.purposes import Purpose
from qvideo.reading import CLIP, PROTECTED
from qvideo.scan import Report
from qvideo.vault import Vault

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
    lines += _playlists(result.playlists, purpose) + described(result.texts)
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
    if report.answered:
        lines.append("What is said of names and tags has changed, and was followed.")
    lines += _playlists(report.playlists, purpose) + described(report.texts)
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
    lines += described(report.texts) + _failed(report.failed + report.playlists.failed)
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


# --- Tags ------------------------------------------------------------------------------------------------


def unanswered(vault: Vault) -> list[str]:
    """That some tags could be a person or something else, and how to say which."""
    if not (waiting := tags.waiting(vault.database)):
        return []
    named = ", ".join(tag for tag, *_ in waiting[:SOME]) + (" …" if len(waiting) > SOME else "")
    one = len(waiting) == 1
    return [
        f"{count(len(waiting), ('tag', 'tags'))} could be a person or something else: {named}.",
        f"To say which {'it is' if one else 'each is'}: qvideo tags {shlex.quote(str(vault.root))}",
    ]


def question(tag: str, videos: int, path: str) -> str:
    """One tag, and where it is."""
    return f"{tag}  ({count(videos, ('video', 'videos'))}: {path}{', …' if videos > 1 else ''})"


# --- Looking up ------------------------------------------------------------------------------------------


def looked_up(report: lookup.Report, vault: Vault) -> str:
    """How asking about the artists ended."""
    lines, here = [], shlex.quote(str(vault.root))
    if report.found:
        lines.append(f"{count(report.found, vault.purpose.words['centre'])} found.")
    if report.nobody:
        lines.append(f"{report.nobody:,} not known to them.")
    if report.together:
        lines.append(f"{report.together:,} {'is' if report.together == 1 else 'are'} several artists together, who have no photo as one.")  # fmt: skip
    if report.to_check:
        lines.append(f"{report.to_check:,} could be several, or cannot be told by a song here. To choose: qvideo lookup --check {here}")  # fmt: skip
    lines += [f"{source} did not answer: {why}." for source, why in report.troubles.items()]
    lines += [f"What was answered about {name} made no sense ({why})." for name, why in list(report.odd.items())[:3]]  # fmt: skip
    if report.stopped:
        lines.append("Stopped. The next import or scan goes on with the rest.")
    elif report.waiting:
        lines.append(f"The next import or scan asks again about {report.waiting:,}.")
    all = lookup.missing(vault)
    if some := [_have_none(many, what, vault.purpose) for what in ("photo", "text") if (many := sum(getattr(one, what) is not None for one in all))]:  # fmt: skip
        lines.append(f"{', and '.join(some)}. Who, and why: qvideo lookup --missing {here}")
    return "\n".join(lines) or "Nobody was found."


def _have_none(many: int, what: str, purpose: Purpose) -> str:
    return f"{count(many, purpose.words['centre'])} {'has' if many == 1 else 'have'} no {what}"


def why_missing(why: str, what: str) -> tuple[str, str]:
    """Why some have no `photo`, or no `text`: in a few words, and in a sentence, with what can be done."""
    return {
        "check": ("Only you can say who is meant", "MusicBrainz knows someone of this name, and no song here tells whether it is the artist you have. To choose: qvideo lookup --check"),
        "left": ("A source did not answer", "The next look-up asks it again: qvideo lookup"),
        "waiting": ("Not asked about yet", "The next look-up does: qvideo lookup"),
        "off": ("Looking up is turned off", "It is `look_up: off` in .qvideo/vault.yaml."),
        "none": ("No free photo" if what == "photo" else "No article", "They were found, but neither Wikidata nor Wikipedia has a photo that may be shown." if what == "photo" else "They were found, but there is no article about them at Wikipedia."),
        "nobody": ("Not known to MusicBrainz", "Nobody there has this name. It may be written another way in the names of the files."),
        "together": ("Several artists together", f"MusicBrainz knows them, but not as one: there is no {what} of all of them."),
        "gone": ("You took it away", "It comes back with: qvideo lookup --again"),
        "leave": ("You said that nobody is meant", "They are under `leave` in .qvideo/names.yaml, and nothing is looked up about them."),
    }[why]  # fmt: skip


def missing_by_reason(all: Iterable[lookup.Missing], what: str) -> list[dict[str, Any]]:
    """Those without a `photo`, or without a `text`, in groups: `why`, `title`, `about`, and their `names`."""
    groups: dict[str, list[str]] = {}
    for one in all:
        if why := getattr(one, what):
            groups.setdefault(why, []).append(one.name)
    said = []
    for why in sorted(groups, key=lookup.WHY.index):
        title, about = why_missing(why, what)
        said.append({"why": why, "title": title, "about": about, "names": groups[why]})
    return said


def missing(all: Sequence[lookup.Missing], vault: Vault) -> str:
    """The whole list, for the command."""
    lines = []
    for what in ("photo", "text"):
        groups = missing_by_reason(all, what)
        lines += ["", f"{_have_none(sum(len(one['names']) for one in groups), what, vault.purpose)}:"] if groups else []  # fmt: skip
        for one in groups:
            lines += ["", f"  {one['title']}: {len(one['names']):,}", f"  {one['about']}", ""]
            lines += textwrap.wrap(" · ".join(one["names"]), 100, initial_indent="    ", subsequent_indent="    ", break_long_words=False, break_on_hyphens=False)  # fmt: skip
    return "\n".join(lines[1:]) or "Every artist here has a photo and a text."


def described(report: describe.Report) -> list[str]:
    """What was written about the artists, and which of these files cannot be read."""
    lines = [f"{count(report.written, ('about.md file', 'about.md files'))} written."] if report.written else []  # fmt: skip
    return lines + [f"{path} was left as it is: {why}." for path, why in report.failed]


def candidates(one: Wanted, said: dict[str, Any]) -> str:
    """Someone here, and who it could be."""
    lines = [f"{one.name} ({', '.join(one.songs)})" if one.songs else one.name]
    for number, it in enumerate(said["candidates"], start=1):
        lines.append(f"  {number}  {' · '.join([it['name'], *_candidate(it)])}")
        lines.append(f"     {lookup.page_of(it['id'])}")
    return "\n".join(lines)


def _candidate(it: dict[str, Any]) -> list[str]:
    """What is known of someone it could be."""
    where = ", ".join(dict.fromkeys(one for one in (it.get("from"), it.get("area")) if one))
    years = f"{it.get('began', '')}–{it.get('ended', '')}".strip("–")
    albums = it.get("albums", [])
    some = ", ".join(albums[:4]) + (" ..." if len(albums) > 4 else "")
    return [one for one in (it.get("about"), it.get("type"), where, years, some) if one]
