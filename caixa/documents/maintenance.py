"""What OCR and a local model could still add to the documents in a box, what it would cost, and how
ready the box is for Phase 2 (PDF-Maintenance, R1 and R5). It only reads the master.

- **Text** candidates: documents whose OCR never ran, failed, was partial, or left the unchanged copy
  (`ocr_status` needs_ocr, failed, partial; `validation_status` unchanged_copy). Their pages are those
  classed needs_ocr or broken_text, or a poor OCR layer.
- **Reading** candidates: an organized document (`named_only`) with no `enrich` run yet (it can be read
  advisorily, never changing its name), and an ordinary one whose `ai_status` is pending, processing,
  failed or needs_review. Documents that cannot be read (locked, a probable duplicate) are left out.
- **Estimates** rest on the seconds earlier `ocr`, `reprocess` and `enrich` runs recorded (the median
  per page and per document), and on `DEFAULT_*` before any run has been measured.
- **Groups** (`groups`) say who needs OCR (`text`), a summary (`summary`) or an embedding (`embed`): one row per
  identity with its documents, pages and the seconds a run would take, and the same divided by the Workers
  setting, which every run uses. `item_ids` gives the documents of the identities chosen.
- A filter narrows either queue: a range of years, an identity (the author's name), a category key
  (family, friends, business, acquaintance, unassigned, unrecognized), a tag, or item ids.
"""

from __future__ import annotations

import json
import statistics
from typing import Any, Optional, Sequence

from caixa import settings
from caixa.box import Box

DEFAULT_SECONDS_PER_PAGE = 6.0
DEFAULT_SECONDS_PER_DOCUMENT = 25.0
#: How many candidates a call lists (the totals count them all).
LISTED = 200
QUEUES = ("text", "reading")
#: What a document can be given later: OCR, a summary, or the passages' embeddings.
TASKS = ("text", "summary", "embed")
#: A guess until runs are measured (embedding is quick).
DEFAULT_SECONDS_PER_EMBED = 2.0
#: The review reasons that keep a document from being read at all (see `enrich.UNREADABLE`).
_UNREADABLE = ("locked", "probable_duplicate")


def _median(values: Sequence[float], default: float) -> float:
    return float(statistics.median(values)) if values else default


def _basis(master: Any) -> dict[str, Any]:
    """The seconds per page of OCR and per document of reading that earlier runs measured."""
    per_page: list[float] = []
    per_document: list[float] = []
    for stage, report in master.connection.execute(
        "SELECT stage, report FROM document_runs WHERE stage IN ('ocr', 'reprocess', 'enrich') AND report IS NOT NULL"
    ):
        try:
            said = json.loads(report)
        except ValueError:
            continue
        seconds = float(said.get("seconds") or 0)
        if seconds <= 0:
            continue
        if stage == "enrich":
            per_document.append(seconds)
        elif int(said.get("pages") or 0) > 0:
            per_page.append(seconds / int(said["pages"]))
    return {
        "per_page": _median(per_page, DEFAULT_SECONDS_PER_PAGE),
        "per_document": _median(per_document, DEFAULT_SECONDS_PER_DOCUMENT),
        "measured": {"ocr": len(per_page), "enrich": len(per_document)},
    }


def _category(key: Optional[str], has_identity: bool) -> str:
    if not has_identity:
        return "unrecognized"
    return key or "unassigned"


