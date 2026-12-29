"""Bringing vaults into a box (Istanbul/Phase1-QaudioIntegration, D6 to D11; Istanbul/QVideo, D32).

An importer of vaults is pointed at a folder and looks at it first, as the questions depend on what it is. A vault comes in
whole, by its own name and type, with everything a person did in it; so does each of a folder with several. A plain folder
becomes a vault of its own, or goes into one that the box has. The tool, qaudio or qvideo, does the work: this file says
where, asks a person what the tool needs to know, and tells them what came of it. `caixa.collectors.audio` and
`caixa.collectors.video` say what is different.
"""

from __future__ import annotations

import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping, Optional, Sequence

from caixa import requirements
from caixa.box import Box
from caixa.collectors.base import Asked, CollectorInfo, Preview, Progress, RunResult
from caixa.collectors.inputs import InputError
from caixa.collectors.photos import Steps, size
from caixa.parallel import MOST_WORKERS
from caixa.vaults import Vaults
from caixa.vaults.names import gone, listed, plural, wrong, years

#: The steps that are counted in bytes, not in files (the window knows them too: `Progress.tsx`).
IN_BYTES = ("copying",)
#: How many files that did not come are named; the rest are counted.
NAMED = 5
#: What `into` begins with: a new vault of a type, or one that the box has.
NEW, IN = "new:", "in:"
MOVE = (
    "Each file is DELETED from where it is once its copy in the box is checked; on the same disk, the folder itself moves, "
    "which needs no room. The box then holds the only copy. An import like this cannot be undone."
)


