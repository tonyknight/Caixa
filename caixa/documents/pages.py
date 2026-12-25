"""The documents' page, drawn by Caixa with its own templates on Chattr's base (the same Nord look,
light and dark).

    Documents/PDF/PDF.html                  every document, as a row (see `caixa.documents.view`)
    Documents/PDF/.data/documents-<n>.js    the rows past the page's first screen

The files stay filed by year and author on disk (`Documents/PDF/<YYYY>/<Author>/`), but no page is
drawn for an author: a row says what is known about its document (title, date at its precision,
identity and its category, tags, what needs a look) and opens the PDF over the page (`document.js`),
or links to it without scripts; Correct, served and not read-only, opens a form for it.

`draw_documents` writes the page only if its content changed, removes the pages that are no longer
wanted (the author pages an earlier version drew), and remembers what it wrote
(`.caixa/documents-pages.json`) so reset and undo find them.
"""

from __future__ import annotations

import calendar
import json
import os
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Optional
from urllib.parse import quote

from caixa import session_log
from caixa.box import Box
from caixa.documents import records
from caixa.documents.archive import DOCUMENTS
from caixa.documents.evidence import TYPE_LABELS

TEMPLATES = Path(__file__).resolve().parent / "templates"
# the documents' templates draw the box's pages: a box drawn with others is redrawn when it is opened
from chattr import pages as _chattr_pages  # noqa: E402

if TEMPLATES not in _chattr_pages.EXTRA_TEMPLATES:
    _chattr_pages.EXTRA_TEMPLATES.append(TEMPLATES)
RECORD = "documents-pages.json"

CATEGORY_LABELS = {
    "financial": "Financial", "legal": "Legal", "personal": "Personal",
    "correspondence": "Correspondence", "business": "Business", "other": "Other",
}  # fmt: skip
#: Why a document waits for review, in words.
REASONS = {
    "locked": "Locked with a password",
    "probable_duplicate": "Probably the same as another document",
    "ocr_failed": "OCR failed: kept as it came",
    "conflict:date": "The file name says another year or date",
    "conflict:type": "The file name says another kind of document",
    "conflict:author": "The file name names another author",
    "no_date": "No date",
    "no_author": "No author",
    "no_title": "No title",
    "no_type": "Not known what it is",
    "unverified_date": "Its date was not found on its page",
    "unverified_author": "Its author was not found in its text",
    "ai_unusable": "The model's reading could not be used",
    "rejected_author": "The model named someone you rejected as an author",
}
OCR_WORDS = {
    "done": "Text read by OCR",
    "partial": "Text partly read by OCR",
    "needs_ocr": "Scanned: not searchable yet",
    "failed": "OCR failed",
}
AI_WORDS = {
    "pending": "Not read by a model yet",
    "processing": "Being read by a model",
    "failed": "The model could not read it",
}


@dataclass
class Drawn:
    written: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    pages: int = 0


def _environment() -> Any:
    import chattr
    from jinja2 import ChoiceLoader, Environment, FileSystemLoader, select_autoescape

    chattrs = Path(chattr.__file__).resolve().parent / "templates"
    return Environment(
        loader=ChoiceLoader([FileSystemLoader(str(TEMPLATES)), FileSystemLoader(str(chattrs))]),
        autoescape=select_autoescape(["html"]),
        keep_trailing_newline=False,
    )


def _when(date: str | None) -> tuple[str | None, str]:
    """(an ISO date for `<time>`, the date as a person reads it, at its precision)."""
    if not date:
        return None, "Undated"
    parts = date.split("-")
    if len(parts) == 3:
        return date, f"{int(parts[2])} {calendar.month_name[int(parts[1])]} {parts[0]}"
    if len(parts) == 2:
        return f"{date}-01", f"{calendar.month_name[int(parts[1])]} {parts[0]}"
    return f"{date}-01-01", date


def _statuses(document: dict[str, Any]) -> list[dict[str, Any]]:
    found = []
    if document["ocr_status"] in OCR_WORDS:
        found.append(
            {
                "text": OCR_WORDS[document["ocr_status"]],
                "attention": document["ocr_status"] in ("needs_ocr", "failed"),
            }
        )
    if document["validation_status"] == "unchanged_copy":
        found.append({"text": "Kept as it came: OCR's copy failed its checks", "attention": True})
    if document["ai_status"] in AI_WORDS:
        found.append(
            {
                "text": AI_WORDS[document["ai_status"]],
                "attention": document["ai_status"] == "failed",
            }
        )
    for reason in document["review"]:
        found.append({"text": REASONS.get(reason, reason), "attention": True})
    return found