def _rows(master: Any) -> list[dict[str, Any]]:
    """Every document with what both queues need to know of it."""
    rows = master.connection.execute(
        "SELECT d.item_id, d.original_filename, d.title, d.date, d.ocr_status, d.validation_status, d.ai_status, "
        "d.review, d.pages, a.name AS author, a.person_id AS person, p.category AS category, "
        "COALESCE(gp.ocr_pages, 0) AS ocr_pages, "
        "COALESCE(gp.characters, 0) AS characters, "
        "d.summary AS summary, "
        "CASE WHEN ch.item_id IS NOT NULL THEN 1 ELSE 0 END AS embedded, "
        "CASE WHEN df.item_id IS NOT NULL THEN 1 ELSE 0 END AS named, "
        "CASE WHEN dr.item_id IS NOT NULL THEN 1 ELSE 0 END AS read, "
        "dt.tags AS tags "
        "FROM documents d LEFT JOIN authors a ON a.id = d.author_id LEFT JOIN people p ON p.id = a.person_id "
        "LEFT JOIN ("
        "  SELECT item_id, "
        "    SUM(CASE WHEN class IN ('needs_ocr', 'broken_text') OR json_extract(quality, '$.poor') = 1 THEN 1 ELSE 0 END) AS ocr_pages, "
        "    COALESCE(SUM(LENGTH(text)), 0) AS characters "
        "  FROM document_pages GROUP BY item_id"
        ") gp ON gp.item_id = d.item_id "
        "LEFT JOIN (SELECT DISTINCT item_id FROM chunks WHERE embedding IS NOT NULL) ch ON ch.item_id = d.item_id "
        "LEFT JOIN (SELECT DISTINCT item_id FROM document_fields WHERE field = 'named_only') df ON df.item_id = d.item_id "
        "LEFT JOIN (SELECT DISTINCT item_id FROM document_runs WHERE stage = 'enrich') dr ON dr.item_id = d.item_id "
        "LEFT JOIN (SELECT item_id, GROUP_CONCAT(tag, '|') AS tags FROM document_tags GROUP BY item_id) dt ON dt.item_id = d.item_id "
        "ORDER BY d.date IS NULL, d.date DESC, d.title"
    ).fetchall()
    found = []
    for row in rows:
        data = dict(row)
        data["review"] = json.loads(data["review"] or "[]")
        data["tags"] = [t for t in (data["tags"] or "").split("|") if t]
        data["year"] = str(data["date"] or "")[:4] if str(data["date"] or "")[:4].isdigit() else ""
        data["category_key"] = _category(data["category"], data["person"] is not None)
        found.append(data)
    return found


def _why_text(row: dict[str, Any]) -> Optional[str]:
    status, checked = row["ocr_status"], row["validation_status"]
    if status == "failed":
        return "OCR failed; the unchanged copy is kept"
    if status == "partial":
        return "OCR read only some pages"
    if status == "needs_ocr":
        return "needs OCR (scanned pages, not yet read)"
    if checked == "unchanged_copy":
        return "OCR's file failed its checks; the unchanged copy is kept"
    return None


def _why_reading(row: dict[str, Any]) -> Optional[str]:
    if any(reason in _UNREADABLE for reason in row["review"]):
        return None
    if row["named"]:
        return None if row["read"] else "organized: not read yet (advisory, the name is kept)"
    return {
        "pending": "not read by a model yet",
        "processing": "not read by a model yet (a run was interrupted)",
        "failed": "the model failed on it",
        "needs_review": "the model's answer needs another reading",
    }.get(row["ai_status"])


def _keeps(
    row: dict[str, Any],
    years: Optional[tuple[int, int]],
    identity_cf: Optional[str],
    category: Optional[str],
    tag_cf: Optional[str],
    item_id_set: Optional[set[str]],
    identities_cf: Optional[set[str]] = None,
) -> bool:
    if item_id_set is not None and row["item_id"] not in item_id_set:
        return False
    if identities_cf is not None and (row["author"] or "").casefold() not in identities_cf:
        return False  # ("" is the documents with no identity)
    if years is not None and not (row["year"] and years[0] <= int(row["year"]) <= years[1]):
        return False
    if identity_cf is not None and (row["author"] or "").casefold() != identity_cf:
        return False
    if category is not None and row["category_key"] != category:
        return False
    if tag_cf is not None and not any(t.casefold() == tag_cf for t in row["tags"]):
        return False
    return True


