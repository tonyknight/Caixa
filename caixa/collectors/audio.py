"""The Audio importer: music and spoken word into the box's `Audio/`, through qaudio
(Istanbul/Phase1-QaudioIntegration, D6 to D11).

It is pointed at a folder and looks at it first, as the questions depend on what it is. A qaudio vault comes in whole, by
its own name and type, with everything a person did in it; so does each of a folder with several. qaudio does the work: this
file says where, asks a person what qaudio needs to know, and tells them what came of it.
"""

from __future__ import annotations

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

COLLECTOR = "audio"
#: How many files that did not come are named; the rest are counted.
NAMED = 5
HOW_TO_EXPORT = (
    "Point Caixa at a folder. A qaudio vault comes in whole, by its name and its type: its audio, artists, albums, "
    "playlists, stars, plays, texts and pictures. A folder with several vaults in it brings all of them. The files are "
    "copied, and each copy is checked."
)
MOVE = (
    "Each file is DELETED from where it is once its copy in the box is checked; on the same disk, the folder itself moves, "
    "which needs no room. The box then holds the only copy. An import like this cannot be undone."
)
OPTIONS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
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
    }

    def __init__(self, tell: Optional[Callable[[Progress], None]], which: str = "") -> None:
        super().__init__(tell)
        self.which = which  # the vault, when there are several

    def of(self, what: str, total: int, done: int, name: str) -> None:
        stage, words = self.SAID.get(what, (what, "{done} of {total}"))
        said = words.format(done=f"{done:,}", total=f"{total:,}")
        self.say(Progress(stage, done, total, f"{self.which}: {said}" if self.which else said))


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
        coming = self._coming(box, _source(box, source), {})
        ask = {name: dict(spec) for name, spec in OPTIONS_SCHEMA["properties"].items()}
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

    def _coming(self, box: Optional[Box], source: Path, options: Mapping[str, Any]) -> list[Coming]:
        """The vaults that a folder is, or has in it."""
        from qaudio import commands

        found = [source] if audio.is_vault(source) else audio.within(source)
        if not found:
            raise InputError(
                f"{source} is not a qaudio vault.",
                ["A vault is a folder that qaudio made, or made ready."],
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
            self._show(box)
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
                + _named([f"{name} ({why})" for name, why in came.failed])
            )
        self._note(box, one.source, many, 0)

    def _note(self, box: Box, source: Path, new: int, there: int) -> None:
        with box.master() as master:
            master.finish_import(master.start_import(COLLECTOR, source), new, 0, there)
            master.commit()

    def _show(self, box: Box) -> None:
        """The page above the vaults, which is there from the first one on (D1), and the README's paragraph."""
        from qaudio import commands

        if audio.there(box):
            commands.page_above(audio.root(box))
            audio.tell_readme(box)


def _source(box: Optional[Box], source: Path) -> Path:
    source = Path(source).expanduser()
    if not source.is_dir():
        raise InputError(f"There is no folder {source}.")
    if box is not None:
        inside = audio.root(box).resolve()
        if source.resolve() == inside or inside in source.resolve().parents:
            raise InputError("That is in this box already.", ["Choose a folder outside the box."])
    return source


def _at(box: Optional[Box], one: Coming) -> Path:
    """Where a vault goes. (With one of its name there already, or without a box: a place that is never made.)"""
    if box is None:
        return one.source.parent / ".caixa-no-vault-here" / one.name
    return audio.root(box) / (f".{one.name} of another" if one.taken else one.name)


def _failed(found: Any) -> list[str]:
    failed = found.of("failed")
    if not failed:
        return []
    said = _named([f"{one.source.name} ({one.reason})" for one in failed])
    return [
        f"{plural(len(failed), 'file', 'files')} could not be read and stay where they are: {said}"
    ]


def _named(some: list[str]) -> str:
    more = f"; and {len(some) - NAMED:,} more" if len(some) > NAMED else ""
    return f"{'; '.join(some[:NAMED])}{more}."


def collectors() -> list[Audio]:
    return [Audio()]


__all__ = ["Audio", "AudioSteps", "COLLECTOR", "collectors"]
