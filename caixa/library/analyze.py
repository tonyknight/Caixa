"""Analysing a library's leftovers (PDF-Maintenance R10): for each, a proposed name with its evidence.

For every leftover the scan found (`library.scan`) that has no proposal yet (or whose file changed since), a worker
reads the file (PyMuPDF; a scan is OCR'd into the sidecar's own working folder, and that copy is removed at once),
reads its name kindly (`names.read`), finds the dates written on its pages and, when a local model is set, asks
it what the document says, then composes a proposal (`propose.compose`) and the sidecar keeps it, in the state
`proposed`. Nothing is applied: the library file is only read, and its SHA-256 is kept for the rename to check.

What is kept is names, short quotes (at most 80 characters, with their page) and numbers: never the page text, and
never in a log. A model on the internet is never asked; the model's answers count only where their quotes were
found on the page they cite; tags come only from the name. The work is boxed like R2 (`Limits`), shared among
`Workers` processes with the sidecar written on this thread, and resumes where it left off.
"""

from __future__ import annotations

import shutil
import time
from pathlib import Path
from typing import Any, Callable, Iterator, Optional

from caixa import settings
from caixa.box import Box
from caixa.collectors.base import Progress
from caixa.documents.limits import Limits
from caixa.library import names, propose
from caixa.library.scan import LibraryError
from caixa.library.store import Library
from caixa.parallel import in_parallel

Item = tuple[int, str, dict[str, Any]]


def _model(values: dict[str, Any], use: bool) -> tuple[Any, Optional[dict[str, Any]], str]:
    """The client to ask, its info, and `off` / `no_model` / `remote` / `unavailable` / `endpoint` / `apple`: why
    there is none, or which provider there is (a model on the internet is refused)."""
    from caixa.documents import enrich

    if not use:
        return None, None, "off"
    try:
        client, info = enrich.provider(values)
    except enrich.EnrichUnavailable as why:
        return None, None, why.reason
    return client, info, str(info["provider"])


def _tidy(seen: Any, workdir: Path) -> None:
    """Remove what OCR left in the working folder: nothing of the library's is kept there."""
    done = seen.ocr or {}
    if done.get("output"):
        Path(done["output"]).unlink(missing_ok=True)
    if seen.sha256:
        shutil.rmtree(workdir.parent / "failed" / seen.sha256, ignore_errors=True)


def _read(item: Item) -> dict[str, Any]:
    """One leftover read and composed (in a worker: only plain values go back, never page text)."""
    from caixa.collectors.pdfImport import examine
    from caixa.documents import enrich, evidence
    from caixa.documents.evidence import read_properties
    from chattr.translation import TranslationError

    file_id, path, options = item
    began = time.monotonic()
    seen = examine(Path(path), ocr=options["ocr"])
    if options["ocr"]:
        _tidy(seen, Path(options["ocr"]["workdir"]))
    texts: dict[int, str] = {}
    origin: dict[int, str] = {}
    if not seen.error and not seen.locked:
        done = (seen.ocr or {}).get("texts") or {}
        for page in seen.inspection:
            number = int(page["number"])
            texts[number] = str(done.get(number, done.get(str(number), page["text"])) or "")
            origin[number] = "ocr" if (number in done or str(number) in done) else "pdf"
    reading = names.read(Path(path).name, options["identities"], options.get("order"))
    days = evidence.text_dates((n, texts[n], origin[n]) for n in sorted(texts))
    title = read_properties(seen.properties).title
    answer: Optional[dict[str, Any]] = None
    model_note: Optional[str] = None
    if options["values"] is not None and texts:
        client, info, _ = _model(options["values"], True)
        if client is not None and info is not None:
            document = enrich.DocumentInput(
                filename=Path(path).name, properties=dict(seen.properties), pages=sorted(texts.items()),
                page_count=int(seen.pages or len(texts)), authors=sorted(set(options["identities"].values())),
            )  # fmt: skip
            try:
                found = enrich.read(client, document, int(info["budget"]))
                answer = found.answer if found.ok else None
                model_note = None if found.ok else "the local model's answer could not be used"
            except TranslationError:
                model_note = "the local model could not be reached"
            finally:
                enrich.close(client)
    props = read_properties(seen.properties)
    proposal = propose.compose(
        reading, days, answer, title, frozenset(options["identities"].values()), {"author": props.author, "created": props.created}
    )  # fmt: skip
    result = propose_to_dict(proposal)
    if seen.error or seen.locked:
        why = seen.error or "it needs a password"
        result["evidence"].append({"part": "file", "source": "file", "quote": None, "page": None, "note": f"the file could not be read: {why}"})  # fmt: skip
    if model_note:
        result["evidence"].append({"part": "model", "source": "model", "quote": None, "page": None, "note": model_note})
    return {
        "file_id": file_id, "proposal": result, "sha256": seen.sha256 or None, "ocr": bool(
            seen.ocr and seen.ocr.get("texts")), "model": answer is not None,
        "unreadable": bool(seen.error or seen.locked), "seconds": round(time.monotonic() - began, 2),
    }  # fmt: skip


