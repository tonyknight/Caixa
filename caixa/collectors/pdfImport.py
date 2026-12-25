"""The PDF collector: PDFs from a file, a folder (with every folder inside it) or a zip, filed in the
box's `Documents/PDF/` without the originals ever being moved or changed.

Named for its format: the documents domain (`caixa.documents`) is shared, and each later format
(Word, spreadsheets, …) gets a collector of its own.

- `locate` finds every `.pdf` (any case) in what was chosen, unpacking zips into the collector's
  working folder;
- `examine` (run in worker processes) reads one file: its SHA-256, size and time, its pages,
  whether it needs a password, its properties, or why it cannot be used (not a PDF; damaged beyond
  what MuPDF can rebuild);
- `preview` says what an import would bring, writing nothing;
- `run` files each new PDF: a byte-for-byte copy, checked against its hash, placed by
  `caixa.documents.archive`, and recorded in the master with where it was found. A file the box
  already has only gains the place it was found again; one that cannot be read is named in the
  warnings and left where it is.
"""

from __future__ import annotations

import concurrent.futures
import hashlib
import multiprocessing
import time
import traceback
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping, Optional

from caixa import requirements, session_log
from caixa.box import Box
from caixa.collectors import inputs
from caixa.collectors.base import Cancelled, CollectorInfo, Preview, Progress, RunResult
from caixa.documents.pdf.inspect import inspect_pdf, text_hash
from caixa.documents.pdf.process import ocr_and_validate
from caixa.parallel import MOST_WORKERS

FORMAT = "pdf"
COLLECTOR = "pdf"
#: The properties a PDF can carry that Caixa reads (PyMuPDF's names).
PROPERTIES = (
    "title",
    "author",
    "subject",
    "keywords",
    "creator",
    "producer",
    "creationDate",
    "modDate",
)

OPTIONS_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "workers": {
            "type": "integer",
            "minimum": 1,
            "maximum": MOST_WORKERS,
            "title": "Workers",
            "description": "PDFs read at once (default: the box's Workers setting).",
        },
        "organized_only": {
            "type": "boolean",
            "default": False,
            "title": "My PDFs are organized: (YYYY), (YYYY-MM) or (YYYY-MM-DD) first, then (Author), with [Tags]",
            "description": (
                "Only PDFs named that way are imported: a date in brackets at the start, "
                "(YYYY), (YYYY-MM) or (YYYY-MM-DD), and an author in brackets after it; the others are "
                "skipped and left where they are. What the name says is the whole truth: its date, "
                "its author (the identity) and its [Tags] are used as written. No OCR and no model "
                "touch them. Each file is DELETED from its folder once it is filed in the box "
                "(one inside a .zip stays), so keep a copy of the folder, and an import like this "
                "cannot be undone."
            ),
        },
        "organized": {
            "type": "boolean",
            "default": False,
            "title": "My PDFs are named (date) Subject (Author) [Tag] (read by a model too)",
            "x-hidden": True,
            "description": (
                "Your names are kept: each goes under its year and author, and your tags become "
                "its tags. Only a date that cannot be, or that the page contradicts, is replaced. "
                "(Used by caixa documents prepare; the import's own choice is organized_only.)"
            ),
        },
    },
    "additionalProperties": False,
}


@dataclass(frozen=True)
class Examined:
    """What reading one file found (made in a worker process, so plain values only)."""

    path: str
    sha256: str = ""
    size: int = 0
    modified: Optional[str] = None
    pages: Optional[int] = None
    locked: bool = False  # it needs a password to be read
    properties: dict[str, str] = field(default_factory=dict)
    error: Optional[str] = None  # why it cannot be used
    #: Each page as inspected (`caixa.documents.pdf.inspect`): number, class, poor, text, quality.
    inspection: tuple[dict[str, Any], ...] = ()
    text_hash: Optional[str] = None
    #: What OCR did (`caixa.documents.pdf.ocr.OcrOutcome` as plain values), when it was asked to.
    ocr: Optional[dict[str, Any]] = None
    seconds: float = 0.0  # how long examining it took, OCR and validation included
    stat_sig: Optional[tuple[int, int, int, int]] = None

    @property
    def ocr_pages(self) -> int:
        """How many pages may need OCR (pictures, broken text, a poor OCR layer)."""
        return sum(page["needs_ocr"] for page in self.inspection)

    @property
    def name(self) -> str:
        return Path(self.path).name


Prehashed = tuple[str, int, str, tuple[int, int, int, int]]


