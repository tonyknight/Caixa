"""The service layer: everything the interface and the command line can do, in one place.

`Service` holds one open box. `caixa worker` exposes its methods over JSON-RPC and `caixa …` calls
them directly, so anything the browser does can be scripted. Methods take and return plain data
(dicts, lists, strings, numbers) and raise `ServiceError` with a short `kind` a program can act on
and a message a person can read.

Methods that change the box are marked `write`; a read-only service (heir viewing, groundwork for
a later project) refuses every one of them and never writes anywhere in the box.
"""

from __future__ import annotations

import copy
import email
import email.message
import email.policy
import email.utils
import json

import contextlib
import functools
import inspect
import mimetypes
import queue
import re
import sys
import threading
import time
import traceback
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Iterator, Mapping, Optional, Sequence, TextIO, TypeVar, Union
from urllib.parse import urlparse

from chattr.pages import templates_fingerprint
from chattr.people import Contacts, mac_contacts_folder
from chattr.translation import TranslationError, is_local_endpoint

from caixa import owner as owner_file
from caixa import apple_intelligence, audio, contacts, photos, requirements, session_log, settings, summaries, translation, undo, video
from caixa.box import LAYOUT, Box, BoxError
from caixa.collectors.base import Asks, Cancelled, Collector, PeopleAware, Progress
from caixa.collectors.inputs import InputError
from caixa.documents.limits import Limits
from caixa.documents import pages as _documents_pages  # noqa: F401  (registers the documents' templates in what draws the pages)
from caixa.documents import records as document_records
from caixa.collectors.messages import alias_kind
from caixa.collectors.options import OptionsError, validate
from caixa.collectors.registry import Registry, discover
from caixa.master import CATEGORIES
from caixa.reset import reset_box
from caixa.jobs import FINISHED, JobStore
from caixa.mail import clean as mail_clean
from caixa.mail import index as mail_index
from caixa.mail import records as mail_records
from caixa.mail import senders as mail_senders
from caixa.mail import write as mail_write
from caixa.identities.names import MEDIA, VIDEOS
from caixa.obsidian import people as people_in_notes
from caixa.photos import people as people_in_photos
from caixa.state import State
from caixa.vaults import artists
from caixa.vaults import pages as pages_of_vaults
from caixa.vaults import player as vault_player
from caixa.vaults import upkeep as vaults
from caixa.vaults.kinds import FOLDERS, KINDS
from caixa.vaults.kinds import there as vaults_there
from caixa.vaults.names import gone, plural
from caixa.video import people as people_in_videos

if TYPE_CHECKING:
    from qaudio.commands import Page

PathLike = Union[str, Path]
TEXT_LIMIT = 2_000_000  # the largest text file `browse.file` includes in full
#: The option with which an importer deletes each original once the box holds it.
DELETES_ORIGINALS = {"photos": "move", "audio": "move", "video": "move", "pdf": "organized_only"}
#: The importers whose imports change the left bar's Social section (the index is drawn after them).
SOCIAL_COLLECTORS = frozenset({"facebook", "instagram"})
#: How long a search waits for the embedding model before it searches by words alone.
SEARCH_WAIT = 10


class ServiceError(Exception):
    """A request could not be done. `kind` says why in a word; the message says it in plain words."""

    kind = "error"

    def __init__(self, kind: str, message: str, data: Optional[dict[str, Any]] = None) -> None:
        super().__init__(message)
        self.kind = kind
        self.data = data or {}


class ReadOnlyError(ServiceError):
    def __init__(self, method: str) -> None:
        super().__init__("read_only", f"This box is open read-only, so '{method}' is not allowed.")


@dataclass(frozen=True)
class Method:
    name: str  # the protocol name, such as "box.create"
    attribute: str  # the Python method
    write: bool


F = TypeVar("F", bound=Callable[..., Any])
_METHODS: dict[str, Method] = {}


def method(name: str, write: bool = False) -> Callable[[F], F]:
    """Expose a `Service` method under a protocol name; writes are refused when read-only."""

    def decorate(function: F) -> F:
        @functools.wraps(function)
        def guarded(self: "Service", *args: Any, **kwargs: Any) -> Any:
            if write and self.read_only:
                raise ReadOnlyError(name)
            return function(self, *args, **kwargs)

        _METHODS[name] = Method(name, function.__name__, write)
        return guarded  # type: ignore[return-value]

    return decorate


def _iso(timestamp: float) -> str:
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat(timespec="seconds")


def _entry(path: Path, shown: str) -> dict[str, Any]:
    info = path.stat()
    is_dir = path.is_dir()
    return {
        "name": path.name,
        "path": shown,
        "kind": "directory" if is_dir else "file",
        "size": None if is_dir else info.st_size,
        "modified": _iso(info.st_mtime),
    }


def _listing(folder: Path, show_hidden: bool = False) -> list[Path]:
    """Folders first, then files, each by name; names that start with a dot only when asked."""
    found = [p for p in folder.iterdir() if show_hidden or not p.name.startswith(".")]
    return sorted(found, key=lambda p: (not p.is_dir(), p.name.casefold()))


def _readable(folder: Path) -> bool:
    """Whether macOS lets this program list the Contacts folder (it refuses without Full Disk
    Access)."""
    try:
        next(folder.iterdir(), None)
    except OSError:
        return False
    return True


#: The jobs that write a session log (`caixa.session_log`), by the name each gives its file.
SESSION_KINDS = {
    "documents-enrich": "documents enrich",
    "documents-embed": "documents embed",
    "documents-reprocess": "documents reprocess",
}


def session_kind(job: Mapping[str, Any]) -> Optional[str]:
    """The name of a job's session log, or None for a job that keeps none."""
    if job["kind"] == "import" and job.get("collector") == "pdf":
        return "PDF import"
    return SESSION_KINDS.get(job["kind"])


#: What runs beside the other jobs, one after another: it waits for the network and hardly uses the computer.
ASIDE = tuple(vaults.look_up_job(kind) for kind in KINDS.values())


class Interrupted(Exception):
    """Raised inside a job of `ASIDE` when Caixa is closed: it goes on when the box is opened again."""


class JobCancelled(Cancelled):
    """Raised inside a running import, from its progress callback, when a person cancelled it."""


@contextlib.contextmanager
def _printed_to(log: TextIO) -> Iterator[None]:
    with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        yield


class _Pace:
    """Pass progress on at a pace a person can read: every change of stage, the first and last
    step of each stage, and otherwise at most one step every `interval` seconds. (An export can
    hold thousands of conversations; saving and announcing every one would slow the import.)"""

    def __init__(self, emit: Callable[[Progress], None], interval: float = 0.2) -> None:
        self.emit, self.interval = emit, interval
        self.stage: Optional[str] = None
        self.sent = 0.0
        self.held: Optional[Progress] = None

    def __call__(self, step: Progress) -> None:
        now = time.monotonic()
        changed = step.stage != self.stage
        finished = step.total is not None and step.current >= step.total
        if changed:
            self.flush()
        if changed or finished or now - self.sent >= self.interval:
            self.stage, self.sent, self.held = step.stage, now, None
            self.emit(step)
        else:
            self.held = step

    def flush(self) -> None:
        """Send the last step that was held back, if any."""
        held, self.held = self.held, None
        if held is not None:
            self.emit(held)


#: How a job is getting on, written to the terminal Caixa was started from (`caixa serve` runs the
#: service in its own process, so its error stream is that terminal) with this mark in front.
TERMINAL_MARK = "[caixa] "


class _Terminal:
    """Tell the terminal that started Caixa how a job is getting on: each new stage, each
    recording put through speech-to-text, and otherwise a line every few seconds."""

    def __init__(self, job: int, interval: float = 5.0, out: Any = None) -> None:
        self.job, self.interval = job, interval
        self.out = out if out is not None else sys.__stderr__
        self.stage: Optional[str] = None
        self.message = ""
        self.sent = 0.0

    def __call__(self, step: Progress) -> None:
        now = time.monotonic()
        each = (step.stage == "transcribing" and step.message != self.message) or step.summary
        if step.stage == self.stage and not each and now - self.sent < self.interval:
            return
        self.stage, self.message, self.sent = step.stage, step.message, now
        count = f" {step.current:,}/{step.total:,}" if step.total else ""
        text = f"{TERMINAL_MARK}job {self.job}: {step.stage}{count}"
        if step.message:
            text += f" - {step.message}"
        try:
            print(text, file=self.out, flush=True)
        except (OSError, ValueError, AttributeError):
            pass  # no terminal to tell


Listener = Callable[[str, dict[str, Any]], None]


def _limits(
    max_minutes: Optional[float], max_documents: Optional[int], filter: Optional[dict[str, Any]]
) -> dict[str, Any]:
    """The limits and the filter of a time-boxed job, as options (only those given)."""
    found: dict[str, Any] = {}
    if max_minutes:
        found["max_minutes"] = float(max_minutes)
    if max_documents:
        found["max_documents"] = int(max_documents)
    if filter:
        found["filter"] = {k: v for k, v in dict(filter).items() if v not in (None, "")}
    return found


def _filtered(box: Box, queue: str, filter: dict[str, Any], advisory: bool = False) -> list[str]:
    """The item ids a filter names among the documents of a queue (see `caixa.documents.maintenance`).
    In the reading queue, only the organized documents with `advisory`, and only the others without."""
    from caixa.documents import maintenance

    low, high = filter.get("year_from"), filter.get("year_to")
    years = None
    if low is not None or high is not None:
        years = (int(low if low is not None else 0), int(high if high is not None else 9999))
    found = maintenance.candidates(
        box, queue, years=years, identity=filter.get("identity"), category=filter.get("category"),
        tag=filter.get("tag"), item_ids=filter.get("item_ids"), limit=10**9,
    )  # fmt: skip
    return [c["item_id"] for c in found["candidates"] if queue == "text" or c["organized"] == advisory]


