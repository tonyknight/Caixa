"""The Audio importer: music and spoken word into the box's `Audio/`, through qaudio
(Istanbul/Phase1-QaudioIntegration, D6 to D11).

It is pointed at a folder and looks at it first, as the questions depend on what it is. A qaudio vault comes in whole, by
its own name and type, with everything a person did in it; so does each of a folder with several. A plain folder of audio
becomes a vault of its own, or goes into one that the box has. qaudio does the work: this file says where, asks a person
what qaudio needs to know, and tells them what came of it.
"""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Mapping, Optional

from caixa import audio, requirements
from caixa.audio import names
from caixa.audio.names import listed, plural, qaudio_errors, when_free
from caixa.box import Box
from caixa.collectors.base import Asked, CollectorInfo, Preview, Progress, RunResult
from caixa.collectors.inputs import InputError
from caixa.collectors.photos import Steps, size
from caixa.parallel import MOST_WORKERS

if TYPE_CHECKING:
    from qaudio.commands import About
    from qaudio.importer import Result

COLLECTOR = "audio"
#: How many files that did not come are named; the rest are counted.
NAMED = 5
#: What `into` begins with: a new vault of a type, or one that the box has.
NEW, IN = "new:", "in:"
#: Where qaudio files what has no tags to file it by.
UNSORTED = "Unsorted"
HOW_TO_EXPORT = (
    "Point Caixa at a folder. A qaudio vault comes in whole, by its name and its type: its audio, artists, albums, "
    "playlists, stars, plays, texts and pictures. A folder with several vaults in it brings all of them. Any other folder "
    "of music or of spoken word becomes a vault, or adds to one that the box has: each file is filed by what its tags say, "
    "and one that is there already is not brought in twice. The files are copied, and each copy is checked."
)
MOVE = (
    "Each file is DELETED from where it is once its copy in the box is checked; on the same disk, the folder itself moves, "
    "which needs no room. The box then holds the only copy. An import like this cannot be undone."
)
OPTIONS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "into": {
            "type": "string",
            "title": "Where it goes",
            "description": "For a folder that is no vault: new:music or new:spoken for a new vault, or in: and a vault's name.",
        },
        "name": {
            "type": "string",
            "title": "The vault's name in the box",
            "description": "It is the name of its folder in Audio, and what the player and the dashboard call it.",
        },
        "move": {
            "type": "boolean",
            "default": False,
            "title": "Move it into the box, instead of copying it",
            "description": MOVE,
        },
        "workers": {
            "type": "integer",
            "minimum": 1,
            "maximum": MOST_WORKERS,
            "title": "Workers",
            "description": "Files worked on at once (default: the box's Workers setting).",
        },
    },
    "additionalProperties": False,
}


class AudioSteps(Steps):
    """qaudio's progress, which names each part of its work, told as an import's steps."""

    SAID = {
        "reading": ("reading", "Reading: {done} of {total} files"),
        "comparing": ("comparing", "Comparing with what is there: {done} of {total} files"),
        "copying": ("importing", "{done} of {total} files"),
        "moving": ("importing", "{done} of {total} files"),
        "converting": ("converting", "Converting: {done} of {total} files"),
        "making covers": ("covers", "Pictures: {done} of {total}"),
        "measuring": ("measuring", "How loud each is: {done} of {total}"),
        "looking up": ("looking-up", "{done} of {total}"),
    }

    def __init__(self, tell: Optional[Callable[[Progress], None]], which: str = "") -> None:
        super().__init__(tell)
        self.which = which  # the vault, when there are several

    def of(self, what: str, total: int, done: int, name: str) -> None:
        stage, words = self.SAID.get(what, (what, "{done} of {total}"))
        said = words.format(done=f"{done:,}", total=f"{total:,}")
        self.say(Progress(stage, done, total, f"{self.which}: {said}" if self.which else said))


def hear(root: Path, workers: Optional[int], steps: AudioSteps) -> list[str]:
    """How loud each is, so that all play alike. It needs FFmpeg; without it they play as they are."""
    from qaudio import commands

    try:
        with qaudio_errors():
            heard = when_free(
                commands.measure,
                root,
                workers=workers,
                progress=steps.of,
                cancelled=steps.stopped,
            )
    except InputError as error:
        return [
            f"How loud each is could not be heard ({error.summary}). Scan the vault in Settings once that is put right."
        ]
    steps.check()
    if heard.waiting:
        return [
            "How loud each is was not heard, as FFmpeg is not installed. Once it is, scan the vault in Settings."
        ]
    return []