def _hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _stat_and_hash(path: Path) -> Prehashed:
    stat = path.stat()
    sha256 = _hash(path)
    modified = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()
    sig = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)
    return sha256, stat.st_size, modified, sig


def _empty(page: Any) -> bool:
    return not page.get_text().strip() and not page.get_images() and not page.get_drawings()


def examine(
    path: Path,
    ocr: Optional[Mapping[str, Any]] = None,
    prehashed: Optional[Prehashed] = None,
) -> Examined:
    """Read one file, never writing to it; with `ocr` (`enabled`, `languages`, `workdir`), also
    OCR the pages that need it into the working folder. A file that raises anything unexpected
    is reported as one that could not be examined (its traceback printed), so the others go on."""
    began = time.monotonic()
    try:
        seen = _examine(path, ocr, prehashed=prehashed)
    except Exception as error:  # in a worker: one file's surprise must not end the import
        traceback.print_exc()
        seen = Examined(
            str(path), error=f"it could not be examined ({type(error).__name__}: {error})"
        )
    return replace(seen, seconds=round(time.monotonic() - began, 2))


def _examine(
    path: Path,
    ocr: Optional[Mapping[str, Any]],
    prehashed: Optional[Prehashed] = None,
) -> Examined:
    import pymupdf

    pymupdf.TOOLS.mupdf_display_errors(False)  # a damaged file says so in `error`, not on stderr
    try:
        if prehashed is not None:
            sha256, size, modified, stat_sig = prehashed
        else:
            sha256, size, modified, stat_sig = _stat_and_hash(path)
    except OSError as error:
        return Examined(str(path), error=f"it could not be read ({error.strerror or error})")
    seen = Examined(
        str(path),
        sha256=sha256,
        size=size,
        modified=modified,
        stat_sig=stat_sig,
    )
    try:
        doc = pymupdf.open(path)
    except Exception:
        return replace(seen, error="it is not a PDF that can be opened")
    try:
        if doc.needs_pass:
            return replace(seen, pages=doc.page_count, locked=True)
        if doc.is_repaired and all(_empty(page) for page in doc):
            return replace(seen, error="it is damaged: nothing on it could be recovered")
        properties = {
            key: str(value).strip()
            for key, value in (doc.metadata or {}).items()
            if key in PROPERTIES and value and str(value).strip()
        }
        pages = inspect_pdf(doc)
        inspection = tuple(
            {
                "number": page.number,
                "page_class": page.page_class,
                "poor": page.poor,
                "needs_ocr": page.needs_ocr,
                "text": page.text,
                "quality": page.quality(),
            }
            for page in pages
        )
        seen = replace(seen, pages=doc.page_count, properties=properties, inspection=inspection)
    finally:
        doc.close()
    texts = [page["text"] for page in seen.inspection]
    if ocr is not None and not seen.locked:
        done = ocr_and_validate(path, seen.sha256, seen.inspection, ocr)
        texts = [done["texts"].get(page["number"], page["text"]) for page in seen.inspection]
        seen = replace(seen, ocr=done)
    return replace(seen, text_hash=text_hash(texts))


def _examine_one(item: tuple[Any, ...]) -> Examined:
    prehashed = item[2] if len(item) > 2 else None
    return examine(item[0], ocr=item[1], prehashed=prehashed)


def _second_copies(
    files: list[Path],
    hashes: Optional[Mapping[Path, str]] = None,
) -> set[Path]:
    """The files whose bytes an earlier file in the list has: they are filed as a second source of
    the first, so they are not OCR'd again. Only files of the same size are hashed."""
    from collections import defaultdict

    by_size: dict[int, list[Path]] = defaultdict(list)
    for file in files:
        try:
            by_size[file.stat().st_size].append(file)
        except OSError:
            continue
    again: set[Path] = set()
    for same in by_size.values():
        if len(same) < 2:
            continue
        seen: set[str] = set()
        for file in same:
            digest = hashes.get(file) if hashes else None
            if digest is None:
                try:
                    digest = _hash(file)
                except OSError:
                    continue
            if digest in seen:
                again.add(file)
            seen.add(digest)
    return again