class Service:
    METHODS = _METHODS

    def __init__(
        self,
        box: Optional[PathLike] = None,
        read_only: bool = False,
        registry: Optional[Registry] = None,
        roots: Optional[Sequence[PathLike]] = None,
        state: Optional[State] = None,
        batch_pages: bool = False,
    ) -> None:
        self.state = state  # what to remember between runs; None keeps nothing
        #: Changes to people wait for `people.update` instead of each starting a redraw (Caixa's
        #: window: the owner sorts many people, then draws them all at once).
        self.batch_pages = batch_pages
        self.read_only = read_only
        self.registry = registry or discover()
        self.roots = [Path(r).resolve() for r in (roots if roots is not None else [Path.home()])]
        self.box: Optional[Box] = None
        self.jobs: Optional[JobStore] = None
        self._listeners: list[Listener] = []
        self._queue: "queue.Queue[Optional[int]]" = queue.Queue()
        self._runner: Optional[threading.Thread] = None
        self._queue_aside: "queue.Queue[Optional[int]]" = queue.Queue()
        self._runner_aside: Optional[threading.Thread] = None
        self._closing = threading.Event()
        #: Set while another job has the audio, or the videos: looking up steps aside.
        self._alone = {name: threading.Event() for name in KINDS}
        self._asking = {name: threading.Lock() for name in KINDS}  # held while the sources are asked about a vault of the kind
        self._asked_about: Optional[tuple[str, str]] = None  # its job and that vault, as long as it goes on with what is new in it
        self._cancelled: set[int] = set()
        self._finished: dict[int, threading.Event] = {}
        self._lock = threading.Lock()
        self._albums = threading.Lock()  # one change of the photos' albums at a time
        self._players = vault_player.Players(self.read_only)  # the tools' side of the vaults' pages
        self._previews: dict[str, threading.Event] = {}  # previews being watched, by token
        if box is not None:
            self.box_open(str(box))

    def close(self, cancel: bool = False) -> None:
        """Stop the runners. A job still running finishes its current step; with `cancel`, every
        unfinished job is cancelled first (for when whoever asked for them has gone away). Looking up
        just stops: it goes on when the box is opened again."""
        if cancel and self.jobs is not None and not self.read_only:
            for job in self.jobs.list(limit=1000):
                if job["status"] in ("queued", "running") and job["kind"] not in ASIDE:
                    with self._lock:
                        self._cancelled.add(job["id"])
        with self._lock:
            runner, self._runner = self._runner, None
            aside, self._runner_aside = self._runner_aside, None
        self._closing.set()
        for thread, jobs in ((runner, self._queue), (aside, self._queue_aside)):
            if thread is not None:
                jobs.put(None)
        for thread in (runner, aside):
            if thread is not None:
                thread.join(timeout=30)
        self._closing.clear()

    # --- Calling by name (what the worker and tests use) ------------------------------------

    def call(self, name: str, params: Optional[dict[str, Any]] = None) -> Any:
        """Run a method by its protocol name with keyword parameters."""
        known = self.METHODS.get(name)
        if known is None:
            raise ServiceError("unknown_method", f"There is no method '{name}'.")
        if known.write and self.read_only:  # before anything else, whatever the parameters
            raise ReadOnlyError(name)
        function = getattr(self, known.attribute)
        try:
            inspect.signature(function).bind(**(params or {}))
        except TypeError as error:
            raise ServiceError(
                "invalid_params", f"Wrong parameters for '{name}': {error}."
            ) from None
        return function(**(params or {}))

    # --- The box ----------------------------------------------------------------------------

    def _require_box(self) -> Box:
        if self.box is None:
            raise ServiceError(
                "no_box", "You need to open a box first (create one, or open an existing one)."
            )
        return self.box

    @method("box.create", write=True)
    def box_create(self, path: str, name: str = "", owner: str = "") -> dict[str, Any]:
        try:
            box = Box.create(path, name=name)
        except BoxError as error:
            raise ServiceError("conflict", str(error)) from None
        if owner.strip():
            with box.master() as master:
                master.add_person(owner, is_owner=True)
        self._attach(box)
        return self.box_status()

    @method("box.open")
    def box_open(self, path: str) -> dict[str, Any]:
        try:
            box = Box.open(path)
            box.status(read_only=self.read_only)
        except BoxError as error:
            raise ServiceError("not_found", str(error)) from None
        except (FileNotFoundError, RuntimeError) as error:
            raise ServiceError(
                "not_found",
                f"{path} can't be opened read-only yet: open it once with Caixa first ({error}).",
            ) from None
        self._attach(box)
        return self.box_status()

    def _attach(self, box: Box) -> None:
        """Make `box` the open box and open its jobs table (marking anything a crash left)."""
        self.close()
        with self._lock:  # job numbers belong to a jobs table: another box's (or a reset's) restart
            self._finished.clear()
            self._cancelled.clear()
        self.box = box
        if not self.read_only and box.master_path.exists():
            with box.master() as master:  # what was typed into the owner's file while closed
                owner_file.apply(box, master, force=True)
        if not self.read_only:
            contacts.follow(box)  # (a box made before Caixa kept what the contacts file says)
        if self.state is not None:
            self.state.remember_box(str(box.root), box.name)
        path = box.caixa_dir / "jobs.sqlite"
        if self.read_only:
            self.jobs = JobStore(path, read_only=True) if path.is_file() else None
        else:
            self.jobs = JobStore(path)
            self.jobs.mark_interrupted()
            if box.layout < LAYOUT:
                self._move_files(box)
            elif box.pages != templates_fingerprint():
                self._redraw_older(box)
            elif box.pending()["changes"] and self._people_aware():
                # changes made last time and never drawn: draw them now
                self._refresh_job(str(box.pending()["scope"] or "pages"))
            if self.batch_pages:  # (in Caixa's window; a command has something else to do)
                self._go_on_looking_up()
                if not self._busy() and self._notes_behind(box):  # (a drawing of the pages sees to it too)
                    self._enqueue("obsidian-draw", None, None, {"only_behind": True})

    def _redraw_older(self, box: Box) -> None:
        """Pages drawn by an older Caixa lack what this one draws (a page's script is brought up to
        date when it is served, its contents are not): draw them again, once. The drawing records
        the new templates, so the next opening starts nothing."""
        chattr_db = box.caixa_dir / "work" / "chattr" / "Database" / "chattr.sqlite"
        if chattr_db.is_file():
            self._enqueue("refresh", None, None, {"pages": "redrawn with this version of Caixa"})
            return
        from caixa.documents.pages import draw_documents

        draw_documents(box)  # (a box of PDFs alone has no messages to draw: its documents' page is all)
        box.mark_pages(templates_fingerprint())

    def _move_files(self, box: Box) -> None:
        """A box built before every source had an Attachments folder: draw its pages again, which
        moves its files there (filing follows where files belong); the box is marked once that has
        finished. Stopped or failed, it is started again the next time the box is opened."""
        chattr_db = box.caixa_dir / "work" / "chattr" / "Database" / "chattr.sqlite"
        if not chattr_db.is_file():
            box.mark_layout(LAYOUT)  # nothing filed yet
            return
        self._enqueue("refresh", None, None, {"layout": LAYOUT})

    @method("box.reset", write=True)
    def box_reset(self, forget_names: bool = False) -> dict[str, Any]:
        """Take out everything that was imported, keeping the box's settings, its owner and (unless
        `forget_names`) the names given by hand; see `caixa.reset`."""
        box = self._require_box()
        if self._busy():
            raise ServiceError(
                "busy", "An import is running. Wait for it to finish (or cancel it), then reset."
            )
        asked_about = [(job["kind"], job["options"]["vault"]) for job in self._unfinished() if job["kind"] in ASIDE]
        self.close()
        done = reset_box(box, forget_names=forget_names)
        if photos.there(box):  # (the library stays, and with it who is in the photos)
            if forget_names:
                people_in_photos.forget(box)
            self._index_follows_photos(box, lambda step: None)
        if vaults_there(box):  # (and so do the vaults)
            if forget_names:
                people_in_videos.forget(box)
            self._index_follows_vaults(box, lambda step: None, people=True)
        self._attach(box)
        for asked in asked_about:  # (the vaults are there as before)
            self._look_up_next(*asked)
        self._announce("box.reset", {"removed": done.removed})
        return {"removed": done.removed, "left": done.left, "names_kept": done.names_kept}

    @method("box.status")
    def box_status(self) -> dict[str, Any]:
        from caixa.obsidian import importing
        from caixa.photos import upkeep

        box = self._require_box()
        held = {name: vaults.held(kind, box) for name, kind in KINDS.items()}
        return {**box.status(read_only=self.read_only), "photos": upkeep.held(box), **held, "obsidian": importing.held(box, self.read_only)}

    # --- Finding out what is wrong ----------------------------------------------------------

    @method("diagnostics.report")
    def diagnostics_report(
        self, collector: Optional[str] = None, source: Optional[str] = None
    ) -> dict[str, str]:
        """A text report to paste when something does not work; with a collector and a source, it
        also says what Caixa sees in that source. Names and numbers are never in it."""
        from caixa import diagnostics

        return {"text": diagnostics.report(self, collector, source)}

    # --- What is remembered between runs ----------------------------------------------------

    @method("session.get")
    def session_get(self) -> dict[str, Any]:
        """The boxes opened lately, and where you were in the open box (section, unfinished import)."""
        recent = self.state.recent_boxes() if self.state else []
        view: Optional[str] = None
        draft: Optional[dict[str, Any]] = None
        if self.state is not None and self.box is not None:
            view, draft = self.state.view(str(self.box.root))
        return {
            "recent": recent,
            "last_box": self.state.last_box() if self.state else None,
            "box": str(self.box.root) if self.box else None,
            "view": view,
            "draft": draft,
        }

    @method("session.set")
    def session_set(self, values: dict[str, Any]) -> dict[str, Any]:
        """Keep the section (`view`) and/or the import `draft` for the open box (`draft: null`
        clears it). This is saved beside Caixa's own files, not in the box, so it works read-only.
        """
        box = self._require_box()
        unknown = sorted(set(values) - {"view", "draft"})
        errors = [f"'{name}' is not something Caixa remembers." for name in unknown]
        view = values.get("view")
        if (
            "view" in values
            and view is not None
            and not (isinstance(view, str) and len(view) <= 40)
        ):
            errors.append("'view' must be a short text.")
        draft = values.get("draft")
        if "draft" in values and draft is not None and not isinstance(draft, dict):
            errors.append("'draft' must be an object, or null to clear it.")
        if errors:
            raise ServiceError("invalid_params", " ".join(errors), {"errors": errors})
        if self.state is not None:
            try:
                self.state.set_view(str(box.root), **{k: values[k] for k in values})
            except ValueError as error:
                raise ServiceError("invalid_params", str(error)) from None
        return self.session_get()

    @method("session.forget")
    def session_forget(self, path: str) -> dict[str, Any]:
        """Take a box off the recent list (the box itself is left alone)."""
        if self.state is not None:
            self.state.forget_box(path)
        return self.session_get()

    @method("collectors.list")
    def collectors_list(self) -> list[dict[str, Any]]:
        """Every collector; with a box open, an option that follows a box setting (`x-setting`)
        starts from that setting's value, so the wizard shows what the run will use."""
        described = self.registry.describe()
        if self.box is None:
            return described
        saved = settings.load(self.box)
        for entry in described:
            schema = copy.deepcopy(entry["options_schema"])
            for spec in schema["properties"].values():
                key = spec.get("x-setting")
                if key and key in saved:
                    spec["default"] = saved[key]
                flag = spec.get("x-on-when-set")
                if flag:
                    spec["default"] = saved.get(flag) not in (None, "")
            entry["options_schema"] = schema
        return described

    # --- Settings ---------------------------------------------------------------------------

    @method("settings.get")
    def settings_get(self) -> dict[str, Any]:
        box = self._require_box()
        values = settings.load(box)
        endpoint = str(values.get("translation.endpoint") or "")
        schema = copy.deepcopy(settings.SCHEMA)
        mac = apple_intelligence.check(build=False)
        if not mac["ready"] and mac["reason"] != "not_built":  # (not built yet: Test builds it)
            for name in ("summaries.provider", "translation.provider"):
                schema["properties"][name]["x-unavailable"] = {"apple": mac["message"]}
        return {
            "values": values,
            "schema": schema,
            "apple": {"ready": bool(mac["ready"]), "message": mac["message"]},
            "box": {"root": str(box.root), "name": box.name},
            # whether a key is saved for this endpoint; the key itself never leaves the worker
            "translation": {"key_saved": self._keys().get(endpoint) is not None},
        }

    @method("contacts.check")
    def contacts_check(self) -> dict[str, Any]:
        """How many people each source of contacts in the settings can name, so a person can
        see that it works: `mac` and `file` are each `{on, people, problem}`."""
        box = self._require_box()
        values = settings.load(box)
        region = str(values.get("contacts.region") or "US")
        folder = mac_contacts_folder()
        mac: dict[str, Any] = {"on": bool(values.get("contacts.mac")), "people": 0, "problem": ""}
        if mac["on"]:
            if sys.platform != "darwin" and not folder.is_dir():
                mac["problem"] = "not_a_mac"
            else:
                mac["people"] = len(Contacts.from_macos(folder, region))
                if not mac["people"]:
                    mac["problem"] = "no_access" if not _readable(folder) else "empty"
        file: dict[str, Any] = {
            "on": bool(contacts.chosen(box)), "people": contacts.count(box), "problem": contacts.trouble(box) or "",
        }  # fmt: skip
        return {"mac": mac, "file": file}

    def _keys(self) -> translation.Keys:
        return translation.Keys(self.state.path.parent if self.state is not None else None)

    @method("translation.key")
    def translation_key(self, endpoint: str, key: str) -> dict[str, Any]:
        """Save the key for this endpoint's host (an empty key forgets it). It is kept in
        Caixa's own folder, never in the box."""
        if key.strip() and not is_local_endpoint(endpoint):
            if urlparse(endpoint).scheme != "https":
                raise ServiceError(
                    "invalid_params",
                    "A key is only sent over https. Give an https:// endpoint first.",
                )
        self._keys().set(endpoint, key)
        return {"key_saved": self._keys().get(endpoint) is not None}

    @method("translation.test")
    def translation_test(self, values: dict[str, Any], key: str = "") -> dict[str, Any]:
        """Try the endpoint, model and key (the saved key unless one is given) with one fixed
        sentence. Nothing from the box is sent."""
        return translation.check(values, self._keys(), key or None)

    @method("apple.check")
    def apple_check(self) -> dict[str, Any]:
        """Whether Apple Intelligence (the Mac's own model) can be used now, or why not; the
        helper is not built here (Test builds it)."""
        return apple_intelligence.check(build=False)

    @method("summaries.test")
    def summaries_test(self, values: dict[str, Any], key: str = "") -> dict[str, Any]:
        """Try the summaries endpoint and model (translation's when empty) on a made-up
        conversation. Nothing from the box is sent."""
        return summaries.check(values, self._keys(), key or None)

    @method("settings.set", write=True)
    def settings_set(self, values: dict[str, Any]) -> dict[str, Any]:
        box = self._require_box()
        try:
            settings.save(box, values)
        except OptionsError as error:
            raise ServiceError("invalid_params", str(error), {"errors": error.errors}) from None
        return self.settings_get()

    # --- Browsing the box -------------------------------------------------------------------

    def _inside_box(self, relative: str) -> Path:
        """A path in the visible part of the box: not outside it, not Caixa's own `.caixa/`."""
        root = self._require_box().root.resolve()
        wanted = (root / relative).resolve() if relative else root
        if Path(relative).is_absolute() or not wanted.is_relative_to(root):
            raise ServiceError("outside_roots", f"'{relative}' is outside the box.")
        parts = wanted.relative_to(root).parts
        if parts and parts[0].casefold() == ".caixa":  # (some disks do not tell capitals apart)
            raise ServiceError("outside_roots", "That part of the box belongs to Caixa itself.")
        if photos.is_private(parts):
            raise ServiceError("outside_roots", "That part of the photo library is qfoto's own.")
        for kind in KINDS.values():
            if kind.is_private(parts):
                raise ServiceError("outside_roots", f"That part of the vault is {kind.tool}'s own.")
        if not wanted.exists():
            raise ServiceError("not_found", f"'{relative}' is not in the box.")
        return wanted

    @method("browse.list")
    def browse_list(self, path: str = "") -> dict[str, Any]:
        folder = self._inside_box(path)
        if not folder.is_dir():
            raise ServiceError("not_found", f"'{path}' is not a folder.")
        root = self._require_box().root.resolve()
        here = "" if folder == root else folder.relative_to(root).as_posix()
        entries = []
        for child in _listing(folder):
            if not child.resolve().is_relative_to(root):  # a link out of the box is not shown
                continue
            shown = f"{here}/{child.name}" if here else child.name
            entries.append(_entry(child, shown))
        return {"path": here, "entries": entries}

    def resolve_box_file(self, path: str) -> dict[str, Any]:
        """Resolve a visible file inside the open box without eagerly reading its contents."""
        file = self._inside_box(path)
        if not file.is_file():
            raise ServiceError("not_found", f"'{path}' is not a file.")
        info = file.stat()
        mime = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        inside = file.relative_to(self._require_box().root.resolve()).parts
        if inside[0] in FOLDERS and len(inside) > 2:  # (computers name the types of audio and video each in their way)
            mime = vault_player.media_type(file, inside[0]) or mime
        return {
            "path": file.relative_to(self._require_box().root.resolve()).as_posix(),
            "name": file.name,
            "mime": mime,
            "size": info.st_size,
            "mtime_ns": info.st_mtime_ns,
            "modified": _iso(info.st_mtime),
            "absolute": str(file),
        }

    @method("photos.change", write=True)
    def photos_change(self, asked: dict[str, Any]) -> dict[str, Any]:
        """Make or change an album or a smart album, as the gallery asked: qfoto does it (D19). Gives
        what the gallery is to be answered with: a status, and all the albums as they are then."""
        box = self._require_box()
        if not photos.there(box):
            raise ServiceError("not_found", "This box has no photos yet.")
        requirements.check("change albums", ["qfoto"])
        from qfoto import commands

        with self._albums:  # one at a time: qfoto takes a library for itself while it changes it
            status, said = commands.change_albums(photos.root(box), json.dumps(asked).encode("utf-8"))
        return {"status": status, "answer": said}

    def player_page(self, file: Path, address: str) -> Optional["Page"]:
        """The page of vaults of audio or video, when `file` is that, for a box that is served at `address`."""
        if self.box is None:
            return None
        with self._lock:
            return self._players.page(self.box, file, address)

    def vault_change(self, kind: str, vault: str, body: bytes) -> dict[str, Any]:
        """What the page of a vault asks to be kept, for the server: with a status, and what the page is told."""
        return self.audio_change(vault, body) if kind == audio.SLUG else self.video_change(vault, body)

    @method("audio.change", write=True)
    def audio_change(self, vault: str, asked: Any) -> dict[str, Any]:
        """Keep what a person did in the player, in this vault: stars, plays, playlists, photos and notes, and who
        is meant. qaudio does it (D21). Gives what the player is to be answered with: a status, and what it says."""
        return self._change_vault("audio", vault, asked)

    @method("video.change")
    def video_change(self, vault: str, asked: Any) -> dict[str, Any]:
        """Keep what a person did on the page of the videos, in this vault: stars, plays, playlists, notes, and who and
        what is in them. qvideo does it (Istanbul/QVideo, D38), and refuses it when this is read-only: all but opening a
        video in this computer's own player, which changes nothing."""
        return self._change_vault("video", vault, asked)

    def _change_vault(self, name: str, vault: str, asked: Any) -> dict[str, Any]:
        kind = KINDS[name]
        requirements.check("keep what you do on the page", [kind.tool])
        body = asked if isinstance(asked, bytes) else json.dumps(asked).encode("utf-8")
        box = self._require_box()
        status, said = self._players.change(kind, box, vault, body)
        if name == "video" and status == 200 and json.loads(body).get("tags") and people_in_videos.follow(box):
            undo.note_people_change(box)  # (they said who is in the videos: that is somebody of the box)
            self._redraw("pages")
        return {"status": status, "answer": said}

    @method("audio.scan", write=True)
    def audio_scan(self, vault: str) -> dict[str, Any]:
        """Bring a vault in step with its files, as a job: after changes made by hand in its folder, or in another
        program (D22). What was not heard for its loudness yet is heard."""
        return self._look_after("audio-scan", vault)

    @method("audio.rebuild", write=True)
    def audio_rebuild(self, vault: str) -> dict[str, Any]:
        """Read every file of a vault again and make its database anew, as a job. No audio is changed, and what a
        person did in it stays."""
        return self._look_after("audio-rebuild", vault)

    @method("audio.lookup", write=True)
    def audio_lookup(self, vault: str) -> dict[str, Any]:
        """Ask the sources about the artists and albums of a vault that were not looked up yet, as a job that runs
        beside the others (D12). It can be stopped, and goes on from there the next time."""
        return self._look_after("audio-lookup", vault)

    @method("video.scan", write=True)
    def video_scan(self, vault: str) -> dict[str, Any]:
        """Bring a vault of videos in step with its files, as a job: after changes made by hand in its folder, or in another
        program (Istanbul/QVideo, R20). Videos without a picture get theirs."""
        return self._look_after("video-scan", vault)

    @method("video.rebuild", write=True)
    def video_rebuild(self, vault: str) -> dict[str, Any]:
        """Read every file of a vault of videos again and make its database anew, as a job. No video is changed, and what a
        person did in it stays."""
        return self._look_after("video-rebuild", vault)

    @method("video.lookup", write=True)
    def video_lookup(self, vault: str) -> dict[str, Any]:
        """Ask the sources about the artists of a vault of entertainment that were not looked up yet, as a job that runs
        beside the others (Istanbul/QVideo, D39). It can be stopped, and goes on from there the next time."""
        return self._look_after("video-lookup", vault)

    def _look_after(self, job: str, vault: str) -> dict[str, Any]:
        kind = KINDS[job.partition("-")[0]]
        there = kind.called(self._require_box(), vault)
        if there is None:
            raise ServiceError("not_found", str(gone(vault)))
        if job not in ASIDE:
            return self._enqueue(job, None, None, {"vault": there.name})
        about = pages_of_vaults.about(kind, there)
        if about is not None and not kind.asks(about):
            raise ServiceError("conflict", f"Nobody is ever asked about what is in {there.name}: it is {kind.kind(about)}.")
        if about is not None and not about.looks_up:
            settings_file = there / kind.own / "vault.yaml"
            raise ServiceError("conflict", f"Looking up is turned off for {there.name}: look_up: off in {settings_file}.")
        return self._look_up_next(job, there.name)

    @method("obsidian.draw", write=True)
    def obsidian_draw(self) -> dict[str, Any]:
        """Draw the reader of the notes again, as a job: from the box alone, no vault is needed (Istanbul/Obsidian, D37)."""
        from caixa.obsidian import store

        if not store.vaults_of(self._require_box()):
            raise ServiceError("not_found", "This box has no notes yet.")
        return self._enqueue("obsidian-draw", None, None, {})

    @method("obsidian.update", write=True)
    def obsidian_update(self, vault: str) -> dict[str, Any]:
        """Bring a vault of the box up to date from the folder it came from, as an import (Istanbul/Obsidian, D37)."""
        from caixa.obsidian import importing

        row = next((one for one in importing.rows(self._require_box()) if one.name == vault), None)
        if row is None:
            raise ServiceError("not_found", f"There is no vault called {vault} in this box.")
        if not Path(row.source).is_dir():
            raise ServiceError(
                "input",
                f"The folder {row.source} is not there. If it is on a disk that is not connected, connect it. If the vault is in "
                f"another place now, import it from there, and say that it is {row.name}.",
            )
        return self.import_start(importing.COLLECTOR, row.source)

    @method("obsidian.versions")
    def obsidian_versions(self, vault: str, note: str) -> dict[str, Any]:
        """The days on which a note changed, from the history that the box keeps of its vault: the newest first, each with what the
        note was called then (Istanbul/Obsidian, D38). `note`: its path in the vault, without `.md`."""
        from caixa.obsidian import earlier

        return self._of_notes(lambda: earlier.days(self._require_box(), vault, note))

    @method("obsidian.version")
    def obsidian_version(self, vault: str, note: str, day: str) -> dict[str, Any]:
        """A note as it was at the end of a day on which it changed, as the page of the notes shows it (Istanbul/Obsidian, D38)."""
        from caixa.obsidian import earlier

        requirements.check("draw the notes")
        return self._of_notes(lambda: earlier.on(self._require_box(), vault, note, day))

    @staticmethod
    def _of_notes(asked: Callable[[], dict[str, Any]]) -> dict[str, Any]:
        try:
            return asked()
        except InputError as error:
            raise ServiceError("not_found", str(error), {"details": error.details}) from None

    def _notes_behind(self, box: Box) -> bool:
        """Whether the notes are drawn otherwise than this Caixa draws them, and it can draw them."""
        from caixa.obsidian import importing

        return importing.behind(box) and not requirements.missing()

    def _draw_notes(self, box: Box, progress: Callable[[Progress], None], only_behind: bool = False) -> dict[str, Any]:
        from caixa.obsidian import importing, vault

        requirements.check("draw the notes")
        many, missing = importing.redraw(box, int(settings.load(box)["workers"]), progress, only_behind)
        return {
            "pages": many,
            "warnings": [
                f"{plural(len(missing), 'note is', 'notes are')} not in the box's folder any more: {vault.names(missing)}. "
                f"Import the vault again to bring {'it' if len(missing) == 1 else 'them'} back."
            ] if missing else [],
        }  # fmt: skip

    @method("photos.faces")
    def photos_faces(self, person: int) -> dict[str, Any]:
        """The faces of a person in the photos, the largest first, to choose the one that stands for them:
        `{faces: [{file, photo, name, label}], chosen: {photo, name} or null, initials}` (files from the
        box; `photo` is the photo's lasting mark)."""
        box = self._require_box()
        with box.master(read_only=True) as master:
            name = next((p.name for p in master.people() if p.id == person), None)
        if name is None:
            raise ServiceError("not_found", f"There is no person {person}.")
        return people_in_photos.faces_of(box, name)

    @method("photos.face.choose", write=True)
    def photos_face_choose(
        self, person: int, photo: Optional[str] = None, name: Optional[str] = None, initials: bool = False
    ) -> dict[str, Any]:
        """Choose the face that stands for a person: the one that has this `name` in this `photo` (both as
        `photos.faces` gives them), their `initials`, or, with nothing given, the largest again."""
        box = self._require_box()
        given = self.photos_faces(person)["faces"]
        if photo is not None and not any(f["photo"] == photo and f["name"] == name for f in given):
            raise ServiceError("not_found", "That face is not in the photos any more. Choose another.")
        with box.master() as master:
            if photo is not None or initials:
                master.choose_face(person, None if initials else (str(photo), str(name)))
            else:
                master.unchoose_face(person)
            master.commit()
            owner_file.save(box, master)
        undo.note_people_change(box)
        return {"job": self._redraw("pages"), "pending": box.pending()}

    def _look_after_photos(self, job: str) -> dict[str, Any]:
        box = self._require_box()
        if not photos.there(box):
            raise ServiceError("not_found", "This box has no photos yet.")
        requirements.check("look after the photos", ["qfoto"])
        return self._enqueue(job, None, None, {})

    @method("photos.scan", write=True)
    def photos_scan(self) -> dict[str, Any]:
        """Bring the photo library in step with its files, as a job: after changes made in another
        program, or by hand in the folder `Photos` (D8)."""
        return self._look_after_photos("photos-scan")

    @method("photos.rebuild", write=True)
    def photos_rebuild(self) -> dict[str, Any]:
        """Read every photo again and make the photo database anew, as a job. No photo is changed."""
        return self._look_after_photos("photos-rebuild")

    @method("photos.videos")
    def photos_videos(self) -> dict[str, Any]:
        """What would move from the photo library to the home videos: how many videos, how many clips of Live Photos stay, the
        albums that have videos, and the vaults they can go into, each with how many it has already. Changes nothing."""
        from caixa.photos import videos

        try:
            return videos.look(self._require_box())
        except InputError as error:
            raise ServiceError("input", str(error), {"details": error.details}) from None

    @method("photos.videos.move", write=True)
    def photos_videos_move(self, vault: str = "") -> dict[str, Any]:
        """Move the videos of the photo library into the home videos, as a job (Istanbul/QVideo, D40 to D44). `vault`: which of
        them; left out, the one that `photos.videos` says. It cannot be undone; stopped, it goes on from there."""
        box = self._require_box()
        if not photos.there(box):
            raise ServiceError("not_found", "This box has no photos yet.")
        requirements.check("move the videos", ["qfoto", "qvideo"])
        return self._enqueue("photos-videos", None, None, {"vault": vault})

    @method("photos.maps", write=True)
    def photos_maps(self) -> dict[str, Any]:
        """Download the street maps of where the photos were taken again, as a job."""
        return self._look_after_photos("photos-maps")

    @method("browse.file")
    def browse_file(self, path: str) -> dict[str, Any]:
        result = self.resolve_box_file(path)
        mime = str(result["mime"])
        size = int(result["size"])
        if mime.startswith("text/") and size <= TEXT_LIMIT:
            result["content"] = Path(str(result["absolute"])).read_text(
                encoding="utf-8", errors="replace"
            )
        return result

    # --- The file picker and the inbox ------------------------------------------------------

    def _inside_roots(self, path: Path) -> Path:
        resolved = path.expanduser().resolve()
        if not any(resolved == root or resolved.is_relative_to(root) for root in self.roots):
            raise ServiceError("outside_roots", f"{path} is outside the folders Caixa may show.")
        return resolved

    @method("files.list")
    def files_list(self, path: Optional[str] = None, show_hidden: bool = False) -> dict[str, Any]:
        """A folder's contents for the file picker, limited to the user's own folders."""
        folder = self._inside_roots(Path(path) if path else self.roots[0])
        if not folder.is_dir():
            raise ServiceError("not_found", f"{folder} is not a folder.")
        entries = []
        for child in _listing(folder, show_hidden):
            try:
                entries.append(_entry(child, str(child)))
            except OSError:  # a file that vanished or can't be read is simply left out
                continue
        parent = folder.parent if folder not in self.roots else None
        return {
            "path": str(folder),
            "parent": str(parent) if parent is not None else None,
            "roots": [str(r) for r in self.roots],
            "entries": entries,
        }

    @method("inbox.list")
    def inbox_list(self) -> dict[str, Any]:
        """What has been dropped into the box's `Inbox/`."""
        box = self._require_box()
        inbox = box.root / "Inbox"
        if not inbox.is_dir() and not self.read_only:
            inbox = box.inbox_dir
        entries = []
        if inbox.is_dir():
            for child in _listing(inbox):
                entry = _entry(child, child.name)
                entry["absolute"] = str(child.resolve())
                entries.append(entry)
        return {"path": str(inbox), "entries": entries}

    # --- Imports ----------------------------------------------------------------------------

    #: Mail is never imported whole: it is read, cleaned and sorted first, and only the chosen
    #: conversations come in (`mail.import`, which runs the Mail collector itself).
    WHOLE_MBOX = (
        "Mail is cleaned and sorted first, so an mbox is never imported whole: open Clean mail "
        "from the Mail card (or use 'caixa mail read', 'caixa mail clean', 'caixa mail senders' "
        "and 'caixa mail import')."
    )

    def _whole(self, collector_id: str) -> None:
        if collector_id == "mail":
            raise ServiceError("input", self.WHOLE_MBOX)

    def _collector(self, collector_id: str) -> Collector:
        try:
            return self.registry.get(collector_id)
        except KeyError:
            raise ServiceError("not_found", f"No collector '{collector_id}'.") from None

    def _options(self, collector: Collector, options: Optional[dict[str, Any]]) -> dict[str, Any]:
        given = dict(options or {})
        if self.box is not None:
            # an option that is on once a setting is set (transcribe, once a speech model is
            # saved) and was not mentioned at all: the setting decides
            saved = settings.load(self.box)
            for name, spec in collector.info.options_schema["properties"].items():
                flag = spec.get("x-on-when-set")
                if flag and name not in given:
                    given[name] = saved.get(flag) not in (None, "")
        try:
            return validate(collector.info.options_schema, given)
        except OptionsError as error:
            raise ServiceError("invalid_params", str(error), {"errors": error.errors}) from None

    @method("import.ask")
    def import_ask(self, collector: str, source: str) -> dict[str, Any]:
        """What a source is and what is asked about it, for a collector whose questions depend on that; for the others,
        their options. Writes nothing."""
        box = self._require_box()
        self._whole(collector)
        found = self._collector(collector)
        if not isinstance(found, Asks):
            [schema] = [one["options_schema"] for one in self.collectors_list() if one["id"] == collector]
            return {"about": [], "options_schema": schema}
        try:
            return asdict(found.ask(Path(source).expanduser(), box))
        except InputError as error:
            raise ServiceError("input", str(error), {"details": error.details}) from None

    @method("import.preview")
    def import_preview(
        self,
        collector: str,
        source: str,
        options: Optional[dict[str, Any]] = None,
        token: Optional[str] = None,
    ) -> dict[str, Any]:
        """A dry run: what an import would bring in. Writes nothing to the box or the source.

        With a `token` (any text the caller chooses) the preview's progress is announced as
        `preview.progress` carrying that token, and `import.preview.cancel` can stop it.
        """
        box = self._require_box()
        self._whole(collector)
        found = self._collector(collector)
        checked = self._options(found, options)
        extra: dict[str, Any] = {}
        pace: Optional[_Pace] = None
        if token and "progress" in inspect.signature(found.preview).parameters:
            stop = threading.Event()
            with self._lock:
                self._previews[token] = stop
            pace = _Pace(
                lambda step: self._announce(
                    "preview.progress",
                    {
                        "token": token,
                        "stage": step.stage,
                        "current": step.current,
                        "total": step.total,
                        "message": step.message,
                    },
                )
            )
            watched = pace

            def report(step: Progress) -> None:
                if stop.is_set():
                    raise JobCancelled()
                watched(step)

            extra["progress"] = report
        try:
            return asdict(found.preview(Path(source).expanduser(), checked, box, **extra))
        except JobCancelled:
            raise ServiceError("cancelled", "The preview was cancelled.") from None
        except InputError as error:
            raise ServiceError("input", str(error), {"details": error.details}) from None
        finally:
            if pace is not None:
                pace.flush()
            if token:
                with self._lock:
                    self._previews.pop(token, None)

    @method("import.preview.cancel")
    def import_preview_cancel(self, token: str) -> dict[str, bool]:
        """Stop the preview that was started with this token (it ends with a 'cancelled' error)."""
        with self._lock:
            stop = self._previews.get(token)
        if stop is None:
            return {"cancelled": False}
        stop.set()
        return {"cancelled": True}

    @method("import.start", write=True)
    def import_start(
        self, collector: str, source: str, options: Optional[dict[str, Any]] = None
    ) -> dict[str, Any]:
        """Queue an import; it runs in the background (one at a time) and is followed as a job."""
        self._require_box()
        self._whole(collector)
        found = self._collector(collector)
        checked = self._options(found, options)
        path = Path(source).expanduser()
        if not path.exists():
            raise ServiceError("input", f"Not found: {path}")
        return self._enqueue("import", collector, str(path), checked)

    @method("import.undo.info")
    def import_undo_info(self) -> dict[str, Any]:
        """Which import can be undone now (the newest that has a snapshot), or why none can."""
        box = self._require_box()
        latest = undo.latest(box)
        if latest is None:
            return {"job": None, "reason": "There is no import to undo."}
        if latest.get("blocked"):
            return {"job": None, "reason": str(latest["blocked"]), "blocked": latest["job"]}
        return {
            "job": latest["job"],
            "collector": latest["collector"],
            "source": latest["source"],
            "taken": latest["taken"],
            "people_changes": int(latest.get("people_changes", 0)),
            "since": undo.since(box, latest),
            "reason": None,
        }

    @method("import.undo", write=True)
    def import_undo(self) -> dict[str, Any]:
        """Undo the newest import: the box goes back to how it was before it, including any
        naming of people done since. Runs as a job. The export it came from is not touched."""
        box = self._require_box()
        latest = undo.latest(box)
        if latest is None:
            raise ServiceError("conflict", "There is no import to undo.")
        if latest.get("blocked"):
            raise ServiceError("conflict", str(latest["blocked"]))
        if self._busy():
            raise ServiceError("busy", "Wait for the import that is running to finish, then undo.")
        return self._enqueue("undo", latest["collector"], latest["source"], {"job": latest["job"]})

    @method("import.again", write=True)
    def import_again(self, job: int) -> dict[str, Any]:
        """Run an earlier import again: the same source, the same options."""
        earlier = self._job(job)
        if earlier["kind"] != "import":
            raise ServiceError(
                "conflict", f"Job {job} is not an import, so it cannot be run again."
            )
        return self.import_start(earlier["collector"], earlier["source"], earlier["options"])

    @method("import.cancel", write=True)
    def import_cancel(self, job: int) -> dict[str, Any]:
        """Cancel a queued job at once, or a running one at its next step."""
        store = self._jobs()
        current = self._job(job)
        if current["status"] in FINISHED:
            raise ServiceError("conflict", f"Job {job} is already {current['status']}.")
        with self._lock:
            self._cancelled.add(job)
        if current["status"] == "queued":
            store.update(job, status="cancelled", message="Cancelled before it started.")
            self._announce("job.finished", self._job(job) | {"job": job})
            self._signal(job)
        return self._job(job)

    # --- Jobs -------------------------------------------------------------------------------

    def _jobs(self) -> JobStore:
        if self.jobs is None:
            raise ServiceError("not_found", "This box has no jobs yet.")
        return self.jobs

    def _unfinished(self) -> list[dict[str, Any]]:
        return [j for j in self._jobs().list(limit=1000) if j["status"] in ("queued", "running")]

    def _busy(self) -> bool:
        """Whether a job is changing the box, or waits to. Looking up goes on beside whatever is done with the box."""
        return any(job["kind"] not in ASIDE for job in self._unfinished())

    def _job(self, job: int) -> dict[str, Any]:
        try:
            return self._jobs().get(job)
        except KeyError:
            raise ServiceError("not_found", f"There is no job {job}.") from None

    @method("jobs.list")
    def jobs_list(self, limit: int = 50, status: Optional[str] = None) -> list[dict[str, Any]]:
        self._require_box()
        return self.jobs.list(limit=limit, status=status) if self.jobs else []

    @method("jobs.get")
    def jobs_get(self, job: int) -> dict[str, Any]:
        self._require_box()
        return self._job(job)

    @method("jobs.log")
    def jobs_log(self, job: int, max_bytes: int = 65536) -> dict[str, Any]:
        """The end of a job's log: what a collector printed, and a traceback if it failed."""
        self._require_box()
        record = self._job(job)
        path = Path(record["log"]) if record.get("log") else None
        if path is None or not path.is_file():
            return {"text": "", "size": 0, "truncated": False}
        size = path.stat().st_size
        with open(path, "rb") as handle:
            if size > max_bytes:
                handle.seek(size - max_bytes)
            data = handle.read()
        return {
            "text": data.decode("utf-8", errors="replace"),
            "size": size,
            "truncated": size > max_bytes,
        }

    def subscribe(self, listener: Listener) -> Callable[[], None]:
        """Be told about `job.progress` and `job.finished`; returns the function that stops it."""
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    def wait(self, job: int, timeout: Optional[float] = None) -> dict[str, Any]:
        """Block until a job has finished (for scripts and tests); returns its final state."""
        with self._lock:
            event = self._finished.setdefault(job, threading.Event())
        if self._job(job)["status"] in FINISHED:
            return self._job(job)
        if not event.wait(timeout):
            raise ServiceError("busy", f"Job {job} is still running.")
        return self._job(job)

    def _announce(self, name: str, payload: dict[str, Any]) -> None:
        for listener in list(self._listeners):
            try:
                listener(name, payload)
            except Exception:  # a listener's bug must never stop an import
                continue

    def _signal(self, job: int) -> None:
        with self._lock:
            self._finished.setdefault(job, threading.Event()).set()

    def _enqueue(
        self, kind: str, collector: Optional[str], source: Optional[str], options: dict[str, Any]
    ) -> dict[str, Any]:
        box = self._require_box()
        number = self._jobs().create(kind, collector, source, options)
        self._jobs().update(number, log=str(box.logs_dir / f"job-{number}.log"))
        with self._lock:
            self._finished.setdefault(number, threading.Event())
            if kind in ASIDE:
                if self._runner_aside is None:
                    self._runner_aside = self._run(self._queue_aside, "caixa-jobs-aside")
            elif self._runner is None:
                self._runner = self._run(self._queue, "caixa-jobs")
        (self._queue_aside if kind in ASIDE else self._queue).put(number)
        return self._job(number)

    def _run(self, jobs: "queue.Queue[Optional[int]]", name: str) -> threading.Thread:
        runner = threading.Thread(target=self._work, args=(jobs,), name=name, daemon=True)
        runner.start()
        return runner

    def _work(self, jobs: "queue.Queue[Optional[int]]") -> None:
        while True:
            number = jobs.get()
            if number is None:
                return
            try:
                self._run_job(number)
            except Exception:  # the runner itself must outlive any one job
                traceback.print_exc()

    def _run_job(self, number: int) -> None:
        box, store = self._require_box(), self._jobs()
        job = store.get(number)
        if job["status"] != "queued":  # cancelled while waiting
            self._signal(number)
            return
        aside = job["kind"] in ASIDE
        if aside and self._closing.is_set():  # it stays queued, and is begun when the box is opened again
            self._signal(number)
            return
        if number in self._cancelled:  # cancelled by close() before it began
            store.update(number, status="cancelled", message="Cancelled before it started.")
            self._signal(number)
            return
        store.update(number, status="running", stage="starting")
        box.logs_dir.mkdir(parents=True, exist_ok=True)

        def save(step: Progress) -> None:
            store.update(
                number,
                stage=step.stage,
                current=step.current,
                total=step.total,
                message=step.message,
            )
            self._announce(
                "job.progress",
                {
                    "job": number,
                    "stage": step.stage,
                    "current": step.current,
                    "total": step.total,
                    "message": step.message,
                },
            )

        pace = _Pace(save)
        terminal = _Terminal(number, 60.0 if aside else 5.0)  # (looking up can take hours)

        def progress(step: Progress) -> None:
            if number in self._cancelled:
                raise JobCancelled()
            terminal(step)
            pace(step)

        outcome: dict[str, Any]
        kind = session_kind(job)
        with open(job["log"], "a", encoding="utf-8", buffering=1) as log:
            # What is printed goes into the log. That holds for the whole program, so not for a job beside another.
            with contextlib.nullcontext() if aside else _printed_to(log):
                try:
                    with (
                        session_log.opened(box, number, kind) if kind else contextlib.nullcontext()
                    ) as told:
                        result = self._execute(box, job, progress)
                    if isinstance(told, session_log.SessionLog):
                        result["session_log"] = told.path.relative_to(box.root).as_posix()
                    outcome = {"status": "done", "result": result, "error": None}
                except JobCancelled:
                    outcome = {"status": "cancelled", "message": "Cancelled.", "error": None}
                except Interrupted:
                    outcome = {"status": "interrupted", "error": "Caixa was closed before this was finished."}
                except (InputError, ServiceError) as error:
                    outcome = {"status": "failed", "error": str(error)}
                except Exception as error:
                    traceback.print_exc(file=log)
                    outcome = {"status": "failed", "error": f"{type(error).__name__}: {error}"}
        if outcome["status"] == "done":
            pace.flush()  # the last step that was held back, before the job is marked done
        store.update(number, **outcome)
        self._announce("job.finished", self._job(number) | {"job": number})
        self._signal(number)

    def _execute(
        self, box: Box, job: dict[str, Any], progress: Callable[[Progress], None]
    ) -> dict[str, Any]:
        if job["kind"] in ("import", "mail-import", "undo"):
            # these draw every page: the changes waiting when they began are drawn with them
            waiting = box.pending()
            with self._vaults_to_itself(job, progress):
                result = self._execute_job(box, job, progress)
            box.take_pending(waiting)
        else:
            with self._vaults_to_itself(job, progress):
                result = self._execute_job(box, job, progress)
        if not job["kind"].startswith(("photos-", "audio-", "video-")):  # (those saw to it, and these have nothing of it)
            self._media_follow(box)
        return result

    def _media_follow(self, box: Box) -> None:
        """The photos and the home videos show who is who in the box, and the notes lead to them."""
        people_in_photos.follow(box)
        people_in_videos.follow(box)
        people_in_notes.follow(box)

    @contextlib.contextmanager
    def _vaults_to_itself(
        self, job: dict[str, Any], progress: Callable[[Progress], None]
    ) -> Iterator[None]:
        """What brings audio in, takes it out or reads it anew has the vaults of it to itself, and so it is with videos:
        looking up writes texts and pictures into them. It stops for that long, and then goes on."""
        name = next(
            (name for name, kind in KINDS.items() if job["collector"] == name or job["kind"] in vaults.jobs(kind)),
            "video" if job["kind"] == "photos-videos" else None,
        )
        if name is None:
            yield
            return
        alone = self._alone[name]
        alone.set()
        try:
            while not self._asking[name].acquire(timeout=0.2):
                progress(Progress("starting", message=f"Looking up {KINDS[name].asked_about} stops meanwhile"))
            try:
                yield
            finally:
                self._asking[name].release()
        finally:
            alone.clear()

    def _look_up_next(self, kind: str, vault: str) -> dict[str, Any]:
        """Look up who is new in a vault, beside the other jobs. One that is on it, or is to be, sees to it."""
        for job in self._unfinished():
            if job["kind"] == kind and job["options"]["vault"] == vault:
                with self._lock:
                    if job["status"] == "queued" or self._asked_about == (kind, vault):
                        return job
        return self._enqueue(kind, None, None, {"vault": vault})

    def _go_on_looking_up(self) -> None:
        """What was not finished when Caixa was closed goes on."""
        seen: set[tuple[str, str]] = set()
        for job in self._jobs().list(limit=1000):  # (the newest first)
            asked = job["kind"], job["options"].get("vault")
            if job["kind"] not in ASIDE or asked in seen:
                continue
            seen.add(asked)
            there = KINDS[job["kind"].partition("-")[0]].root(self._require_box())
            if job["status"] == "interrupted" and (there / asked[1]).is_dir():
                self._look_up_next(*asked)

    def _look_up(
        self, box: Box, job: dict[str, Any], progress: Callable[[Progress], None]
    ) -> dict[str, Any]:
        number, vault = job["id"], job["options"]["vault"]
        name = job["kind"].partition("-")[0]
        kind, alone, asked = KINDS[name], self._alone[name], list[Any]()

        def stop() -> bool:
            return number in self._cancelled or self._closing.is_set()

        with self._lock:
            self._asked_about = job["kind"], vault
        try:
            while not stop():
                if alone.is_set():
                    progress(vaults.asking(kind, f"Waits for another job with the {kind.things}"))
                    time.sleep(0.2)
                    continue
                with self._asking[name]:
                    said = vaults.look_up(kind, box, vault, progress, lambda: stop() or alone.is_set())
                    if said is None:  # (its import was undone meanwhile)
                        raise JobCancelled()
                    asked.append(said)
                    if not said.stopped:
                        with self._lock:
                            self._asked_about = None
                        return vaults.answered(kind, asked)
        finally:
            with self._lock:
                self._asked_about = None
        raise JobCancelled() if number in self._cancelled else Interrupted()

    def _execute_job(
        self, box: Box, job: dict[str, Any], progress: Callable[[Progress], None]
    ) -> dict[str, Any]:
        if job["kind"] == "undo":
            return self._undo(box, int(job["options"]["job"]), progress)
        if job["kind"] == "mail-read":
            return self._mail_read(box, job, progress)
        if job["kind"] == "mail-clean":
            return self._mail_clean_write(box, job, progress)
        if job["kind"] == "mail-reduce":
            return self._mail_reduce(box, job, progress)
        if job["kind"] == "mail-summarize":
            return self._mail_summarize(box, progress)
        if job["kind"] == "library-scan":
            from caixa.library.scan import scan as scan_library

            return scan_library(box, Path(job["source"]), progress)
        if job["kind"] == "library-handoff":
            return self._library_handoff(box, job, progress)
        if job["kind"] == "library-look":
            from caixa.library.analyze import look as look_library

            return look_library(
                box, Path(job["source"]), progress,
                limits=Limits(job["options"].get("max_minutes"), job["options"].get("max_documents")),
                redo=bool(job["options"].get("redo")), model=job["options"].get("model", True) is not False,
                ocr=job["options"].get("ocr", True) is not False,
            )  # fmt: skip
        if job["kind"] == "library-analyze":
            from caixa.library.analyze import analyze as analyze_library

            return analyze_library(
                box, Path(job["source"]), progress,
                limits=Limits(job["options"].get("max_minutes"), job["options"].get("max_documents")),
                redo=bool(job["options"].get("redo")), model=job["options"].get("model", True) is not False,
                ocr=job["options"].get("ocr", True) is not False,
            )  # fmt: skip
        if job["kind"] == "documents-summaries-try":
            from caixa.documents.trials import run_trial

            options = job.get("options") or {}
            return run_trial(
                box, options["item_ids"], options.get("provider"), options.get("model"), progress,
                Limits(options.get("max_minutes"), options.get("max_documents")),
            )  # fmt: skip
        if job["kind"] == "library-rename":
            from caixa.library.rename import rename as rename_library

            ids = job["options"].get("file_ids")
            return rename_library(box, None if ids is None else [int(i) for i in ids], progress)
        if job["kind"] == "documents-embed":
            from caixa.documents.embeddings import embed_documents

            options = job.get("options") or {}
            ids = options.get("item_ids") or None
            if options.get("identities") is not None:  # the identities chosen: only their documents that wait
                from caixa.documents import maintenance

                ids = maintenance.item_ids(box, "embed", options["identities"], ids)
                if not ids:
                    return {"embedded": 0, "failed": 0, "documents": []}
            return embed_documents(box, ids, progress=progress)
        if job["kind"] == "documents-enrich":
            from caixa.documents.enrich import enrich_documents

            options = job.get("options") or {}
            ids = options.get("item_ids") or None
            if options.get("filter") and not ids:
                ids = _filtered(box, "reading", options["filter"], bool(options.get("advisory")))
            undo.begin(box, job["id"], "pdf", "enrich")
            try:
                if options.get("filter") and not ids:  # (a filter that names nothing reads nothing)
                    read = {"enriched": 0, "needs_review": 0, "failed": 0, "waiting": 0, "moved": [],
                            "done": 0, "remaining": 0, "stopped_by": "finished"}  # fmt: skip
                else:
                    read = enrich_documents(
                        box,
                        item_ids=ids,
                        every=bool(options.get("all")) and not options.get("filter"),
                        progress=progress,
                        limits=Limits(options.get("max_minutes"), options.get("max_documents")),
                        advisory=bool(options.get("advisory")),
                    )
            finally:
                undo.finish(box, job["id"])
            undo.note_moves(box, read.pop("moved", []))  # the files filed by their new names
            from caixa.documents.pages import draw_documents

            read["pages"] = len(draw_documents(box).written)
            return read
        if job["kind"] == "documents-reprocess":
            from caixa.documents.reprocess import reprocess

            options = job.get("options") or {}
            ids = options.get("item_ids") or None
            named = options.get("identities")
            if named is not None:  # the identities chosen: only their documents that wait for OCR
                from caixa.documents import maintenance

                ids = maintenance.item_ids(box, "text", named, ids)
            elif options.get("filter") and not ids:
                ids = _filtered(box, "text", options["filter"])
            undo.begin(box, job["id"], "pdf", "reprocess")
            try:
                done = reprocess(
                    box,
                    item_ids=ids if ids is not None and (ids or options.get("filter") or named is not None) else None,
                    failed_only=bool(options.get("failed")) and not options.get("filter") and named is None,
                    languages=options.get("languages") or None,
                    progress=progress,
                    keep=lambda relative: undo.keep_file(box, job["id"], relative),
                    limits=Limits(options.get("max_minutes"), options.get("max_documents")),
                )
            finally:
                undo.finish(box, job["id"])
            from caixa.documents.pages import draw_documents

            done["pages"] = len(draw_documents(box).written)
            return done
        if job["kind"] in ("photos-scan", "photos-rebuild", "photos-maps"):
            from caixa.photos import upkeep

            found = upkeep.run(box, job["kind"], progress)
            if job["kind"] != "photos-maps":
                self._index_follows_photos(box, progress)
            return found
        if job["kind"] == "obsidian-draw":
            return self._draw_notes(box, progress, bool(job["options"].get("only_behind")))
        if job["kind"] == "photos-videos":
            from caixa.photos import videos

            try:
                return videos.run(box, job["options"]["vault"], progress)
            finally:  # (stopped, too: no page leads to a video that is not there any more)
                self._index_follows_photos(box, lambda step: None)
                people_in_videos.follow(box, patient=True)
        if job["kind"] in ASIDE:
            return self._look_up(box, job, progress)
        for name, kind in KINDS.items():
            if job["kind"] in vaults.jobs(kind):
                kept = vaults.run(kind, box, job["kind"], job["options"]["vault"], progress)
                self._index_follows_vaults(box, progress, people=name == "video")
                return kept
        if job["kind"] == "mail-import":
            imported = self._mail_import(box, job, progress)
            undo.note_moves(box, imported.pop("moved", []))
            return imported
        if job["kind"] == "refresh":
            options = job.get("options") or {}
            moving = int(options.get("layout") or 0)
            if moving:
                progress(Progress("preparing", message="Moving files into Attachments folders"))
            waiting = box.pending()  # what this drawing covers (changes made meanwhile wait on)
            scope = str(options.get("scope") or "pages")
            result = self._refresh_all(box, progress, scope)
            if self._notes_behind(box):
                self._draw_notes(box, progress, only_behind=True)
            if scope == "pages" or waiting["scope"] in (None, "index"):
                box.take_pending(waiting)
            if moving:
                box.mark_layout(moving)
        else:
            collector = self._collector(job["collector"])
            undo.begin(box, job["id"], job["collector"], job["source"])
            deletes = bool(job["options"].get(DELETES_ORIGINALS.get(job["collector"], "")))
            if deletes:  # said first: stopped half-way, some may be only in the box already
                undo.forbid(
                    box, job["id"],
                    "This import was to delete each original once it was in the box, and did not reach "
                    "its end, so the box may hold the only copy of some. Undoing it would take them out.",
                )
            try:
                result = asdict(collector.run(box, Path(job["source"]), job["options"], progress))
            finally:
                undo.finish(box, job["id"])  # however it ended, it can now be undone
            waits = int(result.pop("waiting"))
            if result.get("originals_removed"):
                again = " To start again, use Remove the PDFs in Settings." if job["collector"] == "pdf" else ""
                undo.forbid(
                    box, job["id"],
                    f"This import deleted {result['originals_removed']} original files once they "
                    "were in the box, so the box holds the only copy of them. Undoing it would "
                    f"take them out.{again}",
                )
            elif deletes:
                undo.allow(box, job["id"])
            if job["collector"] == "pdf" and job["options"].get("organized_only"):
                self._library_follows_import(box, Path(job["source"]), result, progress)
                result["pending"] = self._offer_pages(box, bool(result.get("inserted")))
            try:
                if job["collector"] in SOCIAL_COLLECTORS:
                    self._index_follows_social(box, progress)
                if job["collector"] == "photos":
                    if result.get("videos"):  # (it sent some to the home videos)
                        people_in_photos.take(box)
                        people_in_videos.follow(box, patient=True)
                    self._index_follows_photos(box, progress)
                    if result.get("videos"):
                        people_in_videos.follow(box, patient=True)  # (their pages are there now, to be led to)
                        result["warnings"] = [*result.get("warnings", []), *people_in_videos.waiting(box)]
                if job["collector"] in KINDS:
                    self._index_follows_vaults(box, progress, people=job["collector"] == "video")
                if job["collector"] == "video" and result.get("inserted"):
                    result["warnings"] = [*result.get("warnings", []), *people_in_videos.waiting(box)]
                if job["collector"] == "obsidian":
                    self._index_follows_notes(box, progress, waits)
                self._index_follows_documents(box, progress)
            except Cancelled:
                raise
            except Exception as error:  # the import is done and kept; only the index waits
                traceback.print_exc()
                result.setdefault("warnings", []).append(
                    f"The index was not redrawn ({type(error).__name__}: {error}); "
                    "Update the pages draws it."
                )
            if vault := result.pop("look_up", None):
                result["look_up_job"] = self._look_up_next(f"{job['collector']}-lookup", vault)["id"]
        undo.note_moves(box, result.pop("moved", []))
        return result

    def _library_handoff(self, box: Box, job: dict[str, Any], progress: Callable[[Progress], None]) -> dict[str, Any]:
        """The hand-off: the ticked proposals are accepted (or edited to the names typed), those files are renamed
        in their folder, and then the folder's ready files go through the organized import, which deletes each
        original once it is filed and scans the folder again (`library` in the result says what is left)."""
        from caixa.library.rename import decide, rename

        options = job.get("options") or {}
        ticked = [int(i) for i in options.get("file_ids") or []]
        names = {int(k): str(v) for k, v in (options.get("names") or {}).items()}
        edited = 0
        refused: list[dict[str, Any]] = []
        for file_id in ticked:
            said = decide(box, [file_id], "edited", names[file_id]) if file_id in names else decide(box, [file_id], "accepted")
            edited += said["changed"] if file_id in names else 0
            refused += [{"file_id": r["file_id"], "name": None, "why": r["why"]} for r in said["refused"]]
        renamed = rename(box, [i for i in ticked if i not in {r["file_id"] for r in refused}], progress) if ticked else {"renamed": 0, "renames": [], "refused": []}
        imported = self._execute_job(
            box,
            {"id": job["id"], "kind": "import", "collector": "pdf", "source": job["source"],
             "options": self._options(self._collector("pdf"), {"organized_only": True})},
            progress,
        )  # fmt: skip
        return {**imported, "renamed": renamed["renamed"], "edited": edited, "renames": renamed["renames"], "refused": refused + renamed["refused"]}

    def _offer_pages(self, box: Box, imported: bool) -> dict[str, Any]:
        """After an organized import in Caixa's window: the index and the PDF page link to people (the authors it found)
        who have no page until the pages are drawn, so one change waits, as any change to people does, and the window is
        told (`pages.pending`) to offer **Update the pages**. A box with no people pages has nothing to update. Returns
        what is waiting."""
        from caixa.documents.view import chattrs_index

        if imported and self.batch_pages and self._people_aware() and chattrs_index(box):
            waiting = box.add_pending("pages")
            self._announce("pages.pending", waiting)
            return waiting
        return box.pending()

    @staticmethod
    def _library_follows_import(box: Box, source: Path, result: dict[str, Any], progress: Callable[[Progress], None]) -> None:
        """After an organized import of a folder the library workbench has scanned, scan it again, so the
        sidecar says what is left now that the files that were filed are gone from it (`result["library"]`)."""
        from caixa.library.scan import LibraryError, scan
        from caixa.library.store import Library

        if not Library.exists(box):
            return
        here = str(source.expanduser().resolve())
        with Library.open(box, read_only=True) as library:
            known = any(f["path"] == here for f in library.folders())
        if not known:
            return
        try:
            again = scan(box, source, progress)
        except (LibraryError, OSError) as error:  # (the import is done and kept; only the count waits)
            result.setdefault("warnings", []).append(f"The library was not scanned again ({error}).")
            return
        result["library"] = {"folder": again["folder"], "ready": again["ready"], "leftover": again["leftover"]}

    def _index_follows_social(self, box: Box, progress: Callable[[Progress], None]) -> None:
        """After a Facebook or Instagram import, Chattr's index (and the left bar the document pages
        carry) is drawn again alone, so its Social section shows what was imported."""
        from caixa.documents.view import chattrs_index
        from caixa.social.people import person_links

        if not chattrs_index(box):
            return
        if person_links(box):  # someone is tagged: their pages list the posts (Social, D17)
            if self.batch_pages:  # (in Caixa's window, the pages wait for Update the pages)
                self._announce("pages.pending", box.add_pending("pages"))
                scope = "index"
            else:
                scope = "pages"
        else:
            scope = "index"
        for aware in self._people_aware():
            aware.refresh(box, progress, scope)

    def _index_follows_photos(self, box: Box, progress: Callable[[Progress], None]) -> None:
        """After an import of photos: whoever is in them is an identity, with a page that shows them, the
        box's index says how many photos there are, and the gallery leads back to all of these."""
        people_in_photos.take(box)
        photos.when_free(people_in_photos.write, box)
        waiting = box.pending()  # (changes to people that wait to be drawn are drawn with them)
        for aware in self._people_aware():
            aware.refresh(box, progress, "pages")
        box.take_pending(waiting)
        photos.when_free(people_in_photos.write, box)  # (their pages are there now, to be led to)

    def _index_follows_vaults(self, box: Box, progress: Callable[[Progress], None], people: bool = False) -> None:
        """After an import of audio or video, the box's index leads to each vault and says what is in it, and artists who are
        in both lead from one to the other. No identity comes of an artist, so no other page changes; but whoever is in home
        videos is an identity, as one in photos is, and those have a page that shows them (`people`: there are other videos)."""
        artists.meet(box)
        waiting = box.pending()  # (changes to people that wait to be drawn are drawn with them)
        changed = people_in_videos.follow(box, patient=True) or people and bool(people_in_videos.whose(box))
        for aware in self._people_aware():
            aware.refresh(box, progress, "pages" if changed else "index")
        if changed:
            box.take_pending(waiting)
            people_in_videos.follow(box, patient=True)  # (their pages are there now, to be led to)

    def _index_follows_notes(self, box: Box, progress: Callable[[Progress], None], waits: int) -> None:
        """After an import of notes, the box's index leads to each vault, says how many notes it has, and finds them. The pages of
        identities are drawn when the notes about one are others than before (`waits`), or other changes to people wait."""
        scope = "pages" if box.pending()["scope"] == "pages" else "index"
        for aware in self._people_aware():
            aware.refresh(box, progress, scope)
        box.take_pending({"changes": waits})  # (those that waited before it began are taken when it has ended)

    def _index_follows_documents(self, box: Box, progress: Callable[[Progress], None]) -> None:
        """After an import, today's index shows how many PDFs the box holds: Chattr's index is
        redrawn alone when its count is out of date. (A box with no messages keeps its small index
        current as the document pages are drawn.)"""
        from caixa.documents.view import chattrs_index, pdf_count, shown_count

        if not chattrs_index(box):
            return
        shown = shown_count((box.root / "index.html").read_text(encoding="utf-8")) or 0
        if shown == pdf_count(box):
            return
        for aware in self._people_aware():
            aware.refresh(box, progress, "index")

    def _undo(self, box: Box, target: int, progress: Callable[[Progress], None]) -> dict[str, Any]:
        """Put the box back as it was before import `target`, then redraw the pages."""
        progress(Progress("undoing", message="Putting the box back as it was"))
        done = undo.restore(
            box, target, lambda current, total, _: progress(Progress("undoing", current, total))
        )
        undone = self._jobs().get(target)["collector"]
        if undone in KINDS:
            artists.meet(box)
        people_in_videos.follow(box, patient=True)
        if undone == "obsidian":
            self._draw_notes(box, progress)
        with box.master() as master:
            (last,) = master.connection.execute(
                "SELECT COALESCE(MAX(id), 0) FROM imports"
            ).fetchone()
        result = self._refresh_all(box, progress)
        result.pop("moved", None)
        with box.master() as master:
            # Redrawing the pages records itself as an import that changed nothing; that record
            # is not part of how the box was, so it goes.
            master.connection.execute(
                "DELETE FROM imports WHERE id > ? AND inserted = 0 AND updated = 0", (last,)
            )
            master.commit()
        store = self._jobs()
        before = store.get(target)
        store.update(target, result={**(before["result"] or {}), "undone": True})
        return {**result, **done, "undone_job": target, "inserted": 0, "updated": 0}

    def _refresh_all(
        self, box: Box, progress: Callable[[Progress], None], scope: str = "pages"
    ) -> dict[str, Any]:
        """Redraw pages for every working folder that can (once each); the last result is kept."""
        result: dict[str, Any] = {}
        for aware in self._people_aware():
            result = asdict(aware.refresh(box, progress, scope))
        if scope == "pages":  # the documents' pages are drawn with the rest
            from caixa.documents.pages import draw_documents, small_index

            drawn = draw_documents(box)
            small_index(box)
            result["pages"] = int(result.get("pages") or 0) + len(drawn.written)
        return result

    # --- Mail -------------------------------------------------------------------------------

    @method("mail.read", write=True)
    def mail_read(
        self, source: str, account: Optional[str] = None, workers: Optional[int] = None
    ) -> dict[str, Any]:
        """Read an mbox (a file, a zip holding mboxes, or a folder) into the box's mail index, as
        a job. Nothing is imported. The account is needed unless the index already knows it."""
        box = self._require_box()
        path = Path(source).expanduser()
        if not path.exists():
            raise ServiceError("input", f"Not found: {path}")
        try:
            given = mail_index.check_account(account) if account is not None else None
        except mail_index.MailError as error:
            raise ServiceError("invalid_params", str(error)) from None
        if given is None:
            with mail_index.MailIndex.for_box(box, read_only=True) as index:
                if index.known_account(path) is None:
                    raise ServiceError(
                        "invalid_params", "An account name is needed (for example Gmail or Work)."
                    )
        options: dict[str, Any] = {"account": given}
        if workers is not None:
            options["workers"] = int(workers)
        return self._enqueue("mail-read", None, str(path), options)

    @method("mail.sources")
    def mail_sources(self) -> dict[str, Any]:
        """Every mbox read into the box's mail index."""
        box = self._require_box()
        with mail_index.MailIndex.for_box(box, read_only=True) as index:
            return {"sources": index.sources()}

    def _mail_people(self, box: Box) -> tuple[set[str], set[str], set[str]]:
        """(the owner's addresses, the box's people's addresses, their names) from the master."""
        with box.master(read_only=True) as master:
            people = {p.id: p for p in master.people()}
            owner_addresses, addresses = set(), set()
            for alias in master.aliases():
                if alias.kind != "email" or alias.person_id not in people:
                    continue
                if people[alias.person_id].is_owner:
                    owner_addresses.add(alias.normalized)
                else:
                    addresses.add(alias.normalized)
            names = {p.name for p in people.values() if not p.is_owner}
        return owner_addresses, addresses, names

    def _mail_source(self, index: mail_index.MailIndex, source: int) -> dict[str, Any]:
        row = index.connection.execute(
            "SELECT id, path, member, kind, account, mails, size FROM sources "
            "WHERE id = ? AND status = 'read'",
            (source,),
        ).fetchone()
        if row is None:
            raise ServiceError("not_found", "That mbox has not been read into the box's index.")
        return dict(zip(("id", "path", "member", "kind", "account", "mails", "size"), row))

    @staticmethod
    def _mail_folder(index: mail_index.MailIndex, source: int) -> str:
        """The folder an mbox's mail was exported from: the original mbox's name (for a Cleaned
        or Reduced copy, the one it came from), as Apple Mail and Thunderbird export one file per
        folder: a zip member's, an Apple Mail `<name>.mbox` folder's, or the file's name."""
        row = index.connection.execute(
            "SELECT path, member, parent_id FROM sources WHERE id = ?", (source,)
        ).fetchone()
        seen = {source}
        while row and row[2] and int(row[2]) not in seen:
            seen.add(int(row[2]))
            row = index.connection.execute(
                "SELECT path, member, parent_id FROM sources WHERE id = ?", (int(row[2]),)
            ).fetchone()
        if not row:
            return ""
        name = Path(str(row[1] or row[0]))
        if name.name == "mbox" and name.parent.name:  # Apple Mail: <name>.mbox/mbox
            name = name.parent
        stem = name.name[: -len(".mbox")] if name.name.lower().endswith(".mbox") else name.stem
        stem = re.sub(r"^\(\d{4}-\d{2}-\d{2}\)\s*", "", stem)
        return re.sub(r"\s*\[(Cleaned|Reduced)\]$", "", stem).strip()

    def _mail_owner(self, box: Box, index: mail_index.MailIndex, source: int) -> set[str]:
        """The owner's addresses for this mbox: the ones confirmed for its account (with the
        master's), else the master's and those the owner's Sent mail came from."""
        account = str(self._mail_source(index, source)["account"] or "")
        owner_addresses = self._mail_people(box)[0]
        confirmed = owner_file.mail_owner(box, account)
        if confirmed:
            return owner_addresses | set(confirmed)
        return owner_addresses | mail_clean.owner_addresses_from_sent(index)

    def _classify(self, box: Box, index: mail_index.MailIndex, source: int) -> None:
        self._mail_source(index, source)
        _, addresses, names = self._mail_people(box)
        owner_addresses = self._mail_owner(box, index, source)
        mail_clean.classify(
            index, source, owner_addresses, addresses, names, set(owner_file.mail_kept(box))
        )

    @method("mail.clean", write=True)
    def mail_clean(self, source: int) -> dict[str, Any]:
        """What cleaning this mbox would leave out, by group and sender (and the receipts it keeps),
        with the totals; the senders the owner kept, as far as this mbox has mail from them."""
        box = self._require_box()
        with mail_index.MailIndex.for_box(box) as index:
            self._classify(box, index, int(source))
            return self._clean_reply(box, index, int(source))

    def _clean_reply(self, box: Box, index: mail_index.MailIndex, source: int) -> dict[str, Any]:
        db = index.connection
        found = mail_clean.groups(index, source)
        info = self._mail_source(index, source)
        junk = [g for g in found if g.key != "receipts"]
        left_mails = sum(g.mails for g in junk)
        left_senders = len({r.address for g in junk for r in g.rows})
        everyone = db.execute(
            "SELECT COUNT(*) FROM senders WHERE source_id = ?", (source,)
        ).fetchone()[0]
        kept = set(owner_file.mail_kept(box))
        kept_senders = [
            {"address": a, "name": (json.loads(n) or [a])[0], "mails": m, "size": s}
            for a, n, m, s in db.execute(
                "SELECT address, names, mails, size FROM senders WHERE source_id = ? "
                "ORDER BY mails DESC, address",
                (source,),
            )
            if a in kept
        ]
        return {
            "source": info,
            "groups": [asdict(g) for g in found],
            "left_out": {
                "mails": left_mails,
                "size": sum(g.size for g in junk),
                "senders": left_senders,
            },
            "kept": {"mails": int(info["mails"]) - left_mails, "senders": everyone - left_senders},
            "kept_senders": kept_senders,
        }

    def _mail_imported(
        self, box: Box, index: mail_index.MailIndex, source: int, owner_addresses: set[str]
    ) -> set[str]:
        """The senders (and the owner's correspondents) all of whose mail in this mbox is in the
        box already: a sender with mail not yet imported stays to be imported."""
        with box.master(read_only=True) as master:
            in_box = {
                str(r[0])
                for r in master.connection.execute(
                    "SELECT message_id FROM mail WHERE message_id IS NOT NULL"
                )
            }
        if not in_box:
            return set()
        waiting: dict[str, int] = {}
        for sender, message_id, recipients in index.connection.execute(
            "SELECT sender_address, message_id, recipients FROM mails WHERE source_id = ?",
            (source,),
        ):
            missing = int(message_id not in in_box)
            people = [sender] if sender not in owner_addresses else []
            if sender in owner_addresses:
                people += [a for _, _, a in json.loads(recipients)]
            for address in people:
                if address:
                    waiting[address] = waiting.get(address, 0) + missing
        return {address for address, left in waiting.items() if left == 0}

    def _mail_choice(
        self, box: Box, index: mail_index.MailIndex, source: int
    ) -> tuple[set[str], set[str], set[str], mail_senders.Selection]:
        """(the chosen senders, the owner's addresses, the box's people's addresses, what the
        chosen bring) for an mbox, as Sort mail shows them."""
        reply = self._senders_reply(box, index, source)
        chosen = {
            r["address"] for c in reply["categories"] if c["key"] == "to_import" for r in c["rows"]
        }
        owner_addresses = self._mail_owner(box, index, source)
        _, addresses, _ = self._mail_people(box)
        return (
            chosen,
            owner_addresses,
            addresses,
            mail_senders.selection(index, source, chosen, owner_addresses, addresses),
        )

    def _mail_taken(self, box: Box, index: mail_index.MailIndex, source: int) -> set[int]:
        """The positions of an mbox's mails that are in the box: an import took them (and the box
        still has them), or their Message-ID is among the box's mail."""
        with box.master(read_only=True) as master:
            in_box = {
                str(r[0])
                for r in master.connection.execute(
                    "SELECT message_id FROM mail WHERE message_id IS NOT NULL"
                )
            }
        recorded = {
            int(r[0])
            for r in index.connection.execute(
                "SELECT position FROM imported WHERE source_id = ?", (source,)
            )
        }
        return {
            int(position)
            for position, message_id in index.connection.execute(
                "SELECT position, message_id FROM mails WHERE source_id = ?", (source,)
            )
            if message_id in in_box or (message_id is None and position in recorded)
        }

    @method("mail.reduce", write=True)
    def mail_reduce(self, source: int) -> dict[str, Any]:
        """Write the Reduced mbox (every mail not in the box, ignored senders' included) beside its
        source, as a job."""
        box = self._require_box()
        with mail_index.MailIndex.for_box(box, read_only=True) as index:
            info = self._mail_source(index, int(source))
        return self._enqueue("mail-reduce", None, str(info["path"]), {"source": int(source)})

    def _mail_reduce(
        self, box: Box, job: dict[str, Any], progress: Callable[[Progress], None]
    ) -> dict[str, Any]:
        source = int(job["options"]["source"])
        workers = int(settings.load(box)["workers"])
        try:
            with mail_index.MailIndex.for_box(box) as index:
                taken = self._mail_taken(box, index, source)
                rows = index.connection.execute(
                    "SELECT position, length FROM mails WHERE source_id = ?", (source,)
                ).fetchall()
                keep = [int(p) for p, _ in rows if int(p) not in taken]
                written = mail_write.write_mbox(
                    index, source, keep, "Reduced", workers=workers, progress=progress
                )
        except mail_index.MailError as error:
            raise ServiceError("input", str(error)) from None
        total = sum(int(n) for _, n in rows)
        return {
            "path": str(written.path),
            "source_id": written.source_id,
            "mails": written.mails,
            "size": written.size,
            "left_out": len(rows) - written.mails,
            "left_out_size": total - written.size,
        }

    @method("mail.import.preview")
    def mail_import_preview(self, source: int) -> dict[str, Any]:
        """What importing an mbox's chosen senders would bring: senders, conversations, mails, the
        files they carry, and their size."""
        box = self._require_box()
        with mail_index.MailIndex.for_box(box, read_only=True) as index:
            chosen, _, _, picked = self._mail_choice(box, index, int(source))
            positions = [p for mails in picked.threads.values() for p in mails]
            files = 0
            for start in range(0, len(positions), 500):
                chunk = positions[start : start + 500]
                marks = ", ".join("?" for _ in chunk)
                files += int(
                    index.connection.execute(
                        f"SELECT COALESCE(SUM(attachments), 0) FROM mails WHERE source_id = ? "
                        f"AND position IN ({marks})",
                        (int(source), *chunk),
                    ).fetchone()[0]
                )
        return {
            "senders": len(chosen),
            "conversations": len(picked.threads),
            "mails": picked.mails,
            "files": files,
            "size": picked.size,
        }

    @method("mail.import", write=True)
    def mail_import(
        self, source: int, translate: Optional[bool] = None, summarize: Optional[bool] = None
    ) -> dict[str, Any]:
        """Import the conversations an mbox's chosen senders bring, as a job (it can be undone).
        `translate` and `summarize` choose for this job; left out, the box's settings decide."""
        box = self._require_box()
        saved = settings.load(box)
        with mail_index.MailIndex.for_box(box, read_only=True) as index:
            info = self._mail_source(index, int(source))
            picked = self._mail_choice(box, index, int(source))[3]
        if not picked.mails:
            raise ServiceError("input", "Nothing is chosen to import from this mbox.")
        options = {
            "source": int(source),
            "translate": bool(saved.get("translation.enabled")) if translate is None else translate,
            "summarize": bool(saved.get("summaries.enabled")) if summarize is None else summarize,
        }
        return self._enqueue("mail-import", "mail", str(info["path"]), options)

    def _mail_import(
        self, box: Box, job: dict[str, Any], progress: Callable[[Progress], None]
    ) -> dict[str, Any]:
        source = int(job["options"]["source"])
        workers = int(settings.load(box)["workers"])
        progress(Progress("preparing", message="Taking the chosen conversations out of the mbox"))
        target = box.work_dir("mail") / f"import-{job['id']}.mbox"
        with mail_index.MailIndex.for_box(box, read_only=True) as index:
            account = str(self._mail_source(index, source)["account"] or "")
            folder = self._mail_folder(index, source)
            chosen, _, _, picked = self._mail_choice(box, index, source)
            positions = sorted(p for mails in picked.threads.values() for p in mails)
            seen: set[str] = set()
            for start in range(0, len(positions), 500):
                batch = positions[start : start + 500]
                marks = ", ".join("?" for _ in batch)
                seen.update(
                    str(r[0])
                    for r in index.connection.execute(
                        f"SELECT message_id FROM mails WHERE source_id = ? AND position IN ({marks}) "
                        "AND message_id IS NOT NULL",
                        (source, *batch),
                    )
                )
            mail_write.extract(index, source, positions, target)
        collector = self._collector("mail")
        publish_fn = getattr(collector, "publish_box", None)
        want_summaries = (
            bool(job["options"].get("summarize", True))
            and summaries.ready({**settings.load(box), "summaries.enabled": True})
            and callable(publish_fn)
        )
        undo.begin(box, job["id"], "mail", job["source"])
        try:
            result = asdict(
                collector.run(
                    box,
                    target,
                    {
                        "account": account,
                        "workers": workers,
                        "folder": folder,
                        "translate": job["options"].get("translate", True),
                        **({"publish": False} if want_summaries else {}),
                    },
                    progress,
                )
            )
            with box.master() as master:
                recorded = mail_records.record_mail(
                    master, mail_records.chattr_database(box), account, seen
                )
        except BaseException:
            undo.finish(box, job["id"])
            target.unlink(missing_ok=True)
            raise
        target.unlink(missing_ok=True)
        with mail_index.MailIndex.for_box(box) as index:  # what this import took, for Reduce
            index.connection.executemany(
                "INSERT OR IGNORE INTO imported (source_id, position, job) VALUES (?, ?, ?)",
                [(source, p, int(job["id"])) for p in positions],
            )
        warnings = list(result.get("warnings") or [])
        if want_summaries and callable(publish_fn):
            try:
                result["summaries"] = self._summarize(
                    box, progress, warnings, after_import=True, wanted=True, refresh=False
                )
            finally:
                try:
                    published = publish_fn(box, progress)
                    result["pages"] = published.pages
                    result["moved"] = list(published.moved)
                    warnings = [*warnings, *published.warnings]
                finally:
                    undo.finish(box, job["id"])
        else:
            undo.finish(box, job["id"])
            result["summaries"] = self._summarize(
                box,
                progress,
                warnings,
                after_import=True,
                wanted=job["options"].get("summarize", True),
            )
        result["warnings"] = warnings
        return {
            **result,
            "mails": picked.mails,
            "recorded": recorded["new"],
            "conversations": len(picked.threads),
            "senders": len(chosen),
            "account": account,
        }

    @method("mail.summarize", write=True)
    def mail_summarize(self) -> dict[str, Any]:
        """Summarize, as a job, every imported mail conversation that has no summary yet or has
        gained mails since its summary was written (with the endpoint and model in Settings)."""
        box = self._require_box()
        if not summaries.ready(settings.load(box)):
            raise ServiceError(
                "invalid_params",
                "Summaries are off, or have no endpoint or model. Turn them on in Settings, "
                "Summaries, and try them there first.",
            )
        return self._enqueue("mail-summarize", None, None, {})

    def _summarize(
        self,
        box: Box,
        progress: Callable[[Progress], None],
        warnings: list[str],
        after_import: bool = False,
        wanted: bool = True,
        refresh: bool = True,
    ) -> dict[str, Any]:
        """Write the summaries that are missing, then redraw the pages when any was written.
        After an import nothing here fails it: what went wrong is a warning, the entries show
        the opening words, and `mail.summarize` can add the summaries later."""
        # this job's switch decides; Settings say what it starts as and how summaries are reached
        values = {**settings.load(box), "summaries.enabled": True}
        reason = None
        if not wanted:
            reason = "off_for_job" if settings.load(box).get("summaries.enabled") else "off"
        elif not summaries.ready(values):
            reason = "not_set_up"
        if reason:
            left = len(summaries.pending(box))
            return {"written": 0, "left": left, "model": "", "error": None, "reason": reason}
        later = " The entries show each conversation's first words until then; Summarize mail adds the summaries later."
        try:
            outcome = summaries.run(box, values, progress, self._keys())
        except JobCancelled:
            if not after_import:
                raise
            warnings.append("Summaries were stopped." + later)
            return {
                "written": 0,
                "left": len(summaries.pending(box)),
                "model": "",
                "error": "stopped",
                "reason": "failed",
            }
        except TranslationError as error:  # (the settings could not make a client)
            outcome = {
                "written": 0,
                "left": len(summaries.pending(box)),
                "model": "",
                "error": str(error),
            }
        if outcome["error"]:
            warnings.append(f"Some summaries could not be written: {outcome['error']}." + later)
        if outcome.get("declined"):
            count = int(outcome["declined"])
            warnings.append(
                f"{count} conversation{'s were' if count != 1 else ' was'} declined by "
                f"{outcome['model']}'s safety filter; {'their entries' if count != 1 else 'its entry'} "
                "show the first words instead."
            )
        if outcome["written"] and refresh:
            self._refresh_all(box, progress)  # the pages, with the summaries
        outcome["reason"] = (
            "failed" if outcome["error"] and not outcome["written"]
            else "nothing_new" if not outcome["written"] else None
        )  # fmt: skip
        return outcome

    def _mail_summarize(self, box: Box, progress: Callable[[Progress], None]) -> dict[str, Any]:
        warnings: list[str] = []
        outcome = self._summarize(box, progress, warnings)
        if outcome["error"] and not outcome["written"]:
            raise ServiceError("input", f"No summary could be written: {outcome['error']}")
        return {**outcome, "warnings": warnings}

    def _senders_reply(self, box: Box, index: mail_index.MailIndex, source: int) -> dict[str, Any]:
        info = self._mail_source(index, source)
        owner_addresses = self._mail_owner(box, index, source)
        _, addresses, names = self._mail_people(box)
        with box.master(read_only=True) as master:
            people = {p.id: p.name for p in master.people() if not p.is_owner}
            known = {
                a.normalized: people[a.person_id]
                for a in master.aliases()
                if a.kind == "email" and a.person_id in people
            }
        decided = owner_file.load(box)["mail"]
        lineage: dict[str, str] = {}
        parent = index.connection.execute(
            "SELECT parent_id FROM sources WHERE id = ?", (source,)
        ).fetchone()
        while parent and parent[0]:
            ancestor = int(parent[0])
            gone = self._mail_imported(box, index, ancestor, owner_addresses)
            for address, names_json in index.connection.execute(
                "SELECT address, names FROM senders WHERE source_id = ?", (ancestor,)
            ):
                if address in gone:
                    lineage.setdefault(address, (json.loads(names_json) or [address])[0])
            parent = index.connection.execute(
                "SELECT parent_id FROM sources WHERE id = ?", (ancestor,)
            ).fetchone()
        categories = mail_senders.listing(
            index,
            source,
            owner_addresses,
            known,
            {n.casefold(): n for n in names},
            set(decided["chosen"]),
            set(decided["ignored"]),
            self._mail_imported(box, index, source, owner_addresses),
            lineage,
        )
        chosen = {r.address for c in categories if c.key == "to_import" for r in c.rows}
        picked = mail_senders.selection(index, source, chosen, owner_addresses, addresses)
        return {
            "source": info,
            "categories": [asdict(c) for c in categories],
            "selection": {
                "threads": len(picked.threads),
                "mails": picked.mails,
                "size": picked.size,
                "senders": len(chosen),
            },
        }

    @method("mail.senders")
    def mail_senders(self, source: int) -> dict[str, Any]:
        """An mbox's senders in the Sort mail window's categories (Known, To sort, To import,
        Ignored, Imported), and what importing the chosen ones would bring."""
        box = self._require_box()
        with mail_index.MailIndex.for_box(box, read_only=True) as index:
            return self._senders_reply(box, index, int(source))

    @method("mail.choose", write=True)
    def mail_choose(self, source: int, addresses: list[str], choose: bool = True) -> dict[str, Any]:
        """Choose senders to import (or forget the choice); remembered in `owner.json`."""
        owner_file.set_mail_decision(self._require_box(), [str(a) for a in addresses], "chosen",
                                     on=bool(choose))  # fmt: skip
        return self.mail_senders(int(source))

    @method("mail.ignore", write=True)
    def mail_ignore(self, source: int, addresses: list[str], ignore: bool = True) -> dict[str, Any]:
        """Ignore senders (or stop ignoring them); remembered in `owner.json`. Their mail stays in
        the mbox (a Reduced mbox keeps it)."""
        owner_file.set_mail_decision(self._require_box(), [str(a) for a in addresses], "ignored",
                                     on=bool(ignore))  # fmt: skip
        return self.mail_senders(int(source))

    @method("mail.selection")
    def mail_selection(self, source: int) -> dict[str, Any]:
        """What importing the chosen senders of an mbox would bring: threads, mails and size."""
        return dict(self.mail_senders(int(source))["selection"])

    @method("mail.owner")
    def mail_owner(self, source: int) -> dict[str, Any]:
        """The owner's addresses for an mbox's account: the ones confirmed, and the ones proposed
        (the box's owner aliases and the addresses of the owner's Sent mail; failing both, the
        commonest sender)."""
        box = self._require_box()
        with mail_index.MailIndex.for_box(box, read_only=True) as index:
            account = str(self._mail_source(index, int(source))["account"] or "")
            proposed = self._mail_people(box)[0] | mail_clean.owner_addresses_from_sent(index)
            if not proposed:
                row = index.connection.execute(
                    "SELECT address FROM senders WHERE source_id = ? ORDER BY mails DESC LIMIT 1",
                    (int(source),),
                ).fetchone()
                proposed = {str(row[0])} if row else set()
        return {
            "account": account,
            "confirmed": owner_file.mail_owner(box, account),
            "proposed": sorted(proposed),
        }

    @method("mail.owner.set", write=True)
    def mail_owner_set(self, source: int, addresses: list[str]) -> dict[str, Any]:
        """Confirm the owner's addresses for an mbox's account."""
        box = self._require_box()
        with mail_index.MailIndex.for_box(box, read_only=True) as index:
            account = str(self._mail_source(index, int(source))["account"] or "")
        owner_file.set_mail_owner(box, account, [str(a) for a in addresses])
        return self.mail_owner(int(source))

    @method("mail.keep", write=True)
    def mail_keep(self, source: int, addresses: list[str], keep: bool = True) -> dict[str, Any]:
        """Keep senders when cleaning (their mail is never left out), or stop keeping them; the
        owner's choice is remembered in `owner.json`. Answers as `mail.clean` does."""
        box = self._require_box()
        owner_file.set_mail_kept(box, [str(a) for a in addresses], keep=bool(keep))
        return self.mail_clean(int(source))

    @method("mail.preview")
    def mail_preview(self, source: int, address: str, limit: int = 50) -> dict[str, Any]:
        """A sender's mails in an mbox, latest first: date, subject, recipients and a snippet."""
        box = self._require_box()
        with mail_index.MailIndex.for_box(box, read_only=True) as index:
            rows = index.connection.execute(
                "SELECT position, date_utc, tz_offset_minutes, subject, recipients, snippet, "
                "length, attachments FROM mails WHERE source_id = ? AND sender_address = ? "
                "ORDER BY date_utc DESC, position DESC LIMIT ?",
                (int(source), str(address).strip().lower(), int(limit)),
            ).fetchall()
        return {
            "mails": [
                {"position": p, "date": d, "offset": o, "subject": s,
                 "recipients": json.loads(r), "snippet": n, "size": z, "attachments": a}
                for p, d, o, s, r, n, z, a in rows
            ]
        }  # fmt: skip

    @method("mail.message")
    def mail_message(self, source: int, position: int) -> dict[str, Any]:
        """One mail, read from its mbox: its headers and its text (never its HTML as such)."""
        box = self._require_box()
        with mail_index.MailIndex.for_box(box, read_only=True) as index:
            try:
                data = index.mail_bytes(int(source), int(position))
            except mail_index.MailError as error:
                raise ServiceError("not_found", str(error)) from None
        message = email.message_from_bytes(data.partition(b"\n")[2], policy=email.policy.default)
        assert isinstance(message, email.message.EmailMessage)

        def people(name: str) -> list[list[str]]:
            values = [str(v) for v in message.get_all(name, [])]
            return [[n, a.lower()] for n, a in email.utils.getaddresses(values) if a]

        sender = (people("From") or [["", ""]])[0]
        text = mail_clean.body_text(message)
        return {
            "from": sender,
            "to": people("To"),
            "cc": people("Cc"),
            "subject": str(message.get("Subject", "") or ""),
            "date": str(message.get("Date", "") or ""),
            "text": text[:200_000],
            "attachments": [
                part.get_filename() or part.get_content_type()
                for part in message.iter_attachments()
            ],
        }

    @method("mail.clean.write", write=True)
    def mail_clean_write(self, source: int) -> dict[str, Any]:
        """Write the Cleaned mbox (every mail cleaning keeps) beside its source, as a job."""
        box = self._require_box()
        with mail_index.MailIndex.for_box(box, read_only=True) as index:
            row = index.connection.execute(
                "SELECT path FROM sources WHERE id = ? AND status = 'read'", (int(source),)
            ).fetchone()
        if row is None:
            raise ServiceError("not_found", "That mbox has not been read into the box's index.")
        return self._enqueue("mail-clean", None, str(row[0]), {"source": int(source)})

    def _mail_clean_write(
        self, box: Box, job: dict[str, Any], progress: Callable[[Progress], None]
    ) -> dict[str, Any]:
        source = int(job["options"]["source"])
        workers = int(settings.load(box)["workers"])
        try:
            with mail_index.MailIndex.for_box(box) as index:
                self._classify(box, index, source)
                positions = [
                    int(p)
                    for p, flags, protections in index.connection.execute(
                        "SELECT position, flags, protections FROM mails WHERE source_id = ?",
                        (source,),
                    )
                    if not (json.loads(flags) and not json.loads(protections))
                ]
                total, size = index.connection.execute(
                    "SELECT COUNT(*), SUM(length) FROM mails WHERE source_id = ?", (source,)
                ).fetchone()
                written = mail_write.write_mbox(
                    index, source, positions, "Cleaned", workers=workers, progress=progress
                )
        except mail_index.MailError as error:
            raise ServiceError("input", str(error)) from None
        return {
            "path": str(written.path),
            "source_id": written.source_id,
            "mails": written.mails,
            "size": written.size,
            "left_out": int(total) - written.mails,
            "left_out_size": int(size or 0) - written.size,
        }

    def _mail_read(
        self, box: Box, job: dict[str, Any], progress: Callable[[Progress], None]
    ) -> dict[str, Any]:
        options = job["options"]
        workers = int(options.get("workers") or settings.load(box)["workers"])
        try:
            with mail_index.MailIndex.for_box(box) as index:
                results = index.read(job["source"], options.get("account"), workers, progress)
        except mail_index.MailError as error:
            raise ServiceError("input", str(error)) from None
        return {"mails": sum(r.mails for r in results), "sources": [asdict(r) for r in results]}

    # --- People -----------------------------------------------------------------------------

    def _people_aware(self) -> list[PeopleAware]:
        """One collector for each working folder that can name its missing people."""
        chosen: dict[str, PeopleAware] = {}
        for collector in self.registry.all():
            if isinstance(collector, PeopleAware):
                chosen.setdefault(collector.work_key, collector)
        return list(chosen.values())

    # --- Documents --------------------------------------------------------------------------

    @method("documents.list")
    def documents_list(
        self,
        type: Optional[str] = None,
        author: Optional[str] = None,
        year: Optional[int] = None,
        status: Optional[str] = None,
        tag: Optional[str] = None,
    ) -> dict[str, Any]:
        """The box's documents by date (undated last), optionally only some."""
        box = self._require_box()
        with box.master(read_only=self.read_only) as master:
            found = document_records.list_documents(
                master, type=type, author=author, year=year, status=status, tag=tag
            )
        return {"documents": found}

    @method("documents.get")
    def documents_get(self, item_id: str) -> dict[str, Any]:
        """Everything known about one document: facts, sources, tags, fields, runs."""
        box = self._require_box()
        with box.master(read_only=self.read_only) as master:
            try:
                return document_records.get_document(master, item_id)
            except KeyError:
                raise ServiceError("not_found", f"There is no document {item_id}.") from None

    @method("documents.ask")
    def documents_ask(self, question: str) -> dict[str, Any]:
        """A question answered by the model on this computer from the passages search finds,
        citing each as `[n]` with its document and page; an answer citing a passage it was not
        given is refused (`caixa.documents.ask`)."""
        from caixa.documents.ask import ask_documents

        return ask_documents(self._require_box(), question)

    @method("documents.embed", write=True)
    def documents_embed(
        self, item_ids: Optional[list[str]] = None, identities: Optional[list[str]] = None
    ) -> dict[str, Any]:
        """Embed the documents' passages, as a job, so search finds them by meaning too: the
        documents with no vectors yet from the embedding model in Settings, or only those named by
        `item_ids` or of the `identities` (`""` is the documents with none)."""
        if identities is not None and not identities:
            raise ServiceError("invalid_params", "Name at least one identity, or none to embed every document.")
        options: dict[str, Any] = {}
        if item_ids:
            options["item_ids"] = [str(i) for i in item_ids]
        if identities is not None:
            options["identities"] = [str(i) for i in identities]
        return self._enqueue("documents-embed", "pdf", "embed", options)

    @method("search.text")
    def search_text(
        self,
        query: str = "",
        person: Optional[Union[int, str]] = None,
        years: Optional[list[str]] = None,
        sources: Optional[list[str]] = None,
        limit: int = 50,
        notes: Optional[bool] = None,
    ) -> dict[str, Any]:
        """The messages, mails and notes whose text holds every word asked for, best first, each with its
        source, conversation (a note's is its vault), day and a snippet, and a note with its title; narrowed to
        an identity (by id or by name), years and sources. `notes`: true for the notes alone, false for all else."""
        from caixa import textsearch
        from caixa.documents.search import fts_query

        box = self._require_box()
        with box.master(read_only=self.read_only) as master:
            who = person
            if isinstance(person, str):
                found = master.connection.execute(
                    "SELECT id FROM people WHERE name = ? COLLATE NOCASE", (person,)
                ).fetchone()
                if found is None:  # nobody of that name: nothing of theirs to find
                    return {"query": fts_query(query), "hits": []}
                who = int(found[0])
            hits = textsearch.search_text(
                master, query, person=who, years=years, sources=sources, notes=notes, limit=limit
            )
        return {"query": fts_query(query), "hits": hits}

    @method("documents.search")
    def documents_search(
        self,
        query: str = "",
        type: Optional[str] = None,
        category: Optional[str] = None,
        author: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        tag: Optional[str] = None,
        status: Optional[str] = None,
        ocr_status: Optional[str] = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        """The pages of documents that hold every word asked for, best first, each with its
        document, page and a snippet; filters narrow by the documents' facts."""
        from caixa.documents import search as document_search

        from caixa.documents import embeddings

        box = self._require_box()
        try:  # with an embedding model, by meaning too
            embed, model = embeddings.embedder(settings.load(box), timeout=SEARCH_WAIT)
        except embeddings.EmbeddingsUnavailable:
            embed, model = None, None
        with box.master(read_only=self.read_only) as master:
            hits = document_search.search(
                master, query, type=type, category=category, author=author,
                date_from=date_from, date_to=date_to, tag=tag, status=status,
                ocr_status=ocr_status, limit=max(1, min(int(limit), 500)),
                embed=embed, model=model,
            )  # fmt: skip
        return {"query": document_search.fts_query(query), "hits": hits}

    @method("documents.log")
    def documents_log(self, job: Optional[int] = None) -> dict[str, Any]:
        """A document job's session log (`caixa.session_log`): the latest, or job `job`'s. Its
        path and its JSON-lines twin's, relative to the box, its job and its text."""
        box = self._require_box()
        folder = box.logs_dir / "sessions"
        found = {}
        for path in folder.glob("*.log") if folder.is_dir() else []:
            named = re.search(r"\(job (\d+)\)\.log$", path.name)
            if named and (job is None or int(named.group(1)) == int(job)):
                found[(path.name[:19], int(named.group(1)))] = path  # started, then job
        if not found:
            raise ServiceError(
                "not_found",
                (
                    f"No session log for job {job}."
                    if job is not None
                    else "No session log yet: "
                    "PDF imports and the documents' enrich, embed and reprocess jobs write one."
                ),
            )
        (_, number), path = max(found.items())
        return {
            "path": path.relative_to(box.root).as_posix(),
            "events_path": path.with_suffix(".jsonl").relative_to(box.root).as_posix(),
            "job": number,
            "text": path.read_text(encoding="utf-8", errors="replace"),
        }

    @method("documents.enrich", write=True)
    def documents_enrich(
        self,
        item_ids: Optional[list[str]] = None,
        all: bool = False,
        max_minutes: Optional[float] = None,
        max_documents: Optional[int] = None,
        filter: Optional[dict[str, Any]] = None,
        advisory: bool = False,
    ) -> dict[str, Any]:
        """Read documents with the model, as a job: those named, every one (`all`), or those
        still waiting to be read; with `advisory`, the organized documents, whose names stay the
        truth (the model adds a summary, a type and a category, and nothing else). `max_minutes` and `max_documents` stop it between documents (the
        result says what is `remaining`); `filter` (`year_from`, `year_to`, `identity`, `category`,
        `tag`) narrows it to the unread documents it names."""
        options = {"item_ids": list(item_ids or []), "all": bool(all), "advisory": bool(advisory),
                   **_limits(max_minutes, max_documents, filter)}  # fmt: skip
        return self._enqueue("documents-enrich", "pdf", "enrich", options)

    @method("documents.authors")
    def documents_authors(self) -> dict[str, Any]:
        """Every author documents are filed under, with aliases and counts."""
        from caixa.documents import authors

        box = self._require_box()
        with box.master(read_only=self.read_only) as master:
            return {"authors": authors.list_authors(master)}

    def _author_change(
        self, change: Callable[[Box, Any], list[tuple[str, str]]], keep: int
    ) -> dict[str, Any]:
        from caixa.documents import authors

        box = self._require_box()
        with box.master() as master:
            try:
                moved = change(box, master)
            except KeyError:
                raise ServiceError("not_found", "There is no such author.") from None
            except ValueError as error:
                raise ServiceError("conflict", str(error)) from None
            master.commit()
            found = next(a for a in authors.list_authors(master) if a["id"] == keep)
        undo.note_moves(box, moved)
        from caixa.documents.pages import draw_documents

        draw_documents(box)
        return {"author": found, "moved": len(moved)}

    @method("documents.authors.rename", write=True)
    def documents_authors_rename(self, author_id: int, name: str) -> dict[str, Any]:
        """Rename an author: its folders and its documents' names follow."""
        from caixa.documents import authors

        return self._author_change(
            lambda box, master: authors.rename(box, master, int(author_id), name), int(author_id)
        )

    @method("documents.authors.merge", write=True)
    def documents_authors_merge(self, source: int, target: int) -> dict[str, Any]:
        """Give one author's documents and aliases to another, which keeps its name."""
        from caixa.documents import authors

        return self._author_change(
            lambda box, master: authors.merge(box, master, int(source), int(target)), int(target)
        )

    @method("documents.tags", write=True)
    def documents_tags(
        self, item_id: str, add: Optional[list[str]] = None, remove: Optional[list[str]] = None
    ) -> dict[str, Any]:
        """The owner adds tags to a document and removes any (a removed tag stays removed)."""
        from caixa.documents.tags import change_tags

        box = self._require_box()
        with box.master() as master:
            try:
                document_records.get_document(master, item_id)
            except KeyError:
                raise ServiceError("not_found", f"There is no document {item_id}.") from None
            tags = change_tags(master, item_id, add, remove)
        from caixa.documents.pages import draw_documents

        draw_documents(box)
        return {"item_id": item_id, "tags": tags}

    @method("documents.tags.starter", write=True)
    def documents_tags_starter(
        self, add: Optional[list[str]] = None, remove: Optional[list[str]] = None
    ) -> dict[str, Any]:
        """Grow or shrink the starter set of tags the model is shown."""
        from caixa.documents.tags import change_starter

        box = self._require_box()
        with box.master() as master:
            return {"starter": change_starter(master, add, remove)}

    @method("documents.update", write=True)
    def documents_update(
        self,
        item_id: str,
        author: Optional[str] = None,
        date: Optional[str] = None,
        title: Optional[str] = None,
        type: Optional[str] = None,
    ) -> dict[str, Any]:
        """The owner corrects a document (its author, date, title or type): recorded as theirs,
        the file renamed and moved at once; the pages are drawn with the next Update of the pages
        in Caixa's window (at once otherwise)."""
        from caixa.documents.corrections import CorrectionError, correct
        from caixa.documents.pages import draw_documents

        box = self._require_box()
        with box.master() as master:
            before = len(master.people())
            try:
                moves = correct(box, master, item_id, author, date, title, type)
            except KeyError:
                raise ServiceError("not_found", f"There is no document {item_id}.") from None
            except CorrectionError as error:
                raise ServiceError("invalid_params", str(error)) from None
            master.commit()
            made = len(master.people()) - before
            found = document_records.get_document(master, item_id)
            self._identities_made(box, master, made)
        undo.note_moves(box, moves)
        if self.batch_pages:
            pending = box.add_pending("pages")
            self._announce("pages.pending", pending)
        else:
            draw_documents(box)
            pending = box.pending()
        return {"document": found, "moved": len(moves), "pending": pending}

    @method("documents.update.many", write=True)
    def documents_update_many(
        self,
        item_ids: list[str],
        author: Optional[str] = None,
        date: Optional[str] = None,
        title: Optional[str] = None,
        type: Optional[str] = None,
    ) -> dict[str, Any]:
        """The owner corrects several documents at once: each value given (and only those) is
        written to every document named, as `documents.update` does for one. A value that cannot
        be used refuses the whole request before anything changes; a document that is not there
        is told in `failed` and the others are done."""
        from caixa.documents.corrections import CorrectionError, _checked, correct
        from caixa.documents.pages import draw_documents

        box = self._require_box()
        ids = list(dict.fromkeys(str(i) for i in item_ids or []))
        if not ids:
            raise ServiceError("invalid_params", "No document was chosen.")
        try:
            if not _checked(author, date, title, type):
                raise CorrectionError("Nothing was changed: give an author, a date, a title or a type.")
        except CorrectionError as error:
            raise ServiceError("invalid_params", str(error)) from None
        moves: list[tuple[str, str]] = []
        failed: list[dict[str, str]] = []
        done: list[str] = []
        with box.master() as master:
            before = len(master.people())
            for item in ids:
                try:
                    moves += correct(box, master, item, author, date, title, type)
                    done.append(item)
                except KeyError:
                    failed.append({"item_id": item, "error": f"There is no document {item}."})
                except CorrectionError as error:
                    failed.append({"item_id": item, "error": str(error)})
            master.commit()
            self._identities_made(box, master, len(master.people()) - before)
        undo.note_moves(box, moves)
        if done:
            if self.batch_pages:
                pending = box.add_pending("pages")
                self._announce("pages.pending", pending)
            else:
                draw_documents(box)
                pending = box.pending()
        else:
            pending = box.pending()
        return {"updated": len(done), "failed": failed, "moved": len(moves), "pending": pending}

    @method("documents.ungroup", write=True)
    def documents_ungroup(
        self, item_ids: Optional[list[str]] = None, authors: Optional[list[str]] = None
    ) -> dict[str, Any]:
        """Documents have no author after all (a generic name such as Cover or Misc grouped
        documents that have nothing to do with each other): the documents named in `item_ids`, and
        every document of the authors named in `authors` (an identity's own name, or a name found
        in PDFs), are filed in Unrecognized, to be corrected one by one or in groups. An author
        left with no document is forgotten, and an identity nobody touched that was made for it."""
        from caixa.documents.corrections import forget_empty, ungroup
        from caixa.documents.pages import draw_documents

        box = self._require_box()
        if not item_ids and not authors:
            raise ServiceError("invalid_params", "Name the documents, or the authors, to ungroup.")
        moves: list[tuple[str, str]] = []
        failed: list[dict[str, str]] = []
        done: list[str] = []
        with box.master() as master:
            ids = [str(i) for i in item_ids or []]
            for name in authors or []:
                author = document_records.find_author(master, str(name))
                if author is None:
                    failed.append({"item_id": str(name), "error": f"There is no author '{name}'."})
                    continue
                ids += [
                    str(r[0]) for r in master.connection.execute(
                        "SELECT item_id FROM documents WHERE author_id = ?", (author,)
                    )
                ]  # fmt: skip
            touched = [
                int(r[0]) for item in dict.fromkeys(ids)
                for r in master.connection.execute(
                    "SELECT author_id FROM documents WHERE item_id = ? AND author_id IS NOT NULL", (item,)
                )
            ]  # fmt: skip
            for item in dict.fromkeys(ids):
                try:
                    moves += ungroup(box, master, item)
                    done.append(item)
                except KeyError:
                    failed.append({"item_id": item, "error": f"There is no document {item}."})
            gone = forget_empty(master, touched)
            master.commit()
            if gone:
                owner_file.save(box, master)
                undo.note_people_change(box)
        undo.note_moves(box, moves)
        if done:
            if self.batch_pages:
                pending = box.add_pending("pages")
                self._announce("pages.pending", pending)
            else:
                draw_documents(box)
                pending = box.pending()
        else:
            pending = box.pending()
        return {"ungrouped": len(done), "failed": failed, "moved": len(moves), "forgotten": gone, "pending": pending}

    @method("library.scan", write=True)
    def library_scan(self, folder: str) -> dict[str, Any]:
        """Scan a folder of PDFs outside the box (a job): which are named for the organized import
        and why each of the others is not (see `caixa.library.scan`). Nothing is opened or changed."""
        from caixa.library.scan import LibraryError, check_folder

        box = self._require_box()
        try:
            where = check_folder(box, Path(folder))
        except LibraryError as error:
            raise ServiceError("invalid_params", str(error)) from None
        return self._enqueue("library-scan", "pdf", str(where), {})

    @staticmethod
    def _library_folder(library: Any, folder: Optional[str]) -> Optional[dict[str, Any]]:
        """The scanned folder named (or the newest scanned, when none is named), or None."""
        folders = library.folders()
        if folder is not None:
            return next((f for f in folders if f["path"] == str(Path(folder).expanduser().resolve())), None)
        return max(folders, key=lambda f: f["scanned_at"] or "") if folders else None

    @method("library.status")
    def library_status(
        self,
        folder: Optional[str] = None,
        status: Optional[str] = None,
        reason: Optional[str] = None,
        limit: int = 200,
        offset: int = 0,
    ) -> dict[str, Any]:
        """What the last scan of a folder (the newest scanned, when none is named) found: counts by
        status and reason, and a page of its files. Reads only; empty before any scan."""
        from caixa.library.store import Library

        box = self._require_box()
        empty: dict[str, Any] = {"folders": [], "folder": None, "counts": {"ready": 0, "leftover": 0, "reasons": {}}, "files": []}
        if not Library.exists(box):
            return empty
        with Library.open(box, read_only=True) as library:
            chosen = self._library_folder(library, folder)
            if chosen is None:
                return {**empty, "folders": library.folders()}
            return {
                "folders": library.folders(), "folder": chosen, "counts": library.counts(chosen["id"]),
                "files": library.files(chosen["id"], status=status, reason=reason, limit=int(limit), offset=int(offset)),
            }  # fmt: skip

    @method("library.analyze", write=True)
    def library_analyze(
        self,
        folder: Optional[str] = None,
        max_minutes: Optional[float] = None,
        max_documents: Optional[int] = None,
        redo: bool = False,
        model: bool = True,
        ocr: bool = True,
    ) -> dict[str, Any]:
        """Propose a name for each leftover of a scanned folder (the newest scanned, when none is named): a job,
        time-boxed like the other long ones (see `caixa.library.analyze`). Nothing is applied or changed."""
        from caixa.library.store import Library

        box = self._require_box()
        if not Library.exists(box):
            raise ServiceError("invalid_params", "Nothing has been scanned yet: scan a folder first.")
        with Library.open(box, read_only=True) as library:
            chosen = self._library_folder(library, folder)
        if chosen is None:
            raise ServiceError("invalid_params", f"{folder or 'No folder'} has not been scanned: scan it first.")
        options = {**_limits(max_minutes, max_documents, None), "redo": bool(redo), "model": bool(model), "ocr": bool(ocr)}
        return self._enqueue("library-analyze", "pdf", str(chosen["path"]), options)

    @method("library.look", write=True)
    def library_look(
        self,
        folder: str,
        max_minutes: Optional[float] = None,
        max_documents: Optional[int] = None,
        redo: bool = False,
        model: bool = True,
        ocr: bool = True,
    ) -> dict[str, Any]:
        """Scan a folder of PDFs and propose a name for each leftover, as one job (see `caixa.library.analyze.look`);
        time-boxed like the other long ones. Looking again finds what was renamed by hand. Nothing is changed."""
        from caixa.library.scan import LibraryError, check_folder

        box = self._require_box()
        try:
            where = check_folder(box, Path(folder))
        except LibraryError as error:
            raise ServiceError("invalid_params", str(error)) from None
        options = {**_limits(max_minutes, max_documents, None), "redo": bool(redo), "model": bool(model), "ocr": bool(ocr)}
        return self._enqueue("library-look", "pdf", str(where), options)

    @method("library.proposals")
    def library_proposals(
        self,
        folder: Optional[str] = None,
        state: Optional[str] = None,
        min_confidence: Optional[float] = None,
        limit: int = 200,
        offset: int = 0,
        group: Optional[str] = None,
        sort: str = "confidence",
    ) -> dict[str, Any]:
        """The proposed names for the leftovers of a scanned folder (the newest scanned, when none is named), with
        their evidence, and how many proposals are in each state. `sort` is `confidence` (the surest first, the
        default), `confidence_asc` or `name` (the folder's own order), applied before a page is cut. Reads only;
        empty before any."""
        from caixa.library.store import Library

        box = self._require_box()
        from caixa.library.store import GROUPS, SORTS

        if sort not in SORTS:
            raise ServiceError("invalid_params", f"The sort is one of {', '.join(SORTS)}.")
        if group is not None and group not in GROUPS:
            raise ServiceError("invalid_params", f"The group is one of {', '.join(GROUPS)}.")
        zero = {"proposed": 0, "accepted": 0, "edited": 0, "skipped": 0, "waiting": 0, "groups": {"ready": 0, "partial": 0, "none": 0}}
        empty: dict[str, Any] = {"folder": None, "proposals": [], "counts": zero}
        if not Library.exists(box):
            return empty
        with Library.open(box, read_only=True) as library:
            chosen = self._library_folder(library, folder)
            if chosen is None:
                return empty
            return {
                "folder": chosen,
                "counts": {**library.proposal_counts(chosen["id"]), "groups": library.proposal_groups(chosen["id"])},
                "proposals": library.proposals(chosen["id"], state, min_confidence, int(limit), int(offset), group, sort),
            }  # fmt: skip

    @method("library.import", write=True)
    def library_import(self, folder: Optional[str] = None, confirm: bool = False) -> dict[str, Any]:
        """Hand the files of a scanned folder that are named for the organized import to it (a job: the ordinary
        PDF import with `organized_only`). Each original is DELETED from the folder once it is filed in the box and
        the import cannot be undone, so `confirm` must be true. When it ends the folder is scanned again, and the
        job's result says what is left (`library`)."""
        from caixa.library.store import Library

        box = self._require_box()
        if not confirm:
            raise ServiceError(
                "invalid_params",
                "Importing deletes each original once it is filed in the box, and cannot be undone: "
                "say so with confirm=true.",
            )
        if not Library.exists(box):
            raise ServiceError("invalid_params", "Nothing has been scanned yet: scan a folder first.")
        with Library.open(box, read_only=True) as library:
            chosen = self._library_folder(library, folder)
            counts = library.counts(int(chosen["id"])) if chosen else None
        if chosen is None or counts is None:
            raise ServiceError("invalid_params", f"{folder or 'No folder'} has not been scanned: scan it first.")
        if not counts["ready"]:
            raise ServiceError("invalid_params", f"No PDF in {chosen['path']} is named for the organized import yet.")
        options = self._options(self._collector("pdf"), {"organized_only": True})
        return self._enqueue("import", "pdf", str(chosen["path"]), options)

    @method("library.decide", write=True)
    def library_decide(self, file_ids: list[int], state: str, name: Optional[str] = None) -> dict[str, Any]:
        """Accept, edit (with the name typed), skip, or put back to proposed the proposals for these files (see
        `caixa.library.rename`). Nothing is renamed."""
        from caixa.library.rename import decide
        from caixa.library.scan import LibraryError

        box = self._require_box()
        try:
            return decide(box, [int(i) for i in file_ids], state, name)
        except LibraryError as error:
            raise ServiceError("invalid_params", str(error)) from None

    @method("library.handoff", write=True)
    def library_handoff(
        self,
        folder: Optional[str] = None,
        file_ids: Optional[list[int]] = None,
        names: Optional[dict[str, str]] = None,
        confirm: bool = False,
    ) -> dict[str, Any]:
        """Rename the ticked files and import the folder's ready ones, as one job: each of `file_ids` is accepted
        (or edited to the name given for it in `names`, a map from the file's number) and renamed in its folder, then
        the organized import files every ready file of the folder and DELETES each original once it is filed (it
        cannot be undone, so `confirm` must be true); the folder is then scanned again and the result says what
        was renamed, imported and is left (`library`)."""
        from caixa.library.rename import check_name
        from caixa.library.scan import LibraryError
        from caixa.library.store import Library

        box = self._require_box()
        if not confirm:
            raise ServiceError(
                "invalid_params",
                "Renaming and importing deletes each original once it is filed in the box, and cannot be undone: "
                "say so with confirm=true.",
            )
        if not Library.exists(box):
            raise ServiceError("invalid_params", "Nothing has been scanned yet: look at a folder first.")
        ticked = [int(i) for i in (file_ids or [])]
        typed = {int(k): v for k, v in (names or {}).items()}
        with Library.open(box, read_only=True) as library:
            chosen = self._library_folder(library, folder)
            if chosen is None:
                raise ServiceError("invalid_params", f"{folder or 'No folder'} has not been scanned: look at it first.")
            counts = library.counts(int(chosen["id"]))
            mine = {int(r["id"]) for r in library.db.execute("SELECT id FROM files WHERE folder_id = ?", (chosen["id"],))}
        for number in ticked:
            if number not in mine:
                raise ServiceError("invalid_params", f"{number} is not a file of this folder.")
        if set(typed) - set(ticked):
            raise ServiceError("invalid_params", "A name was given for a file that is not ticked.")
        try:
            clean = {str(k): check_name(v) for k, v in typed.items()}
        except LibraryError as error:
            raise ServiceError("invalid_params", str(error)) from None
        if not ticked and not counts["ready"]:
            raise ServiceError("invalid_params", f"Nothing is ticked, and no PDF in {chosen['path']} is named for the import yet.")
        options: dict[str, Any] = {"file_ids": ticked, "names": clean}
        return self._enqueue("library-handoff", "pdf", str(chosen["path"]), options)

    @method("library.forget", write=True)
    def library_forget(self, folder: Optional[str] = None) -> dict[str, Any]:
        """Forget the pass over a scanned folder (the newest scanned, when none is named): its proposals and the
        decisions on them are dropped, so a later look starts fresh. The files, the scan and the renames made are not
        touched, and nothing in the box changes."""
        from caixa.library.store import Library

        box = self._require_box()
        if not Library.exists(box):
            raise ServiceError("invalid_params", "Nothing has been scanned yet.")
        with Library.open(box) as library:
            chosen = self._library_folder(library, folder)
            if chosen is None:
                raise ServiceError("invalid_params", f"{folder or 'No folder'} has not been scanned.")
            return {"forgotten": library.forget(int(chosen["id"])), "folder": chosen["path"]}

    @method("library.accept", write=True)
    def library_accept(self, min_confidence: float = 0.9, folder: Optional[str] = None) -> dict[str, Any]:
        """Accept every proposal still only proposed with a date, an author and at least this confidence."""
        from caixa.library.rename import accept_confident
        from caixa.library.store import Library

        box = self._require_box()
        chosen: Optional[int] = None
        if folder is not None:
            with Library.open(box) as library:
                found = self._library_folder(library, folder)
            if found is None:
                raise ServiceError("invalid_params", f"{folder} has not been scanned.")
            chosen = int(found["id"])
        return {"accepted": accept_confident(box, chosen, float(min_confidence))}

    @method("library.rename", write=True)
    def library_rename(self, file_ids: Optional[list[int]] = None) -> dict[str, Any]:
        """Rename the accepted and edited files (or those named) in place (a job): same folder, never over another
        file, only files unchanged since they were read. See `caixa.library.rename`."""
        self._require_box()
        options = {} if file_ids is None else {"file_ids": [int(i) for i in file_ids]}
        return self._enqueue("library-rename", "pdf", "library", options)

    @method("library.undo", write=True)
    def library_undo(self, rename: Optional[int] = None) -> dict[str, Any]:
        """Put a renamed file's name back (the latest not yet undone, when none is named), while it is as it was."""
        from caixa.library.rename import undo
        from caixa.library.scan import LibraryError

        box = self._require_box()
        try:
            return undo(box, rename)
        except LibraryError as error:
            raise ServiceError("invalid_params", str(error)) from None

    @method("library.renames")
    def library_renames(self, limit: int = 50) -> dict[str, Any]:
        """The renames made in place, newest first, each with the old and new path and whether it was undone."""
        from caixa.library.rename import renames

        return {"renames": renames(self._require_box(), int(limit))}

    @method("library.file")
    def library_file(self, id: Any) -> dict[str, Any]:
        """The PDF of the library with this id as the file route may serve it: only one the sidecar lists, under
        the folder that was scanned (`not_found` for anything else)."""
        from caixa.library.rename import listed_file
        from caixa.library.scan import LibraryError

        try:
            return listed_file(self._require_box(), id)
        except LibraryError as error:
            raise ServiceError("not_found", str(error)) from None

    @method("documents.summaries.try", write=True)
    def documents_summaries_try(
        self,
        item_ids: Optional[list[str]] = None,
        identities: Optional[list[str]] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        max_minutes: Optional[float] = None,
    ) -> dict[str, Any]:
        """Try a model on up to 100 documents, a job: the documents named, or the first 100 of the `identities`
        named that have no summary. Nothing is written to the documents; `documents.summaries.trials` shows what
        came back and `documents.summaries.keep` adds the summaries chosen. `provider` is `apple` or `endpoint`
        (default: Settings); `model` names the endpoint's model for this trial."""
        from caixa.documents import maintenance, trials

        box = self._require_box()
        if provider and provider not in trials.PROVIDERS:
            raise ServiceError("invalid_params", f"The provider is one of {', '.join(trials.PROVIDERS)}.")
        chosen = [str(i) for i in (item_ids or [])]
        if not chosen and identities:
            chosen = maintenance.item_ids(box, "summary", identities)[: trials.MOST]
        if not chosen:
            raise ServiceError("invalid_params", "Choose the documents to try the model on.")
        if len(chosen) > trials.MOST:
            raise ServiceError("invalid_params", f"A trial reads at most {trials.MOST} documents; {len(chosen)} were chosen.")
        options: dict[str, Any] = {"item_ids": chosen, **_limits(max_minutes, None, None)}
        if provider:
            options["provider"] = provider
        if model:
            options["model"] = str(model)
        return self._enqueue("documents-summaries-try", "pdf", "summaries", options)

    @method("documents.summaries.trials")
    def documents_summaries_trials(self, trial: Optional[int] = None) -> dict[str, Any]:
        """The summary trials, newest first, each with its model, how many documents, how many were kept and how
        often the model's date and author agreed with the names; with `trial`, that trial's rows too (the document,
        its name's date and author, the summary and the model's own date and author). Reads only."""
        from caixa.documents.trials import Trials

        box = self._require_box()
        with Trials.open(box, read_only=True) as found:
            listed = found.trials()
            if trial is None:
                return {"trials": listed}
            one = next((t for t in listed if t["id"] == int(trial)), None)
            if one is None:
                raise ServiceError("invalid_params", f"There is no such trial ({trial}).")
            rows = found.rows(int(trial))
        with box.master(read_only=True) as master:
            for row in rows:
                try:
                    doc = document_records.get_document(master, row["item_id"])
                except KeyError:
                    row.update(filename=None, name_date=None, name_author=None)
                else:
                    row.update(filename=doc["original_filename"], name_date=doc.get("date") or None, name_author=doc.get("author") or None)
        return {"trials": [one], "trial": one, "rows": rows}

    @method("documents.summaries.keep", write=True)
    def documents_summaries_keep(self, trial: int, item_ids: Optional[list[str]] = None) -> dict[str, Any]:
        """Add the summaries of a trial to its documents (those named, or all it wrote): only the summary and the
        model's name, from the trial, with no model asked. Nothing else of a document changes."""
        from caixa.documents.trials import TrialError, keep

        box = self._require_box()
        from caixa.documents.pages import draw_documents

        try:
            done = keep(box, int(trial), item_ids)
        except TrialError as error:
            raise ServiceError("invalid_params", str(error)) from None
        if not done["kept"]:
            return {**done, "pending": box.pending()}
        if self.batch_pages:  # (the summaries show on the pages: drawn with the next Update of the pages)
            pending = box.add_pending("pages")
            self._announce("pages.pending", pending)
        else:
            draw_documents(box)
            pending = box.pending()
        return {**done, "pending": pending}

    @method("maintenance.groups")
    def maintenance_groups(self, task: str, identities: Optional[list[str]] = None) -> dict[str, Any]:
        """Who needs OCR (`text`), a summary (`summary`) or an embedding (`embed`): one group per identity with its
        documents, pages and the time a run would take, divided by the Workers setting. Reads only."""
        from caixa.documents import maintenance

        box = self._require_box()
        try:
            return {**maintenance.groups(box, task, identities), "readiness": maintenance.readiness(box)}
        except ValueError as error:
            raise ServiceError("invalid_params", str(error)) from None

    @method("maintenance.documents")
    def maintenance_documents(
        self,
        queue: Optional[str] = None,
        year_from: Optional[int] = None,
        year_to: Optional[int] = None,
        identity: Optional[str] = None,
        category: Optional[str] = None,
        tag: Optional[str] = None,
        item_ids: Optional[list[str]] = None,
        limit: int = 200,
    ) -> dict[str, Any]:
        """What OCR (`text`) and a model (`reading`) could still add to the box's documents: the
        candidates of each queue (both when none is named) under a filter, with pages, characters, why
        and an estimated time, and how ready the box is for Phase 2. Reads only, so a read-only box
        answers too."""
        from caixa.documents import maintenance

        box = self._require_box()
        if queue is not None and queue not in maintenance.QUEUES:
            raise ServiceError("invalid_params", f"The queue is one of {', '.join(maintenance.QUEUES)}.")
        years = None
        if year_from is not None or year_to is not None:
            years = (int(year_from if year_from is not None else 0), int(year_to if year_to is not None else 9999))
        done: dict[str, Any] = {}
        for name in (queue,) if queue else maintenance.QUEUES:
            done[name] = maintenance.candidates(
                box, name, years=years, identity=identity, category=category, tag=tag,
                item_ids=item_ids, limit=int(limit),
            )  # fmt: skip
        done["readiness"] = maintenance.readiness(box)
        return done

    @method("maintenance.tools")
    def maintenance_tools(self) -> dict[str, Any]:
        """Whether OCR and a model on this computer can be used now, and what is missing if not."""
        from caixa.documents import maintenance

        return maintenance.tools(self._require_box())

    @method("maintenance.value")
    def maintenance_value(self) -> dict[str, Any]:
        """What reading organized documents with a model was worth: how often its date and author
        agree with the names, and the disagreements (see `caixa.documents.maintenance.value`)."""
        from caixa.documents import maintenance

        return maintenance.value(self._require_box())

    @method("documents.clear", write=True)
    def documents_clear(self) -> dict[str, Any]:
        """Take every PDF out of the box: their files, their pages, everything the master knew of them,
        every tag, and the identities nobody touched that were made for them (see
        `caixa.documents.clear`). The pages and the index are drawn again."""
        from caixa.documents.clear import clear_documents
        from caixa.documents.pages import draw_documents

        box = self._require_box()
        if self._busy():
            raise ServiceError("busy", "An import is running. Wait for it to finish, then remove the PDFs.")
        done = clear_documents(box)
        waiting = box.pending()
        if self._people_aware():
            # drawn now, not queued: the command line has no worker to run a job, and the sidebar and the
            # tiles must stop pointing at pages that are gone
            self._refresh_all(box, lambda step: None, "pages")
        else:
            draw_documents(box)  # (a box of PDFs alone: its small index and no PDF page)
        box.take_pending(waiting)
        return {**done, "pending": box.pending()}

    # --- Identities: the names imports found (InterfaceUpdates R10) -------------------------

    @method("identities.names")
    def identities_names(self, source: Optional[str] = None, every: bool = False) -> dict[str, Any]:
        """The names imports found that could be identities (the pending ones, or `every` one),
        most items first, each with its best match."""
        from caixa.identities.names import list_names

        box = self._require_box()
        with box.master(read_only=self.read_only) as master:
            names = list_names(master, source=source, status=None if every else "pending")
        people_in_videos.tell(box, people_in_photos.tell(box, names))
        return {"names": sorted(names, key=lambda name: -int(name["items"]))}

    def _decide_name(
        self, found: int, decide: Callable[[Box, Any], Optional[list[Any]]], subject: bool = False
    ) -> dict[str, Any]:
        """Run one decision on a found name, then draw the document pages (or, in Caixa's window,
        let them wait for Update the pages), as corrections do. A tag of the videos that is a `subject`,
        or is none after all, is so in the vaults first: that is where it is kept."""
        from caixa.documents.pages import draw_documents
        from caixa.identities.names import list_names

        from caixa.social.people import link

        box = self._require_box()
        with box.master(read_only=True) as master:
            row = master.connection.execute("SELECT source, name FROM found_names WHERE id = ?", (found,)).fetchone()
        source = str(row[0]) if row else None
        if source == VIDEOS:
            try:
                people_in_videos.answer(box, str(row[1]), subject)
            except video.VIDEO.commands.Busy:
                raise ServiceError("busy", "The videos are in use just now. Try again once that is done.") from None
            except (video.VIDEO.error, OSError) as error:
                raise ServiceError("conflict", str(error)) from None
        with box.master() as master:
            try:
                moves = [tuple(pair) for pair in decide(box, master) or []]
            except KeyError as error:
                raise ServiceError("not_found", f"There is no name or identity {error}.") from None
            except ValueError as error:
                raise ServiceError("invalid_params", str(error)) from None
            link(master)  # (a tagged identity is linked to its social posts as the decisions stand)
            master.commit()
            if source in MEDIA:  # (kept like any name the owner gave, over a reset too)
                owner_file.save(box, master)
                undo.note_people_change(box)
        undo.note_moves(box, moves)
        job = None
        if source in MEDIA:  # an identity merged, or kept: as such a change is
            drawn = self._redrawn("pages")
            job, pending = drawn["job"], drawn["pending"]
        elif self.batch_pages:
            pending = box.add_pending("pages")
            self._announce("pages.pending", pending)
        else:
            draw_documents(box)
            pending = box.pending()
        with box.master(read_only=True) as master:
            names = list_names(master, source=source, status=None, found_id=found)
        people_in_videos.tell(box, people_in_photos.tell(box, names))
        # (one that is in no photo and no video any more, and that nobody decides about now, is gone)
        return {"name": names[0] if names else None, "moved": len(moves), "job": job, "pending": pending}

    @method("identities.automatic")
    def identities_automatic(self) -> dict[str, Any]:
        """The identities the first import made automatically from PDF authors and nobody has touched:
        how many, how many documents, and some names (what `identities.cleanup` would send back)."""
        from caixa.identities.cleanup import report

        box = self._require_box()
        with box.master(read_only=self.read_only) as master:
            return report(master)

    @method("identities.cleanup", write=True)
    def identities_cleanup(self) -> dict[str, Any]:
        """Send those identities back to Names to match, with their documents (the owner has seen the
        count: `identities.automatic`). Drawn like any decision about names."""
        from caixa.documents.pages import draw_documents
        from caixa.identities.cleanup import send_back

        box = self._require_box()
        with box.master() as master:
            done = send_back(master)
            master.commit()
        if self.batch_pages:
            pending = box.add_pending("pages")
            self._announce("pages.pending", pending)
        else:
            draw_documents(box)
            pending = box.pending()
        return {**done, "pending": pending}

    @method("identities.match", write=True)
    def identities_match(self, found: int, person: int) -> dict[str, Any]:
        """Match a found name to an identity (an author's documents are filed under it)."""
        from caixa.identities.names import decide_match

        return self._decide_name(found, lambda box, m: decide_match(box, m, found, person))

    @method("identities.match.sure", write=True)
    def identities_match_sure(
        self, source: Optional[str] = None, dry_run: bool = False
    ) -> dict[str, Any]:
        """Match all the waiting names (of one `source`, or all) that have a sure suggestion: the
        same name as an identity, or the same without a company suffix. Never a close one. With
        `dry_run` it says how many and changes nothing. Drawn like any decision about names."""
        from caixa.identities.names import list_names, match_sure

        box = self._require_box()
        from caixa.social.people import link

        with box.master() as master:
            try:
                ids, moves = match_sure(box, master, source, dry_run)
            except (KeyError, ValueError) as error:
                raise ServiceError("invalid_params", str(error)) from None
            if not dry_run:
                link(master)
            master.commit()
        if dry_run or not ids:
            return {"count": len(ids), "matched": [], "pending": box.pending()}
        self._documents_after(box, [tuple(pair) for pair in moves])
        with box.master(read_only=True) as master:
            wanted = set(ids)
            matched = [n for n in list_names(master, source=source, status=None) if n["id"] in wanted]
            if any(n["source"] in MEDIA for n in matched):
                owner_file.save(box, master)
        if any(n["source"] in MEDIA for n in matched):
            undo.note_people_change(box)
            self._redrawn("pages")
            people_in_videos.tell(box, people_in_photos.tell(box, matched))
        return {"count": len(ids), "matched": matched, "pending": box.pending()}

    @method("identities.refile", write=True)
    def identities_refile(self, dry_run: bool = False) -> dict[str, Any]:
        """Refile the documents of identities that others were merged into before their documents
        followed them: each author takes its identity's name, and the files are filed again (undo
        follows). With `dry_run`, only how many authors would change."""
        from caixa.documents.pages import draw_documents
        from caixa.identities.authors import follow, off_name

        box = self._require_box()
        moves: list[Any] = []
        with box.master() as master:
            count = sum(
                1 for person in off_name(master)
                for _ in master.connection.execute(
                    "SELECT 1 FROM authors a JOIN people p ON p.id = a.person_id "
                    "WHERE p.id = ? AND a.name <> p.name", (person,)
                )
            )  # fmt: skip
            if not dry_run:
                for person in off_name(master):
                    moves += follow(box, master, person)
                master.commit()
        if dry_run or not count:
            return {"authors": count, "moved": 0}
        undo.note_moves(box, [tuple(pair) for pair in moves])
        if self.batch_pages:
            self._announce("pages.pending", box.add_pending("pages"))
        else:
            draw_documents(box)
        return {"authors": count, "moved": len(moves), "pending": box.pending()}

    @method("identities.new", write=True)
    def identities_new(
        self,
        found: int,
        kind: str = "person",
        name: Optional[str] = None,
        category: Optional[str] = None,
        subcategory: Optional[int] = None,
    ) -> dict[str, Any]:
        """Make a new identity of a found name (`kind`: person, business or organization), under
        `name` when the owner typed another; with `category` (and `subcategory`), it goes there, as
        when a friend's tile is dragged onto a category."""
        from caixa.social.people import make_identity

        if category is not None and category not in CATEGORIES:
            raise ServiceError(
                "invalid_params", f"Unknown category '{category}'; use one of {', '.join(CATEGORIES)}."
            )

        def made(box: Box, master: Any) -> list[Any]:
            moves = make_identity(box, master, found, kind, name, category, subcategory)
            if category is not None:
                owner_file.save(box, master)  # (who is in which category is kept in the owner's file)
            return moves

        return self._decide_name(found, made)

    @method("identities.tag", write=True)
    def identities_tag(self, found: int) -> dict[str, Any]:
        """Keep a found name as a plain tag: no identity, and it is not offered again."""
        from caixa.identities.names import decide_tag

        return self._decide_name(found, lambda box, m: decide_tag(m, found), subject=True)

    @method("identities.undo", write=True)
    def identities_undo(self, found: int) -> dict[str, Any]:
        """Put a decided found name back among those waiting."""
        from caixa.identities.names import decide_undo

        return self._decide_name(found, lambda box, m: decide_undo(m, found))

    @method("documents.review")
    def documents_review(self) -> dict[str, Any]:
        """The documents waiting for the owner: why each waits, and what is known to choose from."""
        from caixa.documents.corrections import candidates
        from caixa.documents.pages import REASONS

        box = self._require_box()
        with box.master(read_only=self.read_only) as master:
            waiting = document_records.list_documents(master, status="needs_review")
            return {
                "documents": [
                    {
                        "item_id": d["item_id"], "title": d["title"],
                        "original_filename": d["original_filename"], "file_path": d["file_path"],
                        "reasons": [REASONS.get(r, r) for r in d["review"]],
                        "candidates": candidates(master, d["item_id"]),
                    }
                    for d in waiting
                ]
            }  # fmt: skip

    @method("documents.candidates")
    def documents_candidates(self, item_id: str) -> dict[str, Any]:
        """What the correction form of one document needs when it opens: its values now, what is
        known to choose from (with where each came from), and the types it may be."""
        from caixa.documents.corrections import candidates, identities
        from caixa.documents.enrich import TYPES
        from caixa.documents.evidence import TYPE_LABELS

        box = self._require_box()
        with box.master(read_only=self.read_only) as master:
            try:
                document = document_records.get_document(master, item_id)
            except (KeyError, StopIteration, TypeError):
                raise ServiceError("not_found", f"There is no document '{item_id}'.") from None
            known = candidates(master, item_id)
            people = identities(master)
        shown = {key: document.get(key) for key in ("item_id", "title", "date", "author", "type")}
        return {
            "document": shown,
            "candidates": {
                name: [{"value": c["value"], "label": c["label"]} for c in values[:8]]
                for name, values in known.items() if values
            },
            "identities": people,
            "types": [{"value": t, "label": TYPE_LABELS.get(t, t.replace("_", " ").capitalize())} for t in TYPES],
        }  # fmt: skip

    @method("documents.reprocess", write=True)
    def documents_reprocess(
        self,
        item_ids: Optional[list[str]] = None,
        failed: bool = False,
        languages: Optional[str] = None,
        max_minutes: Optional[float] = None,
        max_documents: Optional[int] = None,
        filter: Optional[dict[str, Any]] = None,
        identities: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        """OCR documents again, as a job that can be undone: those named, or (`failed`) every one
        whose OCR failed, was partial or could not run, or those a `filter` (`year_from`, `year_to`,
        `identity`, `category`, `tag`) names among them, or those of the `identities` named (`""` is the
        documents with none) that wait for OCR. `max_minutes` and `max_documents` stop it
        between documents; the result says what is `remaining`."""
        if identities is not None and not identities:
            raise ServiceError("invalid_params", "Name at least one identity.")
        if not item_ids and not failed and not filter and identities is None:
            raise ServiceError(
                "invalid_params", "Name the documents to reprocess, or ask for the failed ones."
            )
        options = {"item_ids": list(item_ids or []), "failed": bool(failed), **_limits(max_minutes, max_documents, filter)}
        if identities is not None:
            options["identities"] = [str(i) for i in identities]
        if languages:
            options["languages"] = str(languages)
        return self._enqueue("documents-reprocess", "pdf", "reprocess", options)

    @method("people.list")
    def people_list(self) -> dict[str, Any]:
        box = self._require_box()
        with box.master(read_only=self.read_only) as master:
            return {"people": master.summary()}

    @method("people.names")
    def people_names(self, person: int) -> dict[str, Any]:
        """The names and handles known for one identity, and which service each belongs to."""
        box = self._require_box()
        with box.master(read_only=self.read_only) as master:
            who = self._person(master, person)
            return {
                "person": who,
                "names": [
                    {"kind": a.kind, "value": a.value, "service": a.service}
                    for a in master.aliases(who)
                ],
            }

    @method("people.unresolved")
    def people_unresolved(self) -> dict[str, Any]:
        """Handles (a number, an address, a name) that no person is known for, busiest first."""
        box = self._require_box()
        handles = [h for aware in self._people_aware() for h in aware.unresolved(box)]
        removed = owner_file.removed_matcher(
            owner_file.load(box)["removed"], str(settings.load(box).get("contacts.region") or "US")
        )
        if removed is not None:  # removed already, gone once the redraw job has run
            handles = [h for h in handles if not removed(h["service"], h["identifier"], None)]
        handles.sort(key=lambda h: (-h["messages"], h["service"], h["identifier"]))
        return {"handles": handles}

    #: The service a PDF name nobody has matched is given by, as the index's tile hands it back: it is
    #: handled like a number or address nobody named (`people.link`, `people.join`, `people.delete`).
    PDF_NAMES = "PDF"

    def _match_pdf_name(self, box: Box, master: Any, name: str, person: int, moves: list[Any]) -> None:
        """A PDF name that waits is matched to `person` (the files of its documents move with it)."""
        from caixa.identities.names import decide_match

        row = master.connection.execute(
            "SELECT id FROM found_names WHERE source = 'author' AND name = ? AND status = 'pending'",
            (name,),
        ).fetchone()
        if row is None:
            raise ServiceError("not_found", f"No PDF name '{name}' is waiting to be matched.")
        try:
            moves.extend(decide_match(box, master, int(row[0]), person))
        except (KeyError, ValueError) as error:
            raise ServiceError("conflict", str(error)) from None

    def _after_pdf_names(self, box: Box, person: int, moves: list[Any]) -> dict[str, Any]:
        """A person as it now stands after PDF names were matched to them: the documents are
        linked first, then the pages are redrawn (or wait), so the redraw sees the links."""
        self._documents_after(box, moves)
        with box.master() as master:
            return self._after_people_change(master, person)

    def _identities_made(self, box: Box, master: Any, made: int) -> None:
        """A correction named an author that was no identity yet, so one was made: it is kept in the
        owner's file with the others, and undoing the newest import would undo that too."""
        if made > 0:
            owner_file.save(box, master)
            undo.note_people_change(box)

    def _documents_after(self, box: Box, moves: list[Any]) -> None:
        """Draw what matching PDF names changed (in Caixa's window: let it wait), as decisions do."""
        from caixa.documents.pages import draw_documents

        undo.note_moves(box, [tuple(pair) for pair in moves])
        if self.batch_pages:
            self._announce("pages.pending", box.add_pending("pages"))
        else:
            draw_documents(box)

    def _person(self, master: Any, who: Union[int, str]) -> int:
        """The id of a person given by id, or by name (a new name makes a new person)."""
        if isinstance(who, int) and not isinstance(who, bool):
            if not any(p.id == who for p in master.people()):
                raise ServiceError("not_found", f"There is no person {who}.")
            return who
        if not str(who).strip():
            raise ServiceError("invalid_params", "A person needs a name; the name was empty.")
        return int(master.add_person(str(who)))

    def _authors_follow(self, box: Box, master: Any, person: int) -> None:
        """An identity renamed, or another merged into it: its documents' authors take its name,
        and their documents are filed again (the moves noted for undo)."""
        from caixa.identities.authors import follow

        moves = follow(box, master, person)
        if moves:
            undo.note_moves(box, moves)

    def _after_people_change(self, master: Any, person: int) -> dict[str, Any]:
        """The person as it now stands, plus the job that redraws the pages."""
        summary = master.summary(person_id=person)[0]
        master.commit()
        owner_file.save(self._require_box(), master)
        undo.note_people_change(self._require_box())  # undoing the newest import would undo this
        return {"person": summary, **self._redrawn("pages")}

    def _redraw(self, scope: str = "pages") -> Optional[dict[str, Any]]:
        """The job that redraws what a change to people needs drawn (`scope`: "index" for the
        people page alone, "pages" for the person pages too): one already waiting that covers it
        will draw this change too. In Caixa's window (`batch_pages`) the change waits instead, to be
        drawn with the others when the owner asks (`people.update`): no job."""
        if not self._people_aware():
            return None
        if self.batch_pages:
            waiting = self._require_box().add_pending(scope)
            self._announce("pages.pending", waiting)
            return None
        return self._refresh_job(scope)

    def _refresh_job(self, scope: str) -> dict[str, Any]:
        for job in self._jobs().list(limit=50):
            if job["kind"] == "refresh" and job["status"] == "queued":
                if (job.get("options") or {}).get("scope", "pages") == "pages" or scope == "index":
                    return dict(job)
        return self._enqueue("refresh", None, None, {"scope": scope} if scope != "pages" else {})

    def _redrawn(self, scope: str) -> dict[str, Any]:
        """A change's reply: the job drawing it (none while it waits), and what is waiting."""
        if scope == "pages":  # who is who changed, not only who is in which category
            self._media_follow(self._require_box())
        job = self._redraw(scope)
        return {"job": job, "pending": self._require_box().pending()}

    @method("pages.pending")
    def pages_pending(self) -> dict[str, Any]:
        """The changes to people not yet drawn on the pages: `{"changes", "scope"}`, and `failed`, why, when the last
        drawing did not work."""
        waiting = self._require_box().pending()
        if waiting["changes"]:
            drawn = (j for j in self._jobs().list(limit=50) if j["kind"] == "refresh"
                     and j["status"] not in ("queued", "running"))
            last = next(drawn, None)
            if last is not None and last["status"] == "failed":
                waiting["failed"] = str(last["error"] or "")
        return waiting

    @method("people.update", write=True)
    def people_update(self) -> dict[str, Any]:
        """Draw the changes waiting to be drawn, in one pass: the job (the one already queued, if
        any), or none when nothing is waiting."""
        box = self._require_box()
        waiting = box.pending()
        if not waiting["changes"] or not self._people_aware():
            return {"job": None, "pending": waiting}
        return {"job": self._refresh_job(str(waiting["scope"] or "pages")), "pending": waiting}

    @method("people.delete", write=True)
    def people_delete(
        self,
        people: Optional[list[Union[int, str]]] = None,
        handles: Optional[list[dict[str, str]]] = None,
    ) -> dict[str, Any]:
        """Take people out of the box for good: `people` by id or name, `handles` (each a
        `service` and an `identifier`) for numbers and addresses nobody is named for. Their
        one-to-one conversations and the files in them are deleted by the redraw job; what they
        wrote in a group stays. The owner's preference file remembers them, so a later import
        does not bring them back (see `caixa.owner`)."""
        box = self._require_box()
        gone: list[dict[str, Any]] = []
        for handle in handles or []:
            if not isinstance(handle, dict) or not str(handle.get("identifier") or "").strip():
                raise ServiceError("invalid_params", "A handle needs a service and an identifier.")
            if handle.get("service") == self.PDF_NAMES:
                raise ServiceError(
                    "invalid_params",
                    "A name found in PDFs has no conversations to delete. Match it, or keep it "
                    "as a tag, in Names to match.",
                )
            gone.append(
                {"identifier": str(handle["identifier"]), "service": handle.get("service") or None}
            )
        with box.master() as master:
            known = {p.id: p for p in master.people()}
            ids: list[int] = []
            for who in people or []:
                found = who if isinstance(who, int) else master.person_id(str(who))
                if found is None or found not in known:
                    raise ServiceError("not_found", f"There is no person '{who}' in this box.")
                if known[found].is_owner:
                    raise ServiceError(
                        "invalid_params", "The owner of the box can't be removed from it."
                    )
                ids.append(found)
            if not ids and not gone:
                raise ServiceError("invalid_params", "Nobody was chosen to remove.")
            chosen = len(gone) + len(dict.fromkeys(ids))  # (who was chosen, not what is recorded)
            aliases_by_person: dict[int, list[Any]] = {}
            for a in master.aliases():
                aliases_by_person.setdefault(a.person_id, []).append(a)
            for found in dict.fromkeys(ids):
                gone.append({"person": known[found].name})
                # and their numbers and addresses: a name given since the pages were last drawn is
                # not in the archive yet (changes wait for Update), so the name alone could miss them
                gone.extend(
                    {"identifier": a.value, "service": a.service}
                    for a in aliases_by_person.get(found, ())
                )
                master.delete_person(found)
            master.commit()
            added = owner_file.add_removed(box, gone)
            owner_file.save(box, master)
        undo.note_people_change(box)
        return {"removed": chosen, "remembered": added, **self._redrawn("pages")}

    @method("people.link", write=True)
    def people_link(
        self, service: str, identifier: str, person: Union[int, str], move: bool = False
    ) -> dict[str, Any]:
        """Say who a handle is. A phone or address then names that person on every service. A PDF
        name (service `PDF`) is matched to the person, who is made if the name is new."""
        box = self._require_box()
        if service == self.PDF_NAMES:
            moves: list[Any] = []
            with box.master() as master:
                who = self._person(master, person)
                self._match_pdf_name(box, master, identifier, who, moves)
                master.mark_by_hand(who)
                master.commit()
            return self._after_pdf_names(box, who, moves)
        with box.master() as master:
            who = self._person(master, person)
            kind, scope = alias_kind(service, identifier)
            try:
                master.add_alias(who, identifier, kind, service=scope, move=move)
            except ValueError as error:
                master.connection.rollback()
                raise ServiceError(
                    "conflict", f"{error} Use move to give it to this person."
                ) from None
            return self._after_people_change(master, who)

    @method("people.rename", write=True)
    def people_rename(self, person: int, name: str) -> dict[str, Any]:
        box = self._require_box()
        if not name.strip():
            raise ServiceError("invalid_params", "A person needs a name; the name was empty.")
        with box.master() as master:
            who = self._person(master, person)
            try:
                master.rename_person(who, name)
            except ValueError as error:
                raise ServiceError("conflict", str(error)) from None
            master.mark_by_hand(who)
            self._authors_follow(box, master, who)
            return self._after_people_change(master, who)

    @method("people.categorize", write=True)
    def people_categorize(
        self,
        people: list[Union[int, str]],
        category: Optional[str],
        subcategory: Optional[int] = None,
    ) -> dict[str, Any]:
        """Sort people (by id or by name) into a category, or back to none (`category` null), and
        into one of its subcategories when given. The pages are redrawn by one refresh job, shared
        by changes made while it waits."""
        box = self._require_box()
        if category is not None and category not in CATEGORIES:
            raise ServiceError(
                "invalid_params",
                f"Unknown category '{category}'; use one of {', '.join(CATEGORIES)}.",
            )
        with box.master() as master:
            known_ids = {p.id for p in master.people()}
            ids = []
            for who in people:
                found = who if isinstance(who, int) else master.person_id(str(who))
                if found is None or found not in known_ids:
                    raise ServiceError("not_found", f"There is no person '{who}' in this box.")
                ids.append(found)
            try:
                changed = master.set_category(ids, category, subcategory)
            except ValueError as error:
                raise ServiceError("invalid_params", str(error)) from None
            master.commit()
            owner_file.save(box, master)
        return {
            "changed": changed,
            "category": category,
            "subcategory": subcategory,
            **self._redrawn("index"),  # (who is in which category: the people page alone)
        }

    @method("people.join", write=True)
    def people_join(
        self,
        target: Union[int, str, None] = None,
        people: Optional[list[Union[int, str]]] = None,
        handles: Optional[list[dict[str, str]]] = None,
        name: Optional[str] = None,
        target_handles: Optional[list[dict[str, str]]] = None,
    ) -> dict[str, Any]:
        """People dropped on someone on the people page join them, keeping that one's name.

        The one dropped on is `target` (a person, by id or name) or, for a tile with no name,
        its `target_handles` and the `name` it shows (they become that person, a new one or the
        one already called so). Those dropped are `people` (by id or name: merged in, as
        `people.merge` does) and `handles` (numbers and addresses nobody is named for: given to
        them). All of it or nothing."""
        box = self._require_box()

        def checked(given: Optional[list[dict[str, str]]]) -> list[tuple[str, str]]:
            found = []
            for handle in given or []:
                identifier = str((handle or {}).get("identifier") or "").strip()
                if not isinstance(handle, dict) or not identifier:
                    raise ServiceError(
                        "invalid_params", "A handle needs a service and an identifier."
                    )
                found.append((str(handle.get("service") or ""), identifier))
            return found

        incoming, theirs = checked(handles), checked(target_handles)
        if target is None and not (name and name.strip() and theirs):
            raise ServiceError(
                "invalid_params",
                "Say who they join: a person, or a tile's numbers or addresses and its name.",
            )
        if not (people or incoming):
            raise ServiceError("invalid_params", "Nobody was dropped to join them.")
        with box.master() as master:
            known = {p.id: p for p in master.people()}

            def existing(who: Union[int, str]) -> int:
                found = who if isinstance(who, int) else master.person_id(str(who))
                if found is None or found not in known:
                    raise ServiceError(
                        "not_found",
                        f"There is no person '{who}' in this box. They may have been merged or "
                        "removed already: Update the pages, and try again from the page it draws.",
                    )
                return int(found)

            joining = [existing(who) for who in people or []]
            if any(known[who].is_owner for who in joining):
                raise ServiceError(
                    "conflict",
                    "The owner can't be merged into someone else; drop the other person on the "
                    "owner instead.",
                )
            moves: list[Any] = []
            try:
                if target is not None:
                    into = existing(target)
                else:
                    into = int(master.add_person(str(name).strip()))  # (or the one so named)
                for service, identifier in [*theirs, *incoming]:
                    if service == self.PDF_NAMES:  # a name found in PDFs: matched, not a handle
                        self._match_pdf_name(box, master, identifier, into, moves)
                        continue
                    kind, scope = alias_kind(service, identifier)
                    master.add_alias(into, identifier, kind, service=scope, move=True)
                for who in dict.fromkeys(joining):
                    if who != into:
                        master.merge_people(who, into)
                self._authors_follow(box, master, into)  # (their documents take its name, as in a merge)
            except (KeyError, ValueError) as error:
                master.connection.rollback()
                raise ServiceError("conflict", str(error)) from None
            master.mark_by_hand(into)
            if any(service == self.PDF_NAMES for service, _ in [*theirs, *incoming]):
                master.commit()  # (the documents are linked from what is stored)
                done = None
            else:
                done = self._after_people_change(master, into)
        if done is None:
            done = self._after_pdf_names(box, into, moves)
        return {**done, "joined": len(set(joining) - {into}) + len(incoming)}

    @method("people.subcategories")
    def people_subcategories(self) -> dict[str, Any]:
        """Every subcategory, each category's in order, with how many people are in it."""
        box = self._require_box()
        with box.master(read_only=self.read_only) as master:
            return {"subcategories": master.subcategories()}

    def _subcategory_change(self, change: Callable[[Any], Any]) -> dict[str, Any]:
        box = self._require_box()
        with box.master() as master:
            try:
                done = change(master)
            except ValueError as error:
                raise ServiceError("invalid_params", str(error)) from None
            master.commit()
            owner_file.save(box, master)
        return {**done, **self._redrawn("index")}

    @method("people.subcategory.add", write=True)
    def people_subcategory_add(
        self, category: str, name: str, parent: Optional[int] = None
    ) -> dict[str, Any]:
        """Add a subcategory under a category, or under one of its subcategories (two levels)."""
        return self._subcategory_change(
            lambda master: {"id": master.add_subcategory(category, parent, name)}
        )

    @method("people.subcategory.rename", write=True)
    def people_subcategory_rename(self, id: int, name: str) -> dict[str, Any]:
        def rename(master: Any) -> dict[str, Any]:
            master.rename_subcategory(int(id), name)
            return {"id": int(id)}

        return self._subcategory_change(rename)

    @method("people.subcategory.delete", write=True)
    def people_subcategory_delete(self, id: int) -> dict[str, Any]:
        """Delete a subcategory and its own; their people move up to its parent."""
        return self._subcategory_change(
            lambda master: {"deleted": master.delete_subcategory(int(id))}
        )

    @method("people.merge", write=True)
    def people_merge(self, source: int, target: int) -> dict[str, Any]:
        """Fold `source` into `target` (they were the same person); the source disappears."""
        box = self._require_box()
        if source == target:
            raise ServiceError("invalid_params", "A person can't be merged with themselves.")
        with box.master() as master:
            self._person(master, source)
            who = self._person(master, target)
            try:
                master.merge_people(source, target)
            except ValueError as error:
                raise ServiceError("conflict", str(error)) from None
            master.mark_by_hand(who)
            self._authors_follow(box, master, who)
            return self._after_people_change(master, who)