@dataclass
class Coming:
    """A vault that is pointed at, and what is to become of it."""

    source: Path
    about: "About"
    name: str  # in the box
    here: Optional[Path]  # the box has this very vault: only its new songs come
    taken: bool = False  # the box has another of this name

    @property
    def move(self) -> bool:
        """Whether it can be moved at all."""
        return self.here is None and not self.about.in_place


@dataclass
class Into:
    """Where the audio of a plain folder goes."""

    name: str
    purpose: str
    kind: str
    words: Mapping[str, tuple[str, str]]
    root: Path  # which is there when the vault is
    new: bool
    taken: bool = False  # the box has another of this name


class Audio:
    info = CollectorInfo(
        id=COLLECTOR,
        name="Audio",
        platform="audio",
        inputs=("folder",),
        how_to_export=HOW_TO_EXPORT,
        options_schema=OPTIONS_SCHEMA,
    )

    # --- what the folder is ---

    def ask(self, source: Path, box: Optional[Box] = None) -> Asked:
        """What the folder is, and what is to be asked about it."""
        source = _source(box, source)
        ask = {name: dict(spec) for name, spec in OPTIONS_SCHEMA["properties"].items()}
        if not _has_vaults(source):
            return self._ask_folder(source, box, ask)
        del ask["into"]
        coming = self._coming(box, source, {})
        required: list[str] = []
        if len(coming) > 1 or coming[0].here:
            del ask["name"]
        elif coming[0].taken:
            required = ["name"]
            ask["name"]["description"] = (
                f"The box has another vault that is called {coming[0].name}. Give this one a name of its own. "
                + ask["name"]["description"]
            )
        else:
            ask["name"]["default"] = coming[0].name
        if not all(one.move for one in coming):
            del ask["move"]
        about = [line for one in coming for line in self._says(one, len(coming) > 1)]
        if len(coming) > 1:
            about.insert(0, f"{len(coming)} qaudio vaults, which all come in whole:")
        return Asked(
            about,
            {
                "type": "object",
                "properties": ask,
                "required": required,
                "additionalProperties": False,
            },
        )

    def _ask_folder(self, source: Path, box: Optional[Box], ask: dict[str, Any]) -> Asked:
        """What is to be known of a folder that is no vault: music or spoken word, and into which vault."""
        from qaudio import commands

        about = [f"{source.name}: a folder that is not a qaudio vault yet."]
        new = {f"{NEW}{purpose}": f"A new vault of {said}" for purpose, said in names.TYPES.items()}
        labels, unavailable, into = dict(new), {}, ask["into"]
        for one in audio.vaults(box) if box is not None else ():
            try:
                held = commands.about(one)
            except (commands.QaudioError, OSError):
                continue
            choice = f"{IN}{one.name}"
            labels[choice] = f"{one.name}, the vault of {names.kind(held)} that the box has"
            if held.in_place:
                unavailable[choice] = (
                    f"{one.name} came from a folder that another program keeps, so nothing is filed there."
                )
            elif _brought(one, source):
                into["default"] = choice
                about.append(
                    f"{one.name} has audio from this folder already. Choose it again to add what is new."
                )
        into |= {"enum": list(labels), "x-labels": labels, "x-unavailable": unavailable}
        into["description"] = (
            "Is it music, by artists, or spoken word, such as the episodes of a show?"
        )
        name = ask["name"]
        name["x-when"] = {"option": "into", "is": list(new)}
        if box is not None and names.called(box, source.name):
            name["description"] = (
                f"The box has a vault that is called {source.name}. " + name["description"]
            )
        else:
            name["default"] = source.name
        return Asked(
            about,
            {
                "type": "object",
                "properties": ask,
                "required": ["into", "name"],
                "additionalProperties": False,
            },
        )

    def _coming(self, box: Optional[Box], source: Path, options: Mapping[str, Any]) -> list[Coming]:
        """The vaults that a folder is, or has in it."""
        from qaudio import commands

        found = [source] if audio.is_vault(source) else audio.within(source)
        if options.get("into"):
            raise InputError(
                "This is a qaudio vault already. It comes in whole, as a vault of its own."
            )
        wanted = str(options.get("name") or "").strip()
        if wanted and len(found) > 1:
            raise InputError(
                "There are several vaults in this folder, and each comes in by its own name.",
                ["To give one another name, point at its own folder."],
            )
        coming = []
        for one in found:
            with qaudio_errors():
                about = commands.about(one)
            here = names.same(box, about.id) if box is not None else None
            name = here.name if here else wanted or one.name
            if wanted and here is None and (problem := names.wrong(wanted)):
                raise InputError(problem)
            taken = box is not None and here is None and names.called(box, name) is not None
            coming.append(Coming(one, about, name, here, taken))
        return coming

    def _says(self, one: Coming, several: bool) -> list[str]:
        """What a vault is, in a few lines; one line for each of several."""
        about = one.about
        when = names.years(about)
        what = [
            f"{one.source.name}: a qaudio vault of {names.kind(about)}.",
            f"{names.holds(about)}.",
        ]
        if when:
            what.append(f"From {when}." if " to " in when else f"Of {when}.")
        if one.here:
            what.append(
                f"The box has this very vault already ({audio.FOLDER}/{one.here.name}). Only what is new is added to it; "
                "its playlists, stars and plays do not come with that."
            )
        if about.in_place:
            what.append(
                "Another program keeps this folder too. The vault is copied, with its folders as they are, and that "
                "program's own files stay behind."
            )
        return [" ".join(what)] if several else what

    # --- what would come ---

    def preview(
        self,
        source: Path,
        options: Mapping[str, Any],
        box: Optional[Box] = None,
        progress: Optional[Callable[[Progress], None]] = None,
    ) -> Preview:
        requirements.check("import audio", ["qaudio"])
        source = _source(box, source)
        if not _has_vaults(source):
            return self._preview_folder(box, source, options, progress)
        coming = self._coming(box, source, options)
        self._may_move(coming, options)
        return self._preview_vaults(box, coming, options, progress)

    def _preview_vaults(
        self,
        box: Optional[Box],
        coming: list[Coming],
        options: Mapping[str, Any],
        progress: Optional[Callable[[Progress], None]],
    ) -> Preview:
        from qaudio import commands

        move, several = bool(options.get("move")), len(coming) > 1
        said, whole = Preview(), 0  # bytes
        needed, free, without = 0, None, True  # room; and whether a move would need none
        if several:
            said.about.append(f"{len(coming)} qaudio vaults:")
        for one in coming:
            said.about += self._says(one, several)
            if one.here:
                new = self._new(one, options, box, progress)
                said.items += len(new.of("transferred"))
                said.warnings += self._added(one, new)
                continue
            said.items += one.about.recordings
            whole += one.about.bytes
            if one.about.missing:
                said.warnings.append(
                    f"{one.name}: {plural(one.about.missing, 'file was', 'files were')} not in the vault when it was last "
                    "looked at, and cannot come."
                )
            with qaudio_errors():
                to = _at(box, one)
                comes = commands.copy_vault(
                    one.source, to, move=move, dry_run=True, workers=self._workers(box, options)
                )
                if not move:
                    without = without and one.move and commands.copy_vault(one.source, to, move=True, dry_run=True).renamed  # fmt: skip
            needed, free = needed + comes.needed, comes.free
        years = [one.about.years for one in coming if one.about.years]
        if years:
            said.first, said.last = str(min(one[0] for one in years)), str(
                max(one[1] for one in years)
            )
        if whole:
            said.about.append(f"{'They take' if several else 'It takes'} {size(whole)}.")
        taken = [one.name for one in coming if one.taken]
        if taken:
            said.blocked = (
                f"The box has {'other vaults' if len(taken) > 1 else 'another vault'} called {listed(taken)} already. "
                + (
                    "To bring one in under another name, point at its own folder."
                    if several
                    else "Go back and give this one another name."
                )
            )
        elif free is not None and needed > free:
            said.blocked = (
                f"There is not enough room for this: it needs {size(needed)}, and the box's disk has {size(free)} free."
                + (
                    " To move it into the box needs none, as both are on the same disk: go back and choose that."
                    if without and not move
                    else ""
                )
            )
        if move:
            said.warnings.append(
                "The files will not be where they are now: the box holds the only copy. This import cannot be undone."
            )
        return said

    def _new(
        self,
        one: Coming,
        options: Mapping[str, Any],
        box: Optional[Box],
        progress: Optional[Callable[[Progress], None]],
    ) -> Any:
        """What of a vault is new to the one in the box."""
        from qaudio import commands

        assert one.here is not None
        steps = AudioSteps(progress, one.name)
        with qaudio_errors():
            found = commands.take_in(
                one.here, one.source, move=False, dry_run=True, workers=self._workers(box, options),
                progress=steps.of, cancelled=steps.stopped,
            )  # fmt: skip
        steps.check()
        return found

    def _added(self, one: Coming, found: Any) -> list[str]:
        known = len(found.of("skipped"))
        new = len(found.of("transferred"))
        return [
            f"{one.name}: {names.songs(one.about, new)} new, {known:,} there already."
        ] + _failed(found)

    # --- a plain folder ---

    def _into(self, box: Optional[Box], source: Path, options: Mapping[str, Any]) -> Into:
        """Which vault the folder goes into. The same import once more goes on with the vault it made."""
        from qaudio import commands

        into, name = str(options.get("into") or ""), str(options.get("name") or "").strip()
        if into.startswith(IN) and box is not None:
            there = names.called(box, into[len(IN) :])
            if there is None:
                raise names.gone(into[len(IN) :])
            with qaudio_errors():
                held = commands.about(there)
            if held.in_place:
                raise InputError(
                    f"{there.name} came from a folder that another program keeps, so nothing is filed there."
                )
            return Into(there.name, held.purpose, names.kind(held), held.words, there, new=False)
        purpose = into[len(NEW) :] if into.startswith(NEW) else ""
        if purpose not in names.TYPES:
            raise InputError(
                "Is this music, or spoken word?",
                [
                    "Say where it goes: into=new:music, into=new:spoken, or into=in: and the name of a vault of the box."
                ],
            )
        name = name or source.name
        if problem := names.wrong(name):
            raise InputError(problem)
        place = Into(
            name, purpose, names.TYPES[purpose], names.WORDS[purpose], _nowhere(name), new=True
        )
        if box is None:
            return place
        there = names.called(box, name)
        if there is None:
            place.root = audio.root(box) / name
            return place
        with qaudio_errors():
            held = commands.about(there)
        if held.purpose == purpose and (not held.recordings or _brought(there, source)):
            return Into(there.name, purpose, names.kind(held), held.words, there, new=False)
        place.taken = True
        return place

    def _preview_folder(
        self,
        box: Optional[Box],
        source: Path,
        options: Mapping[str, Any],
        progress: Optional[Callable[[Progress], None]],
    ) -> Preview:
        from qaudio import commands

        into, move, steps = (
            self._into(box, source, options),
            bool(options.get("move")),
            AudioSteps(progress),
        )
        steps.say(Progress("opening", message="Looking at the folder"))
        with qaudio_errors():
            found = commands.take_in(
                into.root, source, purpose=into.purpose, move=move, dry_run=True, workers=self._workers(box, options),
                progress=steps.of, cancelled=steps.stopped,
            )  # fmt: skip
        steps.check()
        new = found.of("transferred")
        said = Preview(items=len(new))
        said.about.append(
            f"{into.name}: a new vault of {into.kind}."
            if into.new
            else f"Into {into.name}, the vault of {into.kind} that the box has."
        )
        parts = (
            [plural(len(by), *into.words["centre"])]
            if (by := {one.by for one in new if one.by})
            else []
        )
        if albums := {
            (one.album, one.by if into.purpose == "music" else "") for one in new if one.album
        }:
            many = len({album for album, _ in albums})
            parts.append(plural(many, "album", "albums"))
        parts.append(plural(len(new), *into.words["recording"]))
        said.about.append(f"New: {listed(parts)}.")
        years = sorted(one.year for one in new if one.year)
        if years:
            said.first, said.last = years[0], years[-1]
            said.about.append(
                f"Of {years[0]}." if years[0] == years[-1] else f"From {years[0]} to {years[-1]}."
            )
        bytes_ = sum(_size_of(one.source) for one in new)
        if new:
            said.about.append(f"They take {size(bytes_)}.")
        if into.taken:
            said.blocked = f"The box has another vault called {into.name} already. Go back and give this one another name, or add to that one."
        elif box is not None and new:
            said.blocked = _no_room(box, source, bytes_, move)
        said.warnings = self._notes(found, into, move, would=True)
        return said

    def _notes(self, found: "Result", into: Into, move: bool, would: bool) -> list[str]:
        """What a person should know, before they say yes and when it is done."""
        new, notes = found.of("transferred"), []
        known = [one for one in found.of("skipped") if one.reason.startswith("duplicate")]
        if known and would:
            notes.append(
                f"{plural(len(known), 'is', 'are')} there already, and will not come in twice."
            )
        loose = sum(one.destination.startswith(f"{UNSORTED}/") for one in new)
        if loose:
            notes.append(
                f"{plural(loose, 'has no tag that says', 'have no tags that say')} whose {'it is' if loose == 1 else 'they are'}: "
                f"in the folder {UNSORTED}, until {'it has' if loose == 1 else 'they have'}."
            )
        converted = sum(one.action == "convert" for one in new)
        if converted:
            comes = ("comes", "come") if would else ("came", "came")
            notes.append(
                f"{plural(converted, *comes)} in converted, so that every browser can play {'it' if converted == 1 else 'them'}. "
                f"{'The original stays where it is' if converted == 1 else 'The originals stay where they are'}."
            )
        reasons: dict[str, int] = {}
        for one in found.of("skipped"):
            if one not in known:
                reasons[one.reason] = reasons.get(one.reason, 0) + 1
        for reason, many in reasons.items():
            notes.append(
                f"{plural(many, 'file stays', 'files stay')} where {'it is' if many == 1 else 'they are'}: {reason}."
            )
        if would and move and len(new) > converted:
            notes.append(
                f"The {plural(len(new) - converted, 'original', 'originals')} will be deleted, each once its copy is checked. This "
                "import cannot be undone."
            )
        return notes + _failed(found)

    def _run_folder(
        self,
        box: Box,
        source: Path,
        options: Mapping[str, Any],
        progress: Callable[[Progress], None],
    ) -> RunResult:
        from qaudio import commands

        into, move, workers = (
            self._into(box, source, options),
            bool(options.get("move")),
            self._workers(box, options),
        )
        if into.taken:
            raise InputError(
                f"The box has another vault called {into.name} already.",
                ["Give this one another name, or add to that one."],
            )
        steps, result = AudioSteps(progress), RunResult()
        try:
            with qaudio_errors():
                found = when_free(
                    commands.take_in, into.root, source, purpose=into.purpose, move=move, workers=workers,
                    progress=steps.of, cancelled=steps.stopped,
                )  # fmt: skip
            new = found.of("transferred")
            result.inserted, result.unchanged = len(new), len(found.of("skipped"))
            result.warnings = self._notes(found, into, move, would=False)
            if move:
                result.originals_removed = sum(not one.source.exists() for one in new)
            if new or not into.new:  # (stopped half-way, these are in the box all the same)
                self._note(box, source, len(new), result.unchanged)
            steps.check()
            if into.new and not new and audio.drop_empty(into.root):
                raise InputError(
                    f"There is no audio in {source} that can come in.", result.warnings
                )
            result.warnings += hear(into.root, workers, steps)
            if new and commands.about(into.root).looks_up:
                result.look_up = into.name
            steps.say(Progress("rendering", message="Writing the pages"))
        finally:
            audio.settle(box, [into.root])
        return result

    def _may_move(self, coming: list[Coming], options: Mapping[str, Any]) -> None:
        if not options.get("move"):
            return
        for one in coming:
            if one.here:
                raise InputError(
                    f"{one.name} is in the box already. What is new in it can be copied, not moved."
                )
            if not one.move:
                raise InputError(
                    f"Another program keeps {one.source} too. It can be copied, not moved."
                )

    def _workers(self, box: Optional[Box], options: Mapping[str, Any]) -> Optional[int]:
        if options.get("workers"):
            return int(options["workers"])
        if box is None:
            return None  # (qaudio's own rule: every core but one)
        from caixa import settings

        return int(settings.load(box)["workers"])

    # --- the import ---

    def run(
        self,
        box: Box,
        source: Path,
        options: Mapping[str, Any],
        progress: Callable[[Progress], None],
    ) -> RunResult:
        requirements.check("import audio", ["qaudio"])
        progress(Progress("opening", message="Looking at the folder"))
        source = _source(box, source)
        if not _has_vaults(source):
            return self._run_folder(box, source, options, progress)
        coming = self._coming(box, source, options)
        self._may_move(coming, options)
        taken = [one.name for one in coming if one.taken]
        if taken:
            raise InputError(
                f"The box has {'other vaults' if len(taken) > 1 else 'another vault'} called {listed(taken)} already.",
                ["Give each vault a name of its own. Nothing was brought in."],
            )
        result = RunResult()
        try:
            for one in coming:
                self._bring(box, one, options, progress, result, several=len(coming) > 1)
        finally:  # (stopped half-way, those before it are in the box all the same)
            audio.settle(box, [one.here or _at(box, one) for one in coming])
        return result

    def _bring(
        self,
        box: Box,
        one: Coming,
        options: Mapping[str, Any],
        progress: Callable[[Progress], None],
        result: RunResult,
        several: bool,
    ) -> None:
        from qaudio import commands

        steps, workers = AudioSteps(progress, one.name if several else ""), self._workers(
            box, options
        )
        if one.here:
            with qaudio_errors():
                found = when_free(
                    commands.take_in, one.here, one.source, move=False, workers=workers, progress=steps.of, cancelled=steps.stopped
                )  # fmt: skip
            new, there = len(found.of("transferred")), len(found.of("skipped"))
            result.inserted, result.unchanged = result.inserted + new, result.unchanged + there
            result.warnings += self._added(one, found)
            self._note(box, one.source, new, there)
            steps.check()
            return
        move = bool(options.get("move"))
        with qaudio_errors():
            came = when_free(
                commands.copy_vault, one.source, _at(box, one), move=move, workers=workers, progress=steps.of, cancelled=steps.stopped
            )  # fmt: skip
        steps.check()
        many = one.about.recordings
        result.inserted += many
        if move:
            result.originals_removed += many if came.renamed else came.originals_removed
        if came.failed:
            result.warnings.append(
                f"{plural(len(came.failed), 'file', 'files')} of {one.name} could not be copied and stay where they are: "
                + listing([f"{name} ({why})" for name, why in came.failed])
            )
        self._note(box, one.source, many, 0)

    def _note(self, box: Box, source: Path, new: int, there: int) -> None:
        with box.master() as master:
            master.finish_import(master.start_import(COLLECTOR, source), new, 0, there)
            master.commit()


