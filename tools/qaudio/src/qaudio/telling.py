"""How an import or a scan ended, in a few plain lines. What is no audio is nobody's concern."""

from __future__ import annotations

import shlex
import textwrap
from typing import Any, Iterable, Sequence

from qaudio import describe, ffmpeg, lookup, playlists
from qaudio import history as past
from qaudio.importer import NOT_PLAYED, PROTECTED, Result
from qaudio.purposes import Purpose
from qaudio.scan import Report
from qaudio.vault import Vault
from qaudio.lookup.matching import Wanted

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


def imported(result: Result, purpose: Purpose) -> str:
    """How an import ended, or would end."""
    words, would = purpose.words["recording"], result.dry_run
    done = result.of("transferred")
    lines = (
        [f"{count(len(done), words)} {'would come' if would else 'came'} in."]
        if done
        else ["Nothing new came in." if not would else "Nothing new would come in."]
    )
    unsorted = sum(one.destination.startswith("Unsorted/") for one in done)
    if unsorted:
        lines.append(
            f"  {unsorted:,} of them {'says' if unsorted == 1 else 'say'} not whose {'it is' if unsorted == 1 else 'they are'}, and {'is' if unsorted == 1 else 'are'} in Unsorted."
        )
    undated = sum("/Undated/" in one.destination for one in done)
    if undated:
        lines.append(
            f"  {undated:,} of them {'has' if undated == 1 else 'have'} no date, and {'is' if undated == 1 else 'are'} in Undated."
        )
    converted = [one for one in done if one.action == "convert"]
    if converted:
        lines.append(
            f"  {len(converted):,} of them {'is' if len(converted) == 1 else 'are'} converted, so that every browser can play them."
            + (" Their originals stay where they are." if result.move else "")
        )
    reasons = result.reasons
    if again := reasons.pop("duplicate", []):
        lines.append(
            f"{count(len(again), words)} {'was' if len(again) == 1 else 'were'} there already."
        )
    if kept := reasons.pop(PROTECTED, []):
        one = len(kept) == 1
        lines.append(
            f"{count(len(kept), words)} {'is' if one else 'are'} copy-protected: no browser can play {'it' if one else 'them'}, so {'it was' if one else 'they were'} left where {'it is' if one else 'they are'}."
        )
        lines += _some(str(left.source) for left in kept)
    if waiting := reasons.pop(NOT_PLAYED, []):
        lines += _waiting(count(len(waiting), words), len(waiting), "run the same import again")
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


def _playlists(report: playlists.Report, purpose: Purpose) -> list[str]:
    lines = []
    if report.changed:
        lost = (
            f"; {count(report.lost, purpose.words['recording'])} in {'it' if len(report.changed) == 1 else 'them'} not here"
            if report.lost
            else ""
        )
        lines.append(f"{count(len(report.changed), PLAYLISTS)} new or changed{lost}.")
    if report.gone:
        lines.append(f"{count(len(report.gone), PLAYLISTS)} removed.")
    return lines


def _waiting(what: str, many: int, then: str) -> list[str]:
    needs, it = ("needs", "it") if many == 1 else ("need", "them")
    return [
        f"{what} {needs} converting before every browser can play {it}. FFmpeg, which does that, is not installed.",
        f"  Install it ({ffmpeg.how_to_install()}), then {then}.",
    ]


def _failed(files: Sequence[tuple[str, str]]) -> list[str]:
    if not files:
        return []
    return [
        f"{count(len(files))} could not be read:",
        *_some(f"{path}: {why}" for path, why in files),
    ]


def scanned(report: Report, purpose: Purpose) -> str:
    """What a scan found."""
    words = purpose.words["recording"]
    lines = [
        f"{count(len(paths), words)} {what}"
        for paths, what in (
            (report.added, "new."), (report.changed, "changed, and read again."), (report.again, "read again."), (report.moved, "moved or renamed."), (set(report.filed) - set(report.regrouped), "out of Unsorted or Undated: now they have a place."),
            (report.regrouped, f"moved into the folder of their {purpose.words['centre'][0]}."),
            (report.found_again, "there again."), (report.missing, "missing. They are kept in mind, in case they are only elsewhere for now."),
        ) if paths
    ]  # fmt: skip
    lines += _playlists(report.playlists, purpose)
    if not lines and not report.stopped:
        lines.append("Nothing has changed.")
    if report.left:
        lines.append(
            f"{count(len(report.left), words)} copy-protected, so not in the list: no browser can play them."
        )
    if report.copies.waiting:
        lines += _waiting(
            count(report.copies.waiting, words), report.copies.waiting, "run: qaudio scan"
        )
    lines += _failed(report.failed + report.playlists.failed)
    if report.stopped:
        lines.append("Stopped before the end. Run it again to go on.")
    if report.log:
        lines.append(f"The log: {report.log}")
    return "\n".join(lines)


