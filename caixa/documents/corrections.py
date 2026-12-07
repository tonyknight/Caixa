"""The owner's corrections: an author, a date, a title or a type given by hand, and the review.

The owner's word wins (`caixa.documents.reconcile`): each value given is recorded as
`user_verified` (replacing an earlier correction of that field) and never replaced by a model
reading the document again. With an author and a date from the owner, a document waiting in
`Unrecognized/` is filed at once: renamed and moved to `<YYYY>/<Author>/`, under the best title
known or its own file name. `candidates` lists what is known about each fact, and where each value
came from, for the owner to choose from.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from caixa.box import Box
from caixa.documents import author_knowledge, records
from caixa.documents.reconcile import apply_decision, decide, known_authors
from caixa.naming import NamingDate, NamingError, clean

#: The facts the owner can correct.
FIELDS = ("author", "date", "title", "type")
#: Where a value came from, in words.
SOURCES = {
    "original_filename": "the file name",
    "pdf_metadata": "the PDF's properties",
    "pdf_content": "the text",
    "ocr": "the text read by OCR",
    "ai_inference": "the model",
    "user_verified": "you",
}


class CorrectionError(ValueError):
    """A value the owner gave cannot be used (the message says why)."""


def _checked(
    author: Optional[str], date: Optional[str], title: Optional[str], type: Optional[str]
) -> dict[str, str]:
    from caixa.documents.enrich import TYPES

    values: dict[str, str] = {}
    if date is not None:
        try:
            values["date"] = NamingDate.parse(date.strip()).value
        except NamingError:
            raise CorrectionError(
                f"'{date}' is not a date Caixa can use: write YYYY, YYYY-MM or YYYY-MM-DD."
            ) from None
    if author is not None:
        values["author"] = clean(author, capitals=False)
        if not values["author"]:
            raise CorrectionError("An author needs a name.")
    if title is not None:
        values["title"] = clean(title, capitals=False)
        if not values["title"]:
            raise CorrectionError("A title needs a few words.")
    if type is not None:
        if type not in TYPES:
            raise CorrectionError(f"The type must be one of {', '.join(TYPES)}.")
        values["type"] = type
    if not values:
        raise CorrectionError(
            "There is nothing to correct: give an author, a date, a title or a type."
        )
    return values


def pages_of(master: Any, item_id: str) -> dict[int, str]:
    return {
        int(r[0]): str(r[1] or "")
        for r in master.connection.execute(
            "SELECT page, text FROM document_pages WHERE item_id = ?", (item_id,)
        )
    }


def correct(
    box: Box,
    master: Any,
    item_id: str,
    author: Optional[str] = None,
    date: Optional[str] = None,
    title: Optional[str] = None,
    type: Optional[str] = None,
) -> list[tuple[str, str]]:
    """Record the owner's values, then reconcile and apply; returns the files moved. `KeyError`
    when there is no such document, `CorrectionError` for a value that cannot be used."""
    from caixa.identities.authors import assign, identify

    values = _checked(author, date, title, type)
    document = records.get_document(master, item_id)
    person: Optional[int] = None
    if "author" in values:  # (an identity the box knows, by its own name; or a new one: the owner said so)
        try:
            values["author"], person, _ = identify(master, values["author"], " ".join(str(author).split()))
        except ValueError as error:
            raise CorrectionError(str(error)) from None
    said = next(
        (
            str(field["value"])
            for field in reversed(document["fields"])
            if field["field"] == "author" and field["source"] != "user_verified" and field["value"]
        ),
        str(document.get("author") or ""),
    )
    kind = values.get("type") or str(document.get("type") or "") or None
    for name, value in values.items():
        master.connection.execute(
            "DELETE FROM document_fields WHERE item_id = ? AND field = ? AND source = 'user_verified'",
            (item_id, name),
        )
        records.add_field(master, item_id, name, value, "user_verified", state="applied")
    fields = records.get_document(master, item_id)["fields"]
    decision = decide(
        fields,
        pages_of(master, item_id),
        known_authors(master),
        ai_ok=document["ai_status"] == "completed",
        fallback_title=Path(str(document["original_filename"])).stem,
        knowledge=author_knowledge.load(box),
    )
    moves = apply_decision(box, master, item_id, decision)
    if not decision.confident:  # (still waiting to be filed: what the owner said shows already)
        from dataclasses import replace

        record = records.load_record(master, item_id)
        changed: dict[str, Any] = {k: values[k] for k in ("title", "type") if k in values}
        if "date" in values:
            said = NamingDate.parse(values["date"])
            changed.update(date=said.value, date_precision=said.precision)
        if changed:
            records.save_document(master, replace(record, **changed), None)
    if person is not None:
        assign(master, values["author"], person)
    if "author" in values:
        owner = next((person.name for person in master.people() if person.is_owner), None)
        known = author_knowledge.load(box)
        author_knowledge.learn_correction(known, said, values["author"], kind, owner)
        author_knowledge.save(box, known)
    return moves


def ungroup(box: Box, master: Any, item_id: str) -> list[tuple[str, str]]:
    """The owner says this document has no author after all (a generic name such as Cover or Misc
    grouped documents that have nothing to do with each other): it has none, is filed in
    `Unrecognized/` under the name it has (or its original name), and waits for the owner to say
    who wrote it, in the PDF page. Nothing read from the document gives it an author again. Returns
    the files moved; `KeyError` when there is no such document."""
    from dataclasses import replace

    from caixa.documents.archive import Facts, place
    from caixa.documents.reconcile import _move

    record = records.load_record(master, item_id)
    db = master.connection
    organized = any(
        f["field"] == "organized" and f["source"] == "original_filename"
        for f in records.get_document(master, item_id)["fields"]
    )
    db.execute(
        "DELETE FROM document_fields WHERE item_id = ? AND field = 'author' AND source = 'user_verified'",
        (item_id,),
    )
    records.add_field(master, item_id, "author", "", "user_verified", state="applied")
    relative = place(
        box, record.original_filename, record.source_sha256,
        Facts(date=record.date, title=record.title, author=None), record.format,
        current=record.file_path, filename=Path(record.file_path).name if organized else None,
    )  # fmt: skip
    moves: list[tuple[str, str]] = []
    if relative != record.file_path:
        _move(box, record.file_path, relative)
        moves.append((record.file_path, relative))
    review = [r for r in record.review if r != "no_author"] + ["no_author"]
    records.save_document(
        master,
        replace(
            record, author=None, file_path=relative, review=sorted(set(review)),
            processing_status="needs_review",
        ),
        None,
    )
    db.execute("DELETE FROM found_name_items WHERE item_id = ? AND role = 'author'", (item_id,))
    return moves


def forget_empty(master: Any, authors: list[int]) -> int:
    """After documents were ungrouped: those of these authors that no document has now are
    forgotten (with the names waiting to be matched to them), and so are the identities nobody
    touched that were made only for them. Returns how many identities went."""
    from caixa.identities.cleanup import automatic

    db = master.connection
    empty = [
        a for a in dict.fromkeys(authors)
        if not db.execute("SELECT 1 FROM documents WHERE author_id = ?", (a,)).fetchone()
    ]  # fmt: skip
    gone = 0
    for identity in automatic(master):
        if identity["documents"] == 0 and db.execute(
            f"SELECT 1 FROM authors WHERE person_id = ? AND id IN ({','.join('?' for _ in empty) or 'NULL'})",
            (identity["id"], *empty),
        ).fetchone():
            master.delete_person(identity["id"])
            gone += 1
    for author in empty:
        db.execute("DELETE FROM authors WHERE id = ?", (author,))
    db.execute(
        "DELETE FROM found_names WHERE source = 'author' AND status = 'pending' "
        "AND NOT EXISTS (SELECT 1 FROM found_name_items i WHERE i.found_name_id = found_names.id)"
    )
    return gone


def identities(master: Any) -> list[dict[str, str]]:
    """The box's identities, for the Author field to choose from: each by its own name, with where
    it is sorted (its category, if any); the aliases of a name are not listed."""
    from caixa.master import SORTED

    return [
        {"value": person.name, "label": SORTED.get(person.category or "", "Unassigned")}
        for person in master.people()
    ]


def candidates(master: Any, item_id: str) -> dict[str, list[dict[str, Any]]]:
    """Each fact's candidate values, with where each came from (its source in words as `label`),
    its evidence, page and state; the owner's first, then the model's, then the rest."""
    order = [
        "user_verified",
        "ai_inference",
        "original_filename",
        "pdf_metadata",
        "ocr",
        "pdf_content",
    ]
    found: dict[str, list[dict[str, Any]]] = {name: [] for name in FIELDS}
    for row in records.get_document(master, item_id)["fields"]:
        name = "date" if row["field"] == "date_in_text" else row["field"]
        if name not in found or not row["value"]:
            continue
        if any(c["value"] == row["value"] and c["source"] == row["source"] for c in found[name]):
            continue
        found[name].append({
            "value": row["value"], "source": row["source"],
            "label": SOURCES.get(row["source"], row["source"]), "evidence": row["evidence"],
            "page": row["page"], "state": row["state"],
        })  # fmt: skip
    for name in found:
        found[name].sort(key=lambda c: order.index(c["source"]) if c["source"] in order else 9)
    return found


__all__ = ["CorrectionError", "FIELDS", "SOURCES", "candidates", "correct", "forget_empty", "identities", "pages_of", "ungroup"]
