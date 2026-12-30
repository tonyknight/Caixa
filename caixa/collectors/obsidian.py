"""The Obsidian importer: the notes of a vault into the box's `Obsidian/`, to be read there (Istanbul/Obsidian, D5 to D12, D36).
The work is done in `caixa.obsidian.importing`; here is what a person is asked and told."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Mapping, Optional, Union

from caixa import requirements, settings
from caixa.box import Box
from caixa.collectors.base import Asked, CollectorInfo, Preview, Progress, RunResult
from caixa.collectors.inputs import InputError
from caixa.collectors.photos import size
from caixa.obsidian import FOLDER, git, importing, links, people, vault
from caixa.obsidian.importing import IN, NEW, Look, Same, quiet
from caixa.parallel import MOST_WORKERS, USUAL_WORKERS
from caixa.vaults.names import plural

HOW_TO_EXPORT = (
    "Point Caixa at a vault's folder. Its notes come in, all Markdown files, in their folders and as they are, and can be read in the "
    "box link by link. Pictures and other files stay where they are, and so do plugins and themes. The vault is only read: nothing in "
    "it is ever changed. If it is a Git repository, its history comes too, and the box follows its commits. Import it again to bring "
    "the box up to date."
)
_NAME = f"It is the name of its folder in {FOLDER}, and what the reader and the dashboard call it."
_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "into": {
            "type": "string",
            "title": "Which vault it is",
            "description": f"For a vault that the box has, and that is in another place now: {IN} and its name in the box.",
        },
        "name": {"type": "string", "title": "The vault's name in the box", "description": _NAME},
        "workers": {
            "type": "integer",
            "minimum": 1,
            "maximum": MOST_WORKERS,
            "title": "Workers",
            "description": "Notes read at once (default: the box's Workers setting).",
        },
    },
    "additionalProperties": False,
}


class Obsidian:
    info = CollectorInfo(
        id=importing.COLLECTOR,
        name="Obsidian",
        platform="obsidian",
        inputs=("folder",),
        how_to_export=HOW_TO_EXPORT,
        options_schema=_SCHEMA,
    )

    # --- what is asked ---

    def ask(self, source: Path, box: Optional[Box] = None) -> Asked:
        requirements.check("import notes")
        source = importing.checked(box, source)
        last, found = importing.committed(source), importing.rows(box)
        many = len(last.texts if last else importing.scanned(source).notes)
        about = [f"{source.name}: {_what(source)} with {plural(many, 'note', 'notes')}.", *_git(source, last)]
        ask = {name: dict(spec) for name, spec in _SCHEMA["properties"].items()}
        required = []
        if here := importing.came_from(found, source):
            about.append(f"The box has it already, as {here.name}, and is brought up to date.")
            del ask["into"], ask["name"]
        else:
            free = importing.unusable(source.name) is None and importing.called(found, source.name) is None
            if free:
                ask["name"]["default"] = source.name
            else:
                required = ["name"]
                ask["name"]["description"] = (
                    f"The box has another vault that is called {source.name}. {_NAME}" if source.name else _NAME
                )
            if found:
                labels = {
                    NEW: "A new vault",
                    **{f"{IN}{one.name}": f"{one.name}, which the box has: it is here now" for one in found},
                }
                ask["into"] |= {
                    "enum": list(labels),
                    "x-labels": labels,
                    "default": NEW,
                    "description": "Was it in another place before?",
                }
                ask["name"]["x-when"] = {"option": "into", "is": [NEW]}
            else:
                del ask["into"]
        return Asked(about, {"type": "object", "properties": ask, "required": required, "additionalProperties": False})

    # --- what would come ---

    def preview(
        self,
        source: Path,
        options: Mapping[str, Any],
        box: Optional[Box] = None,
        progress: Optional[Callable[[Progress], None]] = None,
    ) -> Preview:
        requirements.check("import notes")
        found = importing.look(box, source, options, _workers(box, options), progress or quiet)
        said = Preview(
            items=len(found.took.notes),
            about=[*_about(found, box), *_stays_out(found)],
            warnings=[*_unread(found), *_waiting(found)],
        )
        days = sorted(when.moment.date().isoformat() for when, by in map(found.written, found.took.notes) if by != "file")
        if days:
            said.first, said.last = days[0], days[-1]
            said.about.insert(1, f"Written {_from_to(days[0], days[-1])}, as far as the notes say.")
        if box is not None and (room := _room(box, found)):
            said.blocked = room
        return said

    # --- bringing it in ---

    def run(self, box: Box, source: Path, options: Mapping[str, Any], progress: Callable[[Progress], None]) -> RunResult:
        requirements.check("import notes")
        workers = _workers(box, options)
        if (same := importing.same(box, source, options, workers, progress)) is not None:
            importing.nothing_new(box, same)
            return RunResult(unchanged=same.notes, pages=same.notes, warnings=_waiting(same))
        found = importing.look(box, source, options, workers, progress)
        if room := _room(box, found):
            raise InputError(room)
        done = importing.bring(box, found, workers, progress)
        said = RunResult(
            inserted=done.stored.inserted, updated=done.stored.updated, unchanged=done.stored.unchanged + done.stored.linked
        )
        said.pages, said.waiting = len(done.stored.ids), int(done.people)
        said.warnings = [*_unread(found), *_waiting(found)]
        if done.history:
            said.warnings.append(
                f"Somebody has worked in the box's own repository of {found.name}. It has the vault's history again, and what was there "
                f"is in {done.history}, beside it."
            )
        if done.files.failed:
            many = plural(len(done.files.failed), "note could not come in", "notes could not come in")
            said.warnings.append(" ".join([f"{many}:", *importing.why(done.files.failed)]))
        if done.files.kept:
            one = len(done.files.kept) == 1
            said.warnings.append(
                f"{plural(len(done.files.kept), 'note was', 'notes were')} changed in the box. The vault's {'is' if one else 'are'} there now, "
                f"and the changed {'one' if one else 'ones'} beside {'it' if one else 'them'}: {vault.names(done.files.kept.values())}."
            )
        if found.compared.gone:
            said.warnings.append(_gone(found))
        return said


def _workers(box: Optional[Box], options: Mapping[str, Any]) -> int:
    if options.get("workers"):
        return int(options["workers"])
    return int(settings.load(box)["workers"]) if box is not None else USUAL_WORKERS


def _what(source: Path) -> str:
    return "an Obsidian vault" if (source / vault.SETTINGS).is_dir() else "a folder of Markdown files"


def _git(source: Path, last: Optional[importing.FromGit]) -> list[str]:
    """Whether a vault is a repository, and why not when one could think so."""
    if last is not None:
        return [
            f"It is a Git repository{f', on its branch {last.branch}' if last.branch else ''}: the notes of its last commit come in."
        ]
    if (source / git.GIT).exists():
        return ["Nothing was ever committed in its Git repository. So it is taken as a plain folder, as it is now."]
    if (larger := git.around(source)) is not None:
        return [
            f"It is a part of the Git repository {larger.name}, and not one itself. So it is taken as a plain folder, without a history."
        ]
    return []


def _waiting(found: Union[Look, Same]) -> list[str]:
    if found.last is None:
        return []
    paths = git.waiting(found.last.repository, found.contents.notes, found.last.texts, found.contents.unreadable)
    if not paths:
        return []
    one = len(paths) == 1
    return [
        f"{plural(len(paths), 'note has changes that are', 'notes have changes that are')} not committed: {vault.names(paths)}. "
        f"The box gets {'it as it was' if one else 'them as they were'} at the last commit. Commit in the vault, and import it again."
    ]


def _about(found: Look, box: Optional[Box]) -> list[str]:
    """What the vault is, and what of it is new to the box, in sentences."""
    said = [
        f"{found.source.name}: {_what(found.source)} with {plural(len(found.took.notes), 'note', 'notes')}.",
        *_git(found.source, found.last),
    ]
    if found.last is None and found.row is not None and found.row.kind == "repository":
        said.append("It was a repository the last time, and is none now. The history that the box has stays as it is.")
    if found.history is not None and found.history.commits:
        said.append(
            f"{plural(len(found.history.commits), 'commit', 'commits')} touched a note. They come too, as the history of the notes."
        )
    if who := people.named(box, (one.note for one in found.took.notes)):
        said.append(f"Notes are about {plural(len(who), 'identity', 'identities')} of the box: {vault.names(who)}.")
    if found.row is None:
        said.append(f"It becomes the vault {found.name} of the box.")
    else:
        now = found.compared
        parts = [f"{len(some):,} {word}" for some, word in (
            (now.new, "new"), (now.changed, "changed"), (now.moved, "moved"), (now.back, "there again"),
        ) if some]  # fmt: skip
        said.append(f"The box has it already, as {found.name}. " + (f"{', '.join(parts)}." if parts else "Nothing in it is new."))
        if now.gone:
            said.append(_gone(found))
    many = _nowhere(found)
    if many:
        said.append(f"{plural(many, 'link leads to a note that was', 'links lead to notes that were')} never written.")
    return said


def _nowhere(found: Look) -> int:
    places = links.Places(one.note.path for one in found.took.notes)
    return sum(
        places.find(link.target, one.note.path) is None and not links.is_file(link.target)
        for one in found.took.notes
        for link in one.note.links
    )


def _gone(found: Look) -> str:
    paths = found.compared.gone
    one = len(paths) == 1
    if found.last is not None:
        return f"{plural(len(paths), 'note leaves', 'notes leave')} the box, as the repository does not have {'it' if one else 'them'}: {vault.names(paths)}."
    return (
        f"{plural(len(paths), 'note is', 'notes are')} no longer in the vault: {vault.names(paths)}. "
        f"{'It stays' if one else 'They stay'} in the box, marked so."
    )


def _stays_out(found: Look) -> list[str]:
    said, others = [], found.contents.others
    if others:
        most = sorted(others.items(), key=lambda one: (-one[1], one[0]))[:6]
        kinds = [f"{many:,} {ending or 'without an ending'}" for ending, many in most]
        rest = sum(others.values()) - sum(many for _ending, many in most)
        said.append(
            f"{plural(sum(others.values()), 'other file stays', 'other files stay')} out: {', '.join(kinds)}{f', {rest:,} more' if rest else ''}."
        )
    if found.contents.links:
        many = plural(len(found.contents.links), "link to another place stays out", "links to other places stay out")
        said.append(f"{many}: {vault.names(found.contents.links)}.")
    if len(found.contents.vaults) == 1 and not (found.source / vault.SETTINGS).is_dir():
        [inside] = found.contents.vaults
        said.append(f"There is a vault in it, {inside}. To bring in that one alone, choose its own folder.")
    return said


def _unread(found: Look) -> list[str]:
    if not found.unread:
        return []
    many = plural(len(found.unread), "note or folder could not be read", "notes or folders could not be read")
    return [" ".join([f"{many}.", *importing.why(found.unread)])]


def _from_to(first: str, last: str) -> str:
    return f"in {first[:4]}" if first[:4] == last[:4] else f"from {first[:4]} to {last[:4]}"


def _room(box: Box, found: Look) -> Optional[str]:
    """Why there is not enough room, if there is not: for the notes, for what the database keeps of them, and for the reader."""
    notes = found.notes
    needed = sum(notes[path].size for path in (*found.compared.new, *found.compared.changed)) * 5
    free = importing.free(box)
    if needed <= free:
        return None
    return f"There is not enough room for this: it needs {size(needed)}, and the box's disk has {size(free)} free."


def collectors() -> list[Obsidian]:
    return [Obsidian()]


__all__ = ["Obsidian", "collectors"]