def candidates(
    box: Box,
    queue: str,
    *,
    years: Optional[tuple[int, int]] = None,
    identity: Optional[str] = None,
    category: Optional[str] = None,
    tag: Optional[str] = None,
    item_ids: Optional[Sequence[str]] = None,
    limit: int = LISTED,
    identities: Optional[Sequence[str]] = None,
) -> dict[str, Any]:
    """The documents `queue` (`text` or `reading`) could still be run on, under a filter: each with its
    pages, characters and why; the totals over all of them; and the seconds a run would take."""
    if queue not in QUEUES:
        raise ValueError(f"The queue is one of {', '.join(QUEUES)}, not '{queue}'.")
    with box.master(read_only=True) as master:
        basis = _basis(master)
        rows = _rows(master)
    identity_cf = identity.casefold() if identity is not None else None
    tag_cf = tag.casefold() if tag is not None else None
    item_id_set = set(item_ids) if item_ids is not None else None
    identities_cf = {i.casefold() for i in identities} if identities is not None else None
    chosen = []
    for row in rows:
        why = _why_text(row) if queue == "text" else _why_reading(row)
        if why is None or not _keeps(
            row, years, identity_cf, category, tag_cf, item_id_set, identities_cf
        ):
            continue
        pages = (row["ocr_pages"] or row["pages"] or 0) if queue == "text" else int(row["pages"] or 0)
        chosen.append({
            "item_id": row["item_id"], "filename": row["original_filename"], "title": row["title"],
            "identity": row["author"] or "", "category": row["category_key"], "year": row["year"],
            "pages": int(pages), "characters": int(row["characters"] or 0), "why": why,
            "organized": bool(row["named"]),
        })  # fmt: skip
    pages = sum(c["pages"] for c in chosen)
    seconds = pages * basis["per_page"] if queue == "text" else len(chosen) * basis["per_document"]
    return {
        "queue": queue,
        "candidates": chosen[: max(0, limit)],
        "totals": {
            "documents": len(chosen), "pages": pages,
            "characters": sum(c["characters"] for c in chosen), "seconds": float(seconds),
            "organized": sum(1 for c in chosen if c["organized"]),
        },
        "basis": basis,
    }  # fmt: skip


def _needs(row: dict[str, Any], task: str) -> Optional[tuple[str, int]]:
    """Why a document needs `task` and the pages it would take, or None when it does not."""
    if task == "text":
        why = _why_text(row)
        return None if why is None else (why, int(row["ocr_pages"] or row["pages"] or 0))
    if not row["characters"]:
        return None  # (nothing to summarise or embed until it has text)
    if task == "summary":
        if any(reason in _UNREADABLE for reason in row["review"]):
            return None  # (a model cannot read a locked file or a probable duplicate)
        return None if (row["summary"] or "").strip() else ("has no summary", int(row["pages"] or 0))
    return None if row["embedded"] else ("cannot be found by meaning yet", int(row["pages"] or 0))


def _wanted(
    box: Box, task: str, identities: Optional[Sequence[str]], item_ids: Optional[Sequence[str]] = None
) -> tuple[list[tuple[dict[str, Any], int]], dict[str, Any]]:
    if task not in TASKS:
        raise ValueError(f"The task is one of {', '.join(TASKS)}, not '{task}'.")
    with box.master(read_only=True) as master:
        basis = _basis(master)
        rows = _rows(master)
    item_id_set = set(item_ids) if item_ids is not None else None
    identities_cf = {i.casefold() for i in identities} if identities is not None else None
    chosen = []
    for row in rows:
        need = _needs(row, task)
        if need is not None and _keeps(row, None, None, None, None, item_id_set, identities_cf):
            chosen.append((row, need[1]))
    return chosen, basis


def _seconds(task: str, documents: int, pages: int, basis: dict[str, Any]) -> float:
    if task == "text":
        return float(pages * basis["per_page"])
    return float(documents * (basis["per_document"] if task == "summary" else DEFAULT_SECONDS_PER_EMBED))


def groups(box: Box, task: str, identities: Optional[Sequence[str]] = None) -> dict[str, Any]:
    """Who needs `task` (`text`, `summary` or `embed`): one group per identity (`""` for the documents with
    none), biggest first, each with its `documents`, `pages`, `seconds` and `seconds_with_workers` (the same
    divided by the Workers setting), and the `totals`, the `workers` and the `basis` of the estimates."""
    chosen, basis = _wanted(box, task, identities)
    workers = max(1, int(settings.load(box).get("workers") or 1))
    found: dict[str, dict[str, Any]] = {}
    for row, pages in chosen:
        name = row["author"] or ""
        one = found.setdefault(name, {"identity": name, "category": row["category_key"], "documents": 0, "pages": 0})
        one["documents"] += 1
        one["pages"] += pages
    rows = sorted(found.values(), key=lambda g: (-g["documents"], g["identity"]))
    for one in rows:
        one["seconds"] = _seconds(task, one["documents"], one["pages"], basis)
        one["seconds_with_workers"] = one["seconds"] / workers
    documents, pages = sum(g["documents"] for g in rows), sum(g["pages"] for g in rows)
    seconds = _seconds(task, documents, pages, basis)
    return {
        "task": task, "groups": rows, "workers": workers, "basis": basis,
        "totals": {"documents": documents, "pages": pages, "seconds": seconds, "seconds_with_workers": seconds / workers},
    }  # fmt: skip


