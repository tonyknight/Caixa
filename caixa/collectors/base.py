"""The collector contract: how one kind of export enters a box.

A collector declares what it is (`CollectorInfo`: id, name, platform, accepted inputs, "how to
export" instructions, an options JSON Schema the UI renders as a form) and can

- `preview(source, options, box=None)`: a dry run that writes nothing: counts, date range, participants,
  unresolved handles;
- `run(box, source, options, progress)`: the real import into a box, reporting `Progress` as it goes.

The user interface is built from these declarations, so a new source needs no UI code.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable, Mapping, Optional, Protocol, runtime_checkable
from pathlib import Path

if TYPE_CHECKING:
    from caixa.box import Box

#: What a collector can be pointed at.
INPUT_KINDS = ("zip", "folder", "file", "database")


@dataclass(frozen=True)
class CollectorInfo:
    id: str
    name: str
    platform: str
    inputs: tuple[str, ...]
    how_to_export: str
    options_schema: dict[str, Any]

    def __post_init__(self) -> None:
        unknown = [kind for kind in self.inputs if kind not in INPUT_KINDS]
        if unknown or not self.inputs:
            raise ValueError(
                f"Collector '{self.id}' must accept at least one of {', '.join(INPUT_KINDS)}; "
                f"got {list(self.inputs)}."
            )


@dataclass
class Preview:
    """What a run would import, found without writing anything."""

    items: int = 0
    conversations: int = 0
    first: Optional[str] = None  # ISO date of the earliest item
    last: Optional[str] = None
    participants: list[str] = field(default_factory=list)
    unresolved: list[str] = field(default_factory=list)  # handles no person is known for
    warnings: list[str] = field(default_factory=list)
    #: What was found, in sentences, the first of them the most important; shown instead of the counts.
    about: list[str] = field(default_factory=list)
    #: Why this cannot be imported as it is. What was found is still said.
    blocked: str = ""


@dataclass(frozen=True)
class Asked:
    """What a collector asks about one source, once it has looked at it."""

    about: list[str]  # what the source is, in sentences
    #: The questions, in place of the collector's own. A subset of its options, with their defaults for this source.
    options_schema: dict[str, Any]


class Cancelled(Exception):
    """A person stopped the task (raised from its progress callback). A stage that carries on
    past its own errors lets this one through."""


@dataclass(frozen=True)
class Progress:
    stage: str  # a short machine-readable step: "reading", "importing", "rendering", …
    current: int = 0
    total: Optional[int] = None
    message: str = ""
    summary: bool = False  # a step's closing line: what it did, how long it took (always told)


@dataclass
class RunResult:
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    pages: int = 0
    translated: int = 0  # messages given a translation by this run
    unresolved: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    #: Files that changed place in the box, as (from, to) relative to it (a person was named and
    #: their files followed). Caixa keeps this for undo; it is not shown.
    moved: list[tuple[str, str]] = field(default_factory=list)
    #: Originals deleted from where they were found, once their copy in the box was checked (a PDF
    #: import that was asked to). Such an import cannot be undone: the box holds the only copy.
    originals_removed: int = 0
    #: Of an import of photos: how many videos it brought, which are in the home videos.
    videos: int = 0
    #: A vault of audio whose artists and albums are to be looked up next, in a job of its own.
    look_up: Optional[str] = None
    #: How many changes to the pages of identities it left waiting (`Box.add_pending`). They are drawn next.
    waiting: int = 0


@runtime_checkable
class Collector(Protocol):
    info: CollectorInfo

    # A collector's `preview` may also take `progress: Optional[Callable[[Progress], None]]`
    # (keyword). When it does, Caixa passes one, so a long preview can show how far it is and
    # can be cancelled (the callback raises). Collectors without it preview silently.
    def preview(
        self, source: Path, options: Mapping[str, Any], box: Optional["Box"] = None
    ) -> Preview: ...

    def run(
        self,
        box: "Box",
        source: Path,
        options: Mapping[str, Any],
        progress: Callable[[Progress], None],
    ) -> RunResult: ...


@runtime_checkable
class Asks(Protocol):
    """Optional: a collector whose questions depend on the source. It looks at it, without writing anything."""

    def ask(self, source: Path, box: Optional["Box"] = None) -> Asked: ...


@runtime_checkable
class PeopleAware(Protocol):
    """Optional: a collector that can name who its data is still missing, and redo its pages.

    Collectors that share one working folder share a `work_key`, so the service asks only one of
    them. `refresh` re-matches people from the box's current aliases, redraws the pages that
    changed (removing the ones that no longer apply) and updates the master.
    """

    work_key: str

    def unresolved(self, box: "Box") -> list[dict[str, Any]]: ...

    def refresh(
        self, box: "Box", progress: Callable[[Progress], None], scope: str = "pages"
    ) -> RunResult: ...