def _examine_all(
    files: list[Path],
    workers: int,
    progress: Callable[[Progress], None],
    ocr: Optional[Mapping[str, Any]] = None,
    prehashed: Optional[Mapping[Path, Prehashed]] = None,
) -> list[Examined]:
    """Every file examined (and, with `ocr`, OCR'd where it needs it), in the order given, by up
    to `workers` processes."""
    total = len(files)
    progress(Progress("reading", 0, total, f"Reading {total} PDFs"))
    hashes = {f: v[0] for f, v in prehashed.items()} if prehashed else None
    again = _second_copies(files, hashes=hashes) if ocr is not None else set()
    asked = dict(ocr) if ocr is not None else None
    work = [
        (file, None if file in again else asked, prehashed.get(file) if prehashed else None)
        for file in files
    ]
    if workers <= 1 or total <= 1:
        found = []
        for number, item in enumerate(work, start=1):
            found.append(_examine_one(item))
            progress(Progress("reading", number, total, item[0].name))
        return found
    with concurrent.futures.ProcessPoolExecutor(
        max_workers=min(workers, total), mp_context=multiprocessing.get_context("spawn")
    ) as pool:
        found = []
        for number, seen in enumerate(pool.map(_examine_one, work, chunksize=2), start=1):
            found.append(seen)
            progress(Progress("reading", number, total, seen.name))
        return found


def _try_stat_and_hash(path: Path) -> Optional[Prehashed]:
    try:
        return _stat_and_hash(path)
    except OSError:
        return None


def _examine_with_known(
    box: Box,
    files: list[Path],
    workers: int,
    progress: Callable[[Progress], None],
    ocr: Optional[Mapping[str, Any]] = None,
) -> list[Examined]:
    """Hash candidates once, skip PyMuPDF/OCR on sources already recorded in `master.sqlite`, and
    examine only new/unreadable files in original order."""
    if not files:
        return []
    if workers > 1 and len(files) > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(workers, len(files))) as pool:
            hashed = list(pool.map(_try_stat_and_hash, files))
    else:
        hashed = [_try_stat_and_hash(file) for file in files]
    prehashed: dict[Path, Prehashed] = {
        file: value for file, value in zip(files, hashed) if value is not None
    }
    known_ids: dict[str, str] = {}
    if box.master_path.exists() and prehashed:
        from caixa.documents import records

        with box.master(read_only=True) as master:
            known_ids = records.find_by_sources(master, (v[0] for v in prehashed.values()))
    known_examined: dict[int, Examined] = {}
    unknown_files: list[Path] = []
    for index, file in enumerate(files):
        info = prehashed.get(file)
        if info is not None and info[0] in known_ids:
            sha256, size, modified, stat_sig = info
            known_examined[index] = Examined(
                str(file),
                sha256=sha256,
                size=size,
                modified=modified,
                stat_sig=stat_sig,
            )
        else:
            unknown_files.append(file)
    if not unknown_files:
        progress(Progress("reading", len(files), len(files), files[-1].name))
        return [known_examined[i] for i in range(len(files))]
    examined_unknown = iter(
        _examine_all(unknown_files, workers, progress, ocr, prehashed=prehashed)
    )
    return [
        known_examined[i] if i in known_examined else next(examined_unknown)
        for i in range(len(files))
    ]


def _named(files: list[Path]) -> tuple[list[Path], dict[str, list[str]]]:
    """The files named the organized way (`organized.read_strict`), and why each of the others is not:
    `{reason: [file names]}`."""
    from caixa.documents.organized import read_strict

    keep: list[Path] = []
    skipped: dict[str, list[str]] = {}
    for file in files:
        name, why = read_strict(file.name)
        if name is not None:
            keep.append(file)
        else:
            skipped.setdefault(str(why), []).append(file.name)
    return keep, skipped


def _skipped_lines(skipped: dict[str, list[str]], most: int = 3) -> list[str]:
    return [
        f"{_plural(len(names), 'PDF', 'PDFs')} skipped, left where they are: {why} "
        f"(for example {', '.join(sorted(names)[:most])})"
        for why, names in sorted(skipped.items(), key=lambda item: -len(item[1]))
    ]


def _clear_tags(box: Box) -> None:
    """Before an organized import: the tags a model made, and every tag nothing uses (the starter
    set too), go; the tags of the file names are the only ones made."""
    with box.master() as master:
        db = master.connection
        db.execute("DELETE FROM document_tags WHERE source = 'ai_inference'")
        db.execute("DELETE FROM tags WHERE name NOT IN (SELECT tag FROM document_tags)")
        master.commit()


def _stopped(stage: str, error: Exception, command: str) -> str:
    return (
        f"{stage} stopped ({type(error).__name__}: {error}). The documents are filed; "
        f"caixa documents {command} carries on, and the job's log has the details."
    )