def history(result: past.Result, purpose: Purpose) -> str:
    """What came of the library of another program."""
    one, many = purpose.words["recording"]
    lines = [
        f"{result.found:,} of its {count(result.songs, (one, many))} are in this vault: when they were added, their plays and their stars are here now."
    ]
    if result.lost:
        lines.append(
            f"The other {len(result.lost):,} {'is' if len(result.lost) == 1 else 'are'} named in the log. After importing more, run this again."
        )
    lines += _playlists(result.playlists, purpose)
    if result.there:
        lines.append(f"{count(result.there, PLAYLISTS)} of that name {'was' if result.there == 1 else 'were'} here already, and stayed as {'it is' if result.there == 1 else 'they are'}.")  # fmt: skip
    if result.log:
        lines.append(f"The log: {result.log}")
    return "\n".join(lines)


def rebuilt(report: Report, purpose: Purpose) -> str:
    """What came of making the database again."""
    if report.stopped:
        return "Stopped. The database there was is as it was."
    lines = [f"The database is made again: {count(len(report.added), purpose.words['recording'])}."]
    lines += _failed(report.failed + report.playlists.failed)
    if report.log:
        lines.append(f"The log: {report.log}")
    return "\n".join(lines)


# --- Looking up ------------------------------------------------------------------------------------------


def who(purpose: Purpose, many: int) -> str:
    """What those are called that are looked up."""
    return purpose.words["centre"][0 if many == 1 else 1]


def looked_up(report: lookup.Report, vault: Vault) -> str:
    lines = []
    if report.found:
        lines.append(f"{report.found:,} {who(vault.purpose, report.found)} found.")
    if report.nobody:
        lines.append(f"{report.nobody:,} not known to them.")
    if report.together:
        lines.append(f"{report.together:,} {'is' if report.together == 1 else 'are'} several artists together, who have no photo as one.")  # fmt: skip
    if report.to_check:
        lines.append(
            f"{report.to_check:,} could be several, or cannot be told by an album here. To choose: qaudio lookup --check {shlex.quote(str(vault.root))}"
        )
    for source, why in report.troubles.items():
        lines.append(f"{source} did not answer: {why}.")
    for name, why in _some_of(report.odd):
        lines.append(f"What was answered about {name} made no sense ({why}).")
    if report.stopped:
        lines.append("Stopped. The next import or scan goes on with the rest.")
    elif report.waiting:
        lines.append(f"The next import or scan asks again about {report.waiting:,}.")
    lines += _how_many_missing(lookup.missing(vault), vault)
    return "\n".join(lines) or "Nobody was found."


def _how_many_missing(all: Sequence[lookup.Missing], vault: Vault) -> list[str]:
    photos, texts = sum(one.photo is not None for one in all), sum(one.text is not None for one in all)  # fmt: skip
    if not all:
        return []
    first, other, many = ("photo", "text", photos) if photos else ("text", "", texts)
    said = f"{many:,} {who(vault.purpose, many)} {'has' if many == 1 else 'have'} no {first}"
    said += f", and {texts:,} no {other}" if other and texts else ""
    return [f"{said}. Who, and why: qaudio lookup --missing {shlex.quote(str(vault.root))}"]