def _source(box: Optional[Box], source: Path) -> Path:
    source = Path(source).expanduser()
    if not source.is_dir():
        raise InputError(f"There is no folder {source}.")
    if box is not None:
        inside = audio.root(box).resolve()
        if source.resolve() == inside or inside in source.resolve().parents:
            raise InputError("That is in this box already.", ["Choose a folder outside the box."])
    return source


def _has_vaults(source: Path) -> bool:
    """Whether a folder is a vault, or has vaults in it."""
    return audio.is_vault(source) or bool(audio.within(source))


def _brought(vault: Path, source: Path) -> bool:
    """Whether something in a vault came from this folder."""
    from qaudio import commands

    try:
        return any(
            one.source and Path(one.source) == source.resolve() for one in commands.imports(vault)
        )
    except (commands.QaudioError, OSError):
        return False


def _nowhere(name: str) -> Path:
    """A place that is never made, for a look without a box."""
    return Path(tempfile.gettempdir()) / "caixa-no-vault-here" / name


def _size_of(file: Path) -> int:
    try:
        return file.stat().st_size
    except OSError:
        return 0


def _no_room(box: Box, source: Path, needed: int, move: bool) -> str:
    """Why there is not enough room for the files of a folder; "" when there is."""
    free, here = shutil.disk_usage(box.root).free, source.stat().st_dev == box.root.stat().st_dev
    if needed <= free or (move and here):
        return ""
    return (
        f"There is not enough room for this: it needs {size(needed)}, and the box's disk has {size(free)} free."
        + (
            " To move the files into the box needs none, as both are on the same disk: go back and choose that."
            if here
            else ""
        )
    )


def _at(box: Optional[Box], one: Coming) -> Path:
    """Where a vault goes. (With one of its name there already, or without a box: a place that is never made.)"""
    if box is None:
        return _nowhere(one.name)
    return audio.root(box) / (f".{one.name} of another" if one.taken else one.name)


def _failed(found: Any) -> list[str]:
    failed = found.of("failed")
    if not failed:
        return []
    said = listing([f"{one.source.name} ({one.reason})" for one in failed])
    return [
        f"{plural(len(failed), 'file', 'files')} could not be read and stay where they are: {said}"
    ]


def listing(some: list[str]) -> str:
    more = f"; and {len(some) - NAMED:,} more" if len(some) > NAMED else ""
    return f"{'; '.join(some[:NAMED])}{more}."


def collectors() -> list[Audio]:
    return [Audio()]


__all__ = ["Audio", "AudioSteps", "COLLECTOR", "collectors"]