def propose_to_dict(proposal: propose.Proposal) -> dict[str, Any]:
    return {"name": proposal.name, "parts": proposal.parts, "evidence": list(proposal.evidence),
            "confidence": proposal.confidence, "missing": proposal.missing}  # fmt: skip


def analyze(
    box: Box,
    folder: Optional[Path] = None,
    progress: Callable[[Progress], None] = lambda step: None,
    limits: Optional[Limits] = None,
    redo: bool = False,
    model: bool = True,
    ocr: bool = True,
) -> dict[str, Any]:
    """Analyse the leftovers of `folder` (every scanned folder when none) that need it, or all with `redo`.

    Returns `analyzed`, `confident` (no part missing), `unreadable`, `ocr` (files read by OCR), `model` (the provider
    asked, or why none was), and `done`, `remaining`, `stopped_by` (as the other time-boxed jobs).
    `LibraryError` when `folder` was never scanned."""
    limits = limits or Limits()
    limits.start()
    values = settings.load(box)
    client, _, kind = _model(values, model)  # (which model there is: each worker asks it for itself)
    if client is not None:
        from caixa.documents import enrich

        enrich.close(client)
    options = {
        "ocr": (
            {"enabled": True, "languages": str(values.get("documents.ocr_languages") or "eng"),
             "workdir": str(box.work_dir("library") / "ocr"),
             "validate": False, "restore_metadata": False}
            if ocr else None
        ),
        "identities": names.identity_names(box),
        "values": values if kind in ("endpoint", "apple") else None,
    }  # fmt: skip
    if options["ocr"]:
        Path(options["ocr"]["workdir"]).mkdir(parents=True, exist_ok=True)
    result: dict[str, Any] = {"analyzed": 0, "confident": 0, "unreadable": 0, "ocr": 0, "model": kind}
    workers = max(1, int(values.get("workers") or 1))
    with Library.open(box) as library:
        folder_id: Optional[int] = None
        if folder is not None:
            resolved = str(Path(folder).expanduser().resolve())
            known = {f["path"]: f["id"] for f in library.folders()}
            if resolved not in known:
                raise LibraryError(f"{resolved} has not been scanned: scan it first.")
            folder_id = known[resolved]
        chosen = library.to_analyze(folder_id, redo)
        setting = str(values.get("documents.date_order") or "auto")  # (how this folder writes 04182024: told, or learned from its names)
        options["order"] = setting if setting in ("mdy", "dmy") else names.date_order(
            [str(f["name"]) for f in (library.files(folder_id, limit=1_000_000) if folder_id is not None else chosen)]
        )
        stamps = {int(f["id"]): (int(f["size"]), int(f["mtime_ns"])) for f in chosen}
        total = len(chosen)
        progress(Progress("analyzing", 0, total, f"Reading {total} PDFs"))

        def items() -> Iterator[Item]:
            for found in chosen:
                yield int(found["id"]), str(found["path"]), options

        def save(item: Item, future: Any) -> None:
            seen = future.result()
            size, mtime = stamps[item[0]]
            library.put_proposal(item[0], seen["proposal"], size, mtime)
            if seen["sha256"]:
                library.set_hash(item[0], seen["sha256"])
            result["analyzed"] += 1
            result["confident"] += 0 if seen["proposal"]["missing"] else 1
            result["unreadable"] += int(seen["unreadable"])
            result["ocr"] += int(seen["ocr"])
            library.db.commit()
            progress(Progress("analyzing", result["analyzed"], total, Path(item[1]).name))

        in_parallel(limits.draw(items()), _read, save, workers=workers, processes=True, stop=limits.reached)
    return {**result, **limits.outcome(total)}


def look(
    box: Box,
    folder: Path,
    progress: Callable[[Progress], None] = lambda step: None,
    limits: Optional[Limits] = None,
    redo: bool = False,
    model: bool = True,
    ocr: bool = True,
) -> dict[str, Any]:
    """Scan `folder` and propose a name for each leftover that has none, as one run (R21): what `analyze` returns,
    with `scan` (what the scan found) and the `ready` and `leftover` counts after it. Looking again after files were
    renamed by hand finds them (they are ready now) and proposes only for what still has no proposal."""
    from caixa.library.scan import scan

    scanned = scan(box, folder, progress)
    found = analyze(box, folder, progress, limits, redo, model, ocr)
    return {**found, "scan": scanned, "ready": scanned["ready"], "leftover": scanned["leftover"]}


__all__ = ["analyze", "look"]