def _plural(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


class PdfCollector:
    info = CollectorInfo(
        id=COLLECTOR,
        name="PDF documents",
        platform="Any",
        inputs=("file", "folder", "zip"),
        how_to_export=(
            "Choose a PDF, a folder of PDFs (the folders inside it are searched too) or a .zip of "
            "them, such as your Downloads folder or a folder of scans. The files stay where they "
            "are: Caixa files a copy of each in the box's Documents/PDF folder, with its text "
            "made searchable, and never changes or moves the originals (unless you say your PDFs "
            "are organized: then each is deleted from its folder once it is filed)."
        ),
        options_schema=OPTIONS_SCHEMA,
    )

    def locate(self, source: Path, workdir: Path) -> list[Path]:
        def find(folder: Path) -> list[Path]:
            return [
                p
                for p in folder.rglob("*")
                if p.is_file()
                and p.suffix.lower() == ".pdf"
                and not inputs._is_system(p, folder)  # noqa: SLF001 (the inputs' own rule)
            ]

        return inputs.resolve(
            source,
            find,
            workdir,
            expects="PDF files (.pdf), on their own or in a folder or a .zip",
        )

    def _workers(self, box: Optional[Box], options: Mapping[str, Any]) -> int:
        if options.get("workers"):
            return int(options["workers"])
        if box is None:
            return 1
        from caixa import settings

        return int(settings.load(box)["workers"])

    def _workdir(self, box: Optional[Box], source: Path) -> Path:
        if box is not None:
            return box.work_dir("documents") / "unpacked"
        return source.parent / ".caixa-unpacked"

    def preview(
        self,
        source: Path,
        options: Mapping[str, Any],
        box: Optional[Box] = None,
        progress: Optional[Callable[[Progress], None]] = None,
    ) -> Preview:
        requirements.check("read PDFs")
        files = self.locate(source, self._workdir(box, source))
        skipped: dict[str, list[str]] = {}
        if options.get("organized_only"):
            files, skipped = _named(files)
        seen = _examine_all(files, self._workers(box, options), progress or (lambda step: None))
        known: set[str] = set()
        if box is not None and box.master_path.exists():
            from caixa.documents import records

            with box.master(read_only=True) as master:
                known = set(records.find_by_sources(master, (s.sha256 for s in seen if s.sha256)))
        new: dict[str, Examined] = {}
        already, copies, locked, unreadable = 0, 0, 0, []
        for one in seen:
            if one.error:
                unreadable.append(f"{one.name}: {one.error}")
            elif one.sha256 in known:
                already += 1
            elif one.sha256 in new:
                copies += 1
            else:
                new[one.sha256] = one
                locked += one.locked
        pages = sum(one.pages or 0 for one in new.values())
        size = sum(one.size for one in new.values())
        ocr = sum(one.ocr_pages for one in new.values())
        warnings = [
            f"{_plural(len(new), 'new document', 'new documents')}, "
            f"{_plural(pages, 'page', 'pages')}, {size / 1_000_000:.1f} MB",
        ]
        if options.get("organized_only"):
            warnings.append(
                "Organized PDFs only: each is filed by the date, author and tags in its name, "
                "with no OCR and no model, and DELETED from its folder once it is filed "
                "(one inside a .zip stays)"
            )
            warnings += _skipped_lines(skipped)
        elif ocr:
            warnings.append(
                f"{_plural(ocr, 'page may', 'pages may')} need OCR (scanned, or text that "
                "cannot be read)"
            )
        if already:
            warnings.append(f"{_plural(already, 'file', 'files')} already in the box")
        if copies:
            warnings.append(f"{_plural(copies, 'copy', 'copies')} of a file found twice")
        if locked:
            warnings.append(f"{locked} locked with a password (kept, to be opened with it)")
        warnings += [f"Cannot be read, left where it is: {line}" for line in unreadable]
        return Preview(items=len(new), warnings=warnings)

    def run(
        self,
        box: Box,
        source: Path,
        options: Mapping[str, Any],
        progress: Callable[[Progress], None],
    ) -> RunResult:
        from caixa.documents.importing import import_examined

        from caixa import settings

        requirements.check("read PDFs")
        workdir = self._workdir(box, source)
        files = self.locate(source, workdir)
        if options.get("organized_only"):
            return self._run_named(box, source, files, options, progress)
        saved = settings.load(box)
        ocr = {
            "enabled": bool(saved.get("documents.ocr", True)),
            "languages": str(saved.get("documents.ocr_languages") or "eng"),
            "workdir": str(box.work_dir("documents") / "ocr"),
        }
        workers = self._workers(box, options)
        log = session_log.current()
        log.event(
            "locate", "found", message=f"{len(files)} PDF files in {source}", files=len(files),
            workers=workers, ocr=ocr["enabled"], languages=ocr["languages"],
        )  # fmt: skip
        with log.stage("examine"):
            seen = _examine_with_known(box, files, workers, progress, ocr)
        with log.stage("file"):
            result = import_examined(
                box, source, seen, progress, FORMAT, workdir,
                organized=bool(options.get("organized")),
            )  # fmt: skip
        # Every document is filed and committed by now: a later stage that fails costs only
        # itself (a warning says how to carry on), and the pages are still drawn.
        try:
            with log.stage("read"):
                self._read(box, result, progress)
        except Cancelled:
            raise
        except Exception as error:
            traceback.print_exc()
            log.error("read", error)
            result.warnings.append(_stopped("Reading by a model", error, "enrich"))
        try:
            with log.stage("embed"):
                self._embed(box, result, progress)
        except Cancelled:
            raise
        except Exception as error:
            traceback.print_exc()
            log.error("embed", error)
            result.warnings.append(_stopped("Embedding for search by meaning", error, "embed"))
        from caixa.documents.pages import draw_documents

        progress(Progress("rendering", message="Drawing the document pages"))
        with log.stage("draw"):
            result.pages += len(draw_documents(box).written)
        return result

    def _run_named(
        self,
        box: Box,
        source: Path,
        files: list[Path],
        options: Mapping[str, Any],
        progress: Callable[[Progress], None],
    ) -> RunResult:
        """An import of the owner's organized PDFs (`organized_only`): only those named with a date in
        brackets, (YYYY), (YYYY-MM) or (YYYY-MM-DD), and an author in brackets after it; each filed by its name
        (the date, the author and the tags as written), with no OCR and no model, and then deleted from
        where it was found. The others stay where they are, and are told."""
        from caixa.documents.importing import import_examined
        from caixa.documents.pages import draw_documents

        keep, skipped = _named(files)
        workers = self._workers(box, options)
        log = session_log.current()
        log.event(
            "locate", "found", message=f"{len(files)} PDF files in {source}, {len(keep)} organized",
            files=len(files), organized=len(keep), workers=workers, ocr=False,
        )  # fmt: skip
        _clear_tags(box)
        with log.stage("examine"):
            seen = _examine_with_known(box, keep, workers, progress)  # (no OCR)
        with log.stage("file"):
            result = import_examined(
                box, source, seen, progress, FORMAT, self._workdir(box, source),
                organized=True, named_only=True,
                remove_originals=True,
            )  # fmt: skip
        result.warnings += _skipped_lines(skipped)
        if result.originals_removed:
            result.warnings.append(
                f"{_plural(result.originals_removed, 'original', 'originals')} deleted from "
                "where found, now that each is in the box. This import cannot be undone."
            )
        progress(Progress("rendering", message="Drawing the document pages"))
        with log.stage("draw"):
            result.pages += len(draw_documents(box).written)
        return result

    @staticmethod
    def _read(box: Box, result: RunResult, progress: Callable[[Progress], None]) -> None:
        from caixa.documents import enrich

        read = enrich.enrich_documents(box, progress=progress)  # the documents still waiting
        result.moved += [tuple(pair) for pair in read.get("moved", [])]
        if read.get("reason") and read.get("waiting"):
            result.warnings.append(
                f"{read['waiting']} documents were not read by a model: {read['message']} "
                "They can be read later (caixa documents enrich)."
            )

    @staticmethod
    def _embed(box: Box, result: RunResult, progress: Callable[[Progress], None]) -> None:
        from caixa import settings
        from caixa.documents import embeddings

        if not embeddings.model_name(settings.load(box)):  # no search by meaning
            return
        embedded = embeddings.embed_documents(box, progress=progress)
        if embedded.get("reason"):
            result.warnings.append(f"Documents were not embedded: {embedded['message']}")
        elif embedded.get("failed"):
            result.warnings.append(
                f"{embedded['failed']} documents could not be embedded; "
                "caixa documents embed tries again."
            )


def collectors() -> list[PdfCollector]:
    return [PdfCollector()]


__all__ = ["COLLECTOR", "Examined", "FORMAT", "PdfCollector", "collectors", "examine"]