def why_missing(why: str, what: str, purpose: Purpose) -> tuple[str, str]:
    """Why some have no `photo`, or no `text`: in a few words, and in a sentence, with what can be done."""
    source = "Wikidata" if purpose.centre == "show" else "MusicBrainz"
    one, _ = purpose.words["centre"]
    return {
        "check": ("Only you can say who is meant", f"{source} knows someone of this name, and nothing here tells whether it is the {one} you have. To choose: qaudio lookup --check, or To check on the page."),
        "left": ("A source did not answer", "The next look-up asks it again: qaudio lookup"),
        "waiting": ("Not asked about yet", "The next look-up does: qaudio lookup"),
        "off": ("Looking up is turned off", "It is `look_up: off` in .qaudio/vault.yaml."),
        "none": ("No free photo" if what == "photo" else "No article", "They were found, but neither Wikidata nor Wikipedia has a photo that may be shown." if what == "photo" else "They were found, but there is no article about them at Wikipedia."),
        "nobody": (f"Not known to {source}", "Nobody there has this name. It may be written another way in the tags."),
        "few": ("Their songs do not tell who they are", f"They are only on albums of others, and {source} has nobody of this name with these songs, or several. Another spelling in the tags may help."),
        "together": ("Several artists together", f"{source} knows them, but not as one: there is no {what} of all of them."),
        "gone": ("You took it away", "It comes back with: qaudio lookup --again"),
        "leave": ("You said that nobody is meant", "They are under `leave` in .qaudio/names.yaml, and nothing is looked up about them."),
    }[why]  # fmt: skip


def missing_by_reason(all: Iterable[lookup.Missing], what: str, purpose: Purpose) -> list[dict[str, Any]]:  # fmt: skip
    """Those without a `photo`, or without a `text`, in groups: `why`, `title`, `about`, and their `names`."""
    groups: dict[str, list[str]] = {}
    for one in all:
        if why := getattr(one, what):
            groups.setdefault(why, []).append(one.name)
    said = []
    for why in sorted(groups, key=lookup.WHY.index):
        title, about = why_missing(why, what, purpose)
        said.append({"why": why, "title": title, "about": about, "names": groups[why]})
    return said


def missing(all: Sequence[lookup.Missing], vault: Vault) -> str:
    """The whole list, for the command."""
    lines = []
    for what in ("photo", "text"):
        groups = missing_by_reason(all, what, vault.purpose)
        many = sum(len(one["names"]) for one in groups)
        said = f"{many:,} {who(vault.purpose, many)} {'has' if many == 1 else 'have'} no {what}"
        lines += ["", f"{said}:"] if groups else []
        for one in groups:
            lines += ["", f"  {one['title']}: {len(one['names']):,}", f"  {one['about']}", ""]
            lines += textwrap.wrap(" · ".join(one["names"]), 100, initial_indent="    ", subsequent_indent="    ", break_long_words=False, break_on_hyphens=False)  # fmt: skip
    if not lines:
        return f"Every {vault.purpose.words['centre'][0]} here has a photo and a text."
    return "\n".join(lines[1:])


def described(report: describe.Report) -> str:
    lines = []
    if report.written:
        lines.append(f"{report.written:,} about.md {'file' if report.written == 1 else 'files'} written.")  # fmt: skip
    lines += [f"{path} was left as it is: {why}." for path, why in report.failed]
    return "".join(f"{line}\n" for line in lines)


def _some_of(odd: dict[str, str]) -> list[tuple[str, str]]:
    return list(odd.items())[:3]


def candidates(one: Wanted, said: dict[str, Any]) -> str:
    """Someone here, and who it could be."""
    here = f" ({_first([album.title for album in one.albums])})" if one.albums else ""
    lines = [f"{one.name}{here}"]
    for number, it in enumerate(said["candidates"], start=1):
        lines.append("  ".join(["", str(number), " · ".join([it["name"], *candidate(it)])]))
        lines.append(f"     {lookup.page_of(it['id'])}")
    return "\n".join(lines)


def candidate(it: dict[str, Any]) -> list[str]:
    """What is known of someone it could be."""
    where = ", ".join(dict.fromkeys(one for one in (it.get("from"), it.get("area")) if one))
    years = f"{it.get('began', '')}–{it.get('ended', '')}".strip("–")
    said = [
        it.get("about"),
        it.get("type"),
        where,
        years,
        ", ".join(it.get("stations", [])),
        _first(it.get("albums", [])),
    ]
    return [one for one in said if one]


def _first(titles: Sequence[str]) -> str:
    return ", ".join(titles[:4]) + (" ..." if len(titles) > 4 else "")