def item_ids(
    box: Box, task: str, identities: Optional[Sequence[str]] = None, only: Optional[Sequence[str]] = None
) -> list[str]:
    """The documents that need `task`, of these identities (every one when none are named; `""` is those with
    no identity), and among `only` when given."""
    return [row["item_id"] for row, _ in _wanted(box, task, identities, only)[0]]


def readiness(box: Box) -> dict[str, Any]:
    """How much of the box Phase 2 can already use: documents with text, with a summary, with embeddings."""
    with box.master(read_only=True) as master:
        db = master.connection
        count = lambda sql: int(db.execute(sql).fetchone()[0])  # noqa: E731
        return {
            "documents": count("SELECT COUNT(*) FROM documents"),
            "with_text": count(
                "SELECT COUNT(DISTINCT item_id) FROM document_pages WHERE TRIM(text) <> ''"
            ),
            "with_summary": count("SELECT COUNT(*) FROM documents WHERE summary IS NOT NULL AND TRIM(summary) <> ''"),
            "with_embeddings": count("SELECT COUNT(DISTINCT item_id) FROM chunks"),
        }


def value(box: Box) -> dict[str, Any]:
    """What reading organized documents with a model was worth: for the documents it has read advisorily,
    how often its date (`model_date`) and author (`model_author`) agree with the name's (a date agrees
    when it is the same or a coarser or finer form of it; an author when it is the same name, or one
    contains the other as words), and the disagreements to look at. Names and dates only, no page text."""
    from caixa.documents.organized import compatible
    from caixa.documents.reconcile import _same_author

    told: dict[str, Any] = {"read": 0, "date": {"agree": 0, "of": 0}, "author": {"agree": 0, "of": 0}, "disagreements": []}
    with box.master(read_only=True) as master:
        rows = master.connection.execute(
            "SELECT d.item_id, d.original_filename, d.date, a.name AS author, "
            "(SELECT value FROM document_fields f WHERE f.item_id = d.item_id AND f.field = 'model_date' LIMIT 1) AS model_date, "
            "(SELECT value FROM document_fields f WHERE f.item_id = d.item_id AND f.field = 'model_author' LIMIT 1) AS model_author "
            "FROM documents d LEFT JOIN authors a ON a.id = d.author_id "
            "WHERE EXISTS (SELECT 1 FROM document_fields f WHERE f.item_id = d.item_id "
            "AND f.field IN ('model_date', 'model_author')) ORDER BY d.original_filename"
        ).fetchall()
    for row in rows:
        told["read"] += 1
        if row["model_date"] and row["date"]:
            told["date"]["of"] += 1
            if compatible(str(row["date"]), str(row["model_date"])):
                told["date"]["agree"] += 1
            else:
                told["disagreements"].append({"item_id": row["item_id"], "filename": row["original_filename"],
                                              "field": "date", "name": row["date"], "model": row["model_date"]})  # fmt: skip
        if row["model_author"] and row["author"]:
            told["author"]["of"] += 1
            if _same_author(str(row["author"]), str(row["model_author"])):
                told["author"]["agree"] += 1
            else:
                told["disagreements"].append({"item_id": row["item_id"], "filename": row["original_filename"],
                                              "field": "author", "name": row["author"], "model": row["model_author"]})  # fmt: skip
    return told


def tools(box: Box) -> dict[str, Any]:
    """What a run could use here: whether OCR is ready (OCRmyPDF and Tesseract, their versions and
    languages, or what is missing and how to get it) and whether a model on this computer can be used
    (which, or why not)."""
    from caixa import settings
    from caixa.documents import enrich
    from caixa.documents.pdf import ocr

    found = ocr.tools()
    done: dict[str, Any] = {
        "ocr": {
            "ready": bool(found.ready), "versions": dict(found.versions),
            "languages": list(found.languages), "missing": list(found.missing),
            "advice": "" if found.ready else ocr.ADVICE,
        }
    }
    try:
        client, info = enrich.provider(settings.load(box))
    except enrich.EnrichUnavailable as unavailable:
        done["model"] = {"available": False, "reason": unavailable.reason, "message": unavailable.message}
    else:
        enrich.close(client)
        done["model"] = {"available": True, "provider": info["provider"], "model": info["model"]}
    return done


__all__ = ["DEFAULT_SECONDS_PER_DOCUMENT", "DEFAULT_SECONDS_PER_PAGE", "QUEUES", "candidates", "readiness", "tools", "value"]