def options_schema(folder: str, into: str, page: str) -> dict[str, Any]:
    """What an importer of vaults can be told. `into` says what the answers to it are, `page` what shows a vault's name."""
    return {
        "type": "object",
        "properties": {
            "into": {"type": "string", "title": "Where it goes", "description": into},
            "name": {
                "type": "string",
                "title": "The vault's name in the box",
                "description": f"It is the name of its folder in {folder}, and what {page} and the dashboard call it.",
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


class VaultSteps(Steps):
    """A tool's progress, which names each part of its work, told as an import's steps."""

    #: By the tool's name for a part: the step of Caixa's that it is, and the words.
    SAID: Mapping[str, tuple[str, str]] = {}

    def __init__(self, tell: Optional[Callable[[Progress], None]], which: str = "") -> None:
        super().__init__(tell)
        self.which = which  # the vault, when there are several

    def of(self, what: str, total: int, done: int, name: str) -> None:
        stage, words = self.SAID.get(what, (what, "{done} of {total}"))
        far, all_ = (size(done), size(total)) if stage in IN_BYTES else (f"{done:,}", f"{total:,}")
        said = words.format(done=far, total=all_)
        self.say(Progress(stage, done, total, f"{self.which}: {said}" if self.which else said))


@dataclass
class Coming:
    """A vault that is pointed at, and what is to become of it."""

    source: Path
    about: Any  # what the tool says of it
    name: str  # in the box
    here: Optional[Path]  # the box has this very vault: only what is new in it comes
    taken: bool = False  # the box has another of this name

    @property
    def move(self) -> bool:
        """Whether it can be moved at all."""
        return self.here is None and not self.about.in_place


@dataclass
class Into:
    """Where the files of a plain folder go."""

    name: str
    purpose: str
    kind: str
    words: Mapping[str, tuple[str, str]]
    root: Path  # which is there when the vault is
    new: bool
    taken: bool = False  # the box has another of this name


class VaultImporter:
    """An importer of the vaults of one tool."""

    vaults: Vaults
    info: CollectorInfo
    steps: type[VaultSteps]
    #: What is asked of a plain folder: a sentence for its first question, and the same for someone who gave no answer.
    which: str
    which_one: str
    #: How a new vault of each type is offered.
    offered: Mapping[str, str]
    #: What each reason begins with for which a file stays, being there already.
    known: tuple[str, ...]
    #: What is said of a folder with nothing in it for a vault.
    none_in: str

    # --- what is different ---

    def _names(self, purpose: str, source: Path) -> tuple[str, ...]:
        """What a new vault of this type may well be called: the first that is free is suggested."""
        return (source.name,)

    def _new_parts(self, new: Sequence[Any], into: "Into") -> list[str]:
        """What of a plain folder is new, each with how many."""
        raise NotImplementedError

    def _new_lines(self, new: Sequence[Any], into: "Into") -> list[str]:
        """What else there is to say of it."""
        return []

    def _bytes(self, found: Any) -> int:
        """How much would come."""
        raise NotImplementedError

    def _own_notes(self, found: Any, into: "Into", would: bool) -> list[str]:
        """What a person should know of these files, before they say yes and when it is done."""
        raise NotImplementedError

    def _reasons(self, found: Any) -> dict[str, int]:
        """Why the others stay where they are, and how many: those that are not `known`."""
        reasons: dict[str, int] = {}
        for one in found.of("skipped"):
            if not one.reason.startswith(self.known):
                reasons[one.reason] = reasons.get(one.reason, 0) + 1
        return reasons

    def came_whole(self, root: Path, workers: Optional[int], steps: VaultSteps) -> list[str]:
        """What is still to be made of a vault that came as it is."""
        return []

    def prepare(self, root: Path, workers: Optional[int], steps: VaultSteps) -> list[str]:
        """What is made of a vault once files came in. Says what could not be."""
        raise NotImplementedError

    # --- what the folder is ---

    def ask(self, source: Path, box: Optional[Box] = None) -> Asked:
        """What the folder is, and what is to be asked about it."""
        source = self._source(box, source)
        ask = {name: dict(spec) for name, spec in self.info.options_schema["properties"].items()}
        if not self._has_vaults(source):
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
            about.insert(0, f"{len(coming)} {self.vaults.tool} vaults, which all come in whole:")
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
        about = [f"{source.name}: a folder that is not a {self.vaults.tool} vault yet."]
        new = {f"{NEW}{purpose}": self.offered[purpose] for purpose in self.vaults.types}
        labels, unavailable, into = dict(new), {}, ask["into"]
        for one in self.vaults.vaults(box) if box is not None else ():
            try:
                held = self.vaults.commands.about(one)
            except (self.vaults.error, OSError):
                continue
            choice = f"{IN}{one.name}"
            labels[choice] = f"{one.name}, the vault of {self.vaults.kind(held)} that the box has"
            if held.in_place:
                unavailable[choice] = (
                    f"{one.name} came from a folder that another program keeps, so nothing is filed there."
                )
            elif self.brought(one, source):
                into["default"] = choice
                about.append(
                    f"{one.name} has {self.vaults.things} from this folder already. Choose it again to add what is new."
                )
        into |= {"enum": list(labels), "x-labels": labels, "x-unavailable": unavailable}
        into["description"] = self.which
        name = ask["name"]
        name["x-when"] = {"option": "into", "is": list(new)}
        suggested = {
            one: self._suggested(box, one[len(NEW) :], source) for one in new
        }  # (by the answer before it)
        if len(set(suggested.values())) > 1:
            name["x-suggested"] = {"option": "into", "names": suggested}
        elif not (only := next(iter(suggested.values()))):
            name["description"] = (
                f"The box has a vault that is called {source.name}. " + name["description"]
            )
        else:
            name["default"] = only
        return Asked(
            about,
            {
                "type": "object",
                "properties": ask,
                "required": ["into", "name"],
                "additionalProperties": False,
            },
        )

    def _suggested(self, box: Optional[Box], purpose: str, source: Path) -> str:
        """A name for a new vault that no other of the box has; "" when all are taken. The one that this folder went into
        before is not another: an import that was stopped goes on with it."""
        for name in self._names(purpose, source):
            there = self.vaults.called(box, name) if box is not None else None
            if there is None or self._made_of(there, purpose, source):
                return name
        return ""

    def _made_of(self, vault: Path, purpose: str, source: Path) -> bool:
        """Whether a vault is one of this type that began with this folder, or has nothing in it yet."""
        try:
            held = self.vaults.commands.about(vault)
        except (self.vaults.error, OSError):
            return False
        return held.purpose == purpose and (
            not self.vaults.count(held) or self.brought(vault, source)
        )

    def _coming(self, box: Optional[Box], source: Path, options: Mapping[str, Any]) -> list[Coming]:
        """The vaults that a folder is, or has in it."""
        found = [source] if self.vaults.is_vault(source) else self.vaults.within(source)
        if options.get("into"):
            raise InputError(
                f"This is a {self.vaults.tool} vault already. It comes in whole, as a vault of its own."
            )
        wanted = str(options.get("name") or "").strip()
        if wanted and len(found) > 1:
            raise InputError(
                "There are several vaults in this folder, and each comes in by its own name.",
                ["To give one another name, point at its own folder."],
            )
        coming = []
        for one in found:
            with self.vaults.errors():
                about = self.vaults.commands.about(one)
            here = self.vaults.same(box, about.id) if box is not None else None
            name = here.name if here else wanted or one.name
            if wanted and here is None and (problem := wrong(wanted)):
                raise InputError(problem)
            taken = box is not None and here is None and self.vaults.called(box, name) is not None
            coming.append(Coming(one, about, name, here, taken))
        return coming

    def _says(self, one: Coming, several: bool) -> list[str]:
        """What a vault is, in a few lines; one line for each of several."""
        about = one.about
        when = years(about)
        what = [
            f"{one.source.name}: a {self.vaults.tool} vault of {self.vaults.kind(about)}.",
            f"{self.vaults.holds(about)}.",
        ]
        if when:
            what.append(f"From {when}." if " to " in when else f"Of {when}.")
        if one.here:
            what.append(
                f"The box has this very vault already ({self.vaults.folder}/{one.here.name}). Only what is new is added to it; "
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
        requirements.check(f"import {self.vaults.things}", [self.vaults.tool])
        source = self._source(box, source)
        if not self._has_vaults(source):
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
        move, several = bool(options.get("move")), len(coming) > 1
        said, whole = Preview(), 0  # bytes
        needed, free, without = 0, None, True  # room; and whether a move would need none
        if several:
            said.about.append(f"{len(coming)} {self.vaults.tool} vaults:")
        for one in coming:
            said.about += self._says(one, several)
            if one.here:
                new = self._new(one, options, box, progress)
                said.items += len(new.of("transferred"))
                said.warnings += self._added(one, new)
                continue
            said.items += self.vaults.count(one.about)
            whole += one.about.bytes
            if one.about.missing:
                said.warnings.append(
                    f"{one.name}: {plural(one.about.missing, 'file was', 'files were')} not in the vault when it was last "
                    "looked at, and cannot come."
                )
            with self.vaults.errors():
                to = self._at(box, one)
                comes = self.vaults.commands.copy_vault(
                    one.source, to, move=move, dry_run=True, workers=self._workers(box, options)
                )
                if not move:
                    without = without and one.move and self.vaults.commands.copy_vault(one.source, to, move=True, dry_run=True).renamed  # fmt: skip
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
        assert one.here is not None
        steps = self.steps(progress, one.name)
        with self.vaults.errors():
            found = self.vaults.commands.take_in(
                one.here, one.source, move=False, dry_run=True, workers=self._workers(box, options),
                progress=steps.of, cancelled=steps.stopped,
            )  # fmt: skip
        steps.check()
        return found

    def _added(self, one: Coming, found: Any) -> list[str]:
        known = len(found.of("skipped"))
        new = len(found.of("transferred"))
        return [
            f"{one.name}: {self.vaults.counted(one.about, new)} new, {known:,} there already."
        ] + _failed(found)

    # --- a plain folder ---

    def _into(self, box: Optional[Box], source: Path, options: Mapping[str, Any]) -> Into:
        """Which vault the folder goes into. The same import once more goes on with the vault it made."""
        into, name = str(options.get("into") or ""), str(options.get("name") or "").strip()
        if into.startswith(IN) and box is not None:
            there = self.vaults.called(box, into[len(IN) :])
            if there is None:
                raise gone(into[len(IN) :])
            with self.vaults.errors():
                held = self.vaults.commands.about(there)
            if held.in_place:
                raise InputError(
                    f"{there.name} came from a folder that another program keeps, so nothing is filed there."
                )
            return Into(
                there.name, held.purpose, self.vaults.kind(held), held.words, there, new=False
            )
        purpose = into[len(NEW) :] if into.startswith(NEW) else ""
        if purpose not in self.vaults.types:
            said = [f"into={NEW}{one}" for one in self.vaults.types]
            raise InputError(
                self.which_one,
                [
                    f"Say where it goes: {', '.join(said)}, or into={IN} and the name of a vault of the box."
                ],
            )
        name = name or self._suggested(box, purpose, source) or source.name
        if problem := wrong(name):
            raise InputError(problem)
        place = Into(
            name,
            purpose,
            self.vaults.types[purpose],
            self.vaults.words[purpose],
            _nowhere(name),
            new=True,
        )
        if box is None:
            return place
        there = self.vaults.called(box, name)
        if there is None:
            place.root = self.vaults.root(box) / name
            return place
        place.name, place.root, place.new = there.name, there, False
        place.taken = not self._made_of(there, purpose, source)
        if place.taken:  # (a place that is never made)
            place.name, place.root, place.new = name, _nowhere(name), True
        return place

    def preview_files(
        self,
        source: Path,
        options: Mapping[str, Any],
        box: Optional[Box],
        only: Sequence[Path],
        progress: Optional[Callable[[Progress], None]] = None,
    ) -> Preview:
        """What would come of these files of a folder, for another importer that leaves them to this one."""
        return self._preview_folder(box, source, options, progress, only=only)

    def run_files(
        self,
        box: Box,
        source: Path,
        options: Mapping[str, Any],
        only: Sequence[Path],
        progress: Callable[[Progress], None],
    ) -> RunResult:
        """Bring them in."""
        return self._run_folder(box, source, options, progress, only=only)

    def _preview_folder(
        self,
        box: Optional[Box],
        source: Path,
        options: Mapping[str, Any],
        progress: Optional[Callable[[Progress], None]],
        **only: Any,
    ) -> Preview:
        into, move, steps = (
            self._into(box, source, options),
            bool(options.get("move")),
            self.steps(progress),
        )
        steps.say(Progress("opening", message="Looking at the folder"))
        with self.vaults.errors():
            found = self.vaults.commands.take_in(
                into.root, source, purpose=into.purpose, move=move, dry_run=True, workers=self._workers(box, options),
                progress=steps.of, cancelled=steps.stopped, **only,
            )  # fmt: skip
        steps.check()
        new = found.of("transferred")
        said = Preview(items=len(new))
        said.about.append(
            f"{into.name}: a new vault of {into.kind}."
            if into.new
            else f"Into {into.name}, the vault of {into.kind} that the box has."
        )
        said.about.append(f"New: {listed(self._new_parts(new, into))}.")
        if of := sorted(one.year for one in new if one.year):
            said.first, said.last = of[0], of[-1]
            said.about.append(f"Of {of[0]}." if of[0] == of[-1] else f"From {of[0]} to {of[-1]}.")
        said.about += self._new_lines(new, into)
        bytes_ = self._bytes(found)
        if new:
            said.about.append(f"They take {size(bytes_)}.")
        if into.taken:
            said.blocked = f"The box has another vault called {into.name} already. Go back and give this one another name, or add to that one."
        elif box is not None and new:
            said.blocked = _no_room(box, source, bytes_, move)
        said.warnings = self._notes(found, into, move, would=True)
        return said

    def _notes(self, found: Any, into: Into, move: bool, would: bool) -> list[str]:
        """What a person should know, before they say yes and when it is done."""
        new, notes = found.of("transferred"), []
        known = [one for one in found.of("skipped") if one.reason.startswith(self.known)]
        if known and would:
            notes.append(
                f"{plural(len(known), 'is', 'are')} there already, and will not come in twice."
            )
        notes += self._own_notes(found, into, would)
        for reason, many in self._reasons(found).items():
            notes.append(
                f"{plural(many, 'file stays', 'files stay')} where {'it is' if many == 1 else 'they are'}: {reason}."
            )
        gone_then = sum(one.action != "convert" for one in new)
        if would and move and gone_then:
            notes.append(
                f"The {plural(gone_then, 'original', 'originals')} will be deleted, each once its copy is checked. This "
                "import cannot be undone."
            )
        return notes + _failed(found)

    def _run_folder(
        self,
        box: Box,
        source: Path,
        options: Mapping[str, Any],
        progress: Callable[[Progress], None],
        **only: Any,
    ) -> RunResult:
        """Bring in the files of a folder; with `only`, these of them (as qvideo's `take_in` has it)."""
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
        steps, result = self.steps(progress), RunResult()
        try:
            with self.vaults.errors():
                found = self.vaults.when_free(
                    self.vaults.commands.take_in, into.root, source, purpose=into.purpose, move=move, workers=workers,
                    progress=steps.of, cancelled=steps.stopped, **only,
                )  # fmt: skip
            new = found.of("transferred")
            result.inserted, result.unchanged = len(new), len(found.of("skipped"))
            result.warnings = self._notes(found, into, move, would=False)
            if move:
                result.originals_removed = sum(not one.source.exists() for one in new)
            if new or not into.new:  # (stopped half-way, these are in the box all the same)
                self._note(box, source, len(new), result.unchanged)
            steps.check()
            if into.new and not new and self.vaults.drop_empty(into.root):
                if only:
                    return result
                raise InputError(self.none_in.format(source=source), result.warnings)
            result.warnings += self.prepare(into.root, workers, steps)
            if new and self.vaults.commands.about(into.root).looks_up:
                result.look_up = into.name
            steps.say(Progress("rendering", message="Writing the pages"))
        finally:
            self.vaults.settle(box, [into.root])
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
            return None  # (the tool's own rule: every core but one)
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
        requirements.check(f"import {self.vaults.things}", [self.vaults.tool])
        progress(Progress("opening", message="Looking at the folder"))
        source = self._source(box, source)
        if not self._has_vaults(source):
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
            self.vaults.settle(box, [one.here or self._at(box, one) for one in coming])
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
        steps, workers = self.steps(progress, one.name if several else ""), self._workers(
            box, options
        )
        if one.here:
            with self.vaults.errors():
                found = self.vaults.when_free(
                    self.vaults.commands.take_in, one.here, one.source, move=False, workers=workers, progress=steps.of, cancelled=steps.stopped
                )  # fmt: skip
            new, there = len(found.of("transferred")), len(found.of("skipped"))
            result.inserted, result.unchanged = result.inserted + new, result.unchanged + there
            result.warnings += self._added(one, found)
            self._note(box, one.source, new, there)
            steps.check()
            result.warnings += self.came_whole(one.here, workers, steps)
            return
        move = bool(options.get("move"))
        with self.vaults.errors():
            came = self.vaults.when_free(
                self.vaults.commands.copy_vault, one.source, self._at(box, one), move=move, workers=workers, progress=steps.of, cancelled=steps.stopped
            )  # fmt: skip
        steps.check()
        many = self.vaults.count(one.about)
        result.inserted += many
        if move:
            result.originals_removed += many if came.renamed else came.originals_removed
        if came.failed:
            result.warnings.append(
                f"{plural(len(came.failed), 'file', 'files')} of {one.name} could not be copied and stay where they are: "
                + listing([f"{name} ({why})" for name, why in came.failed])
            )
        self._note(box, one.source, many, 0)
        result.warnings += self.came_whole(self._at(box, one), workers, steps)

    def _note(self, box: Box, source: Path, new: int, there: int) -> None:
        with box.master() as master:
            master.finish_import(master.start_import(self.info.id, source), new, 0, there)
            master.commit()

    # --- places ---

    def _source(self, box: Optional[Box], source: Path) -> Path:
        source = Path(source).expanduser()
        if not source.is_dir():
            raise InputError(f"There is no folder {source}.")
        if box is not None:
            inside = self.vaults.root(box).resolve()
            if source.resolve() == inside or inside in source.resolve().parents:
                raise InputError(
                    "That is in this box already.", ["Choose a folder outside the box."]
                )
        return source

    def _has_vaults(self, source: Path) -> bool:
        """Whether a folder is a vault, or has vaults in it."""
        return self.vaults.is_vault(source) or bool(self.vaults.within(source))

    def brought(self, vault: Path, source: Path) -> bool:
        """Whether something in a vault came from this folder."""
        try:
            return any(
                one.source and Path(one.source) == source.resolve()
                for one in self.vaults.commands.imports(vault)
            )
        except (self.vaults.error, OSError):
            return False

    def _at(self, box: Optional[Box], one: Coming) -> Path:
        """Where a vault goes. (With one of its name there already, or without a box: a place that is never made.)"""
        if box is None:
            return _nowhere(one.name)
        return self.vaults.root(box) / (f".{one.name} of another" if one.taken else one.name)


def _nowhere(name: str) -> Path:
    """A place that is never made, for a look without a box."""
    return Path(tempfile.gettempdir()) / "caixa-no-vault-here" / name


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


def _failed(found: Any) -> list[str]:
    failed = found.of("failed")
    if not failed:
        return []
    said = listing([f"{one.source.name} ({one.reason})" for one in failed])
    return [
        f"{plural(len(failed), 'file could not be read and stays where it is', 'files could not be read and stay where they are')}: {said}"
    ]


def listing(some: list[str]) -> str:
    more = f"; and {len(some) - NAMED:,} more" if len(some) > NAMED else ""
    return f"{'; '.join(some[:NAMED])}{more}."


def file_size(file: Path) -> int:
    try:
        return file.stat().st_size
    except OSError:
        return 0


__all__ = [
    "IN",
    "Into",
    "MOVE",
    "NEW",
    "VaultImporter",
    "VaultSteps",
    "file_size",
    "listing",
    "options_schema",
]