def card(
    document: dict[str, Any],
    tags: list[str],
    page_dir: PurePosixPath,
    known: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """What one card shows (paths relative to the page's folder); `known` is what the owner can
    choose from when correcting it (`caixa.documents.corrections.candidates`)."""
    path = PurePosixPath(document["file_path"])
    iso, when = _when(document["date"])
    href = quote(os.path.relpath(path, page_dir).replace(os.sep, "/"), safe="/()")
    pages = document.get("pages") or 0
    return {
        "id": str(document["item_id"]).split(":", 1)[-1][:16],
        "title": document["title"] or path.stem,
        "iso": iso,
        "when": when,
        "author": document["author"],
        "type": TYPE_LABELS.get(
            document["type"] or "", (document["type"] or "").capitalize() or None
        ),
        "category": CATEGORY_LABELS.get(document["category"] or ""),
        "pages": f"{pages} page{'' if pages == 1 else 's'}" if pages else "",
        "tags": tags,
        "summary": document["summary"],
        "model": document["summary_model"] or "a model",
        "file": path.name,
        "original": document["original_filename"],
        "statuses": _statuses(document),
        "href": href,
        "item": document["item_id"],
        "candidates": json.dumps(
            {
                name: [{"value": c["value"], "label": c["label"]} for c in values[:8]]
                for name, values in (known or {}).items()
                if values
            },
            ensure_ascii=False,
        ),
    }


def _record(box: Box) -> list[str]:
    try:
        found = json.loads((box.caixa_dir / RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [p for p in found if isinstance(p, str)] if isinstance(found, list) else []


def _tidy(box: Box, folder: Path) -> None:
    stop = box.root / DOCUMENTS
    while folder != stop and folder.is_relative_to(stop):
        try:
            folder.rmdir()
        except OSError:
            return
        folder = folder.parent


def person_page(name: str) -> str:
    """Where the page of someone of this name is in the box, when Chattr has drawn it."""
    from chattr.attachment_manager import safe_name

    return f"People/{safe_name(name, 'Unknown')}/{safe_name(name, 'Unknown')}.html"


def _identity_pages(box: Box, names: list[str]) -> dict[str, str]:
    """Where each name's page is in the box (Chattr draws one for every identity with a document and
    every name nobody has matched), or nothing when the box has no index of Chattr's."""
    from caixa.documents.view import chattrs_index

    if not chattrs_index(box):
        return {}
    return {name: person_page(name) for name in names}


def small_index(box: Box) -> None:
    """With no conversations yet Chattr has drawn no index: a small one leads to the box's documents
    and its social pages, kept to the current counts. It is never recorded, so Chattr's index, once
    there, is never taken for a stale page of the documents'."""
    from caixa.documents.view import chattrs_index, index_links

    if chattrs_index(box) or (box.caixa_dir / "pages.json").exists():
        return
    links = index_links(box)
    if not links:
        return
    small = _environment().get_template("box-index.html").render(title=box.name, links=links)
    index = box.root / "index.html"
    if not index.is_file() or index.read_text(encoding="utf-8") != small:
        index.write_text(small, encoding="utf-8")


def draw_documents(box: Box) -> Drawn:
    """Draw the documents' view if it changed, remove the pages no longer needed (see the module)."""
    from caixa.documents.people import link_documents
    from caixa.documents.sidebar import sidebar

    link_documents(box)  # who wrote and who is named, for the person pages
    with box.master(read_only=True) as master:
        documents = records.list_documents(master)
        tags: dict[str, list[str]] = defaultdict(list)
        for item_id, tag in master.connection.execute(
            "SELECT item_id, tag FROM document_tags ORDER BY tag"
        ):
            tags[str(item_id)].append(str(tag))
        from caixa.master import SORTED

        subs = {int(r["id"]): r for r in master.subcategories()}

        def path_of(category: str, sub: Optional[int]) -> str:
            """"Business", or "Business/Vendor" (and under that "…/Local") when it is in a subcategory."""
            chain: list[str] = []
            here = sub
            while here is not None and int(here) in subs and len(chain) < 4:
                chain.insert(0, str(subs[int(here)]["name"]))
                here = subs[int(here)]["parent_id"]
            return "/".join([SORTED.get(category, category.capitalize()) if category else "Unassigned", *chain])

        identities = {  # how each author stands with the box's identities (a row's category)
            str(name): {
                "category": str(category or ""), "matched": person is not None,
                "name": str(identity) if identity else str(name),  # (the identity's own name)
                "path": path_of(str(category or ""), sub) if person is not None else "Unrecognized",
            }
            for name, person, category, identity, sub in master.connection.execute(
                "SELECT a.name, a.person_id, p.category, p.name, p.subcategory_id FROM authors a "
                "LEFT JOIN people p ON p.id = a.person_id"
            )
        }
    for name, page in _identity_pages(box, [i["name"] for i in identities.values()]).items():
        for about in identities.values():
            if about["name"] == name:
                about["href"] = page
    from caixa.photos.people import faces

    seen = faces(box)
    for about in identities.values():
        if about["matched"] and about["name"] in seen:
            about["face"] = seen[about["name"]]
    environment = _environment()
    css = (TEMPLATES / "document.css").read_text(encoding="utf-8")
    drawn = Drawn()
    wanted: list[str] = []
    if documents:  # the view of them all, Documents/PDF/PDF.html
        from caixa.documents.view import (
            DATA,
            VIEW,
            chattrs_index,
            view_context,
            write_pieces,
        )

        context = view_context(documents, tags, identities)
        write_pieces(box.root / PurePosixPath(VIEW).parent / DATA, context["rest"])
        html = environment.get_template("documents.html").render(
            overlay_css=css,
            sidebar=sidebar(box, PurePosixPath(VIEW).parent),
            **context,
        )
        wanted.append(VIEW)
        drawn.pages += 1
        target = box.root / VIEW
        if not (target.is_file() and target.read_text(encoding="utf-8") == html):
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(html, encoding="utf-8")
            drawn.written.append(VIEW)
        small_index(box)
    for old in _record(box):
        if old not in wanted:
            gone = box.root / old
            if gone.is_file():
                gone.unlink()
                _tidy(box, gone.parent)
            drawn.removed.append(old)
    (box.caixa_dir / RECORD).write_text(
        json.dumps(sorted(wanted), ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    session_log.current().event(
        "draw", "drawn", message=f"{len(drawn.written)} pages written, {len(drawn.removed)} removed",
        pages=len(drawn.written), removed=len(drawn.removed),
    )  # fmt: skip
    return drawn


__all__ = ["RECORD", "Drawn", "card", "draw_documents"]
