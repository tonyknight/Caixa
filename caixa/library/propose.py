"""Composing a proposed name for a leftover (PDF-Maintenance R10): `(date) Subject (Author) [Tag]`, from what the
file name says (`names.read`), what the pages say and, when there is one, what a local model said that was
checked on its page. Pure: nothing here reads a file, asks a model or applies anything.

- **date**: the name's (a full day over a month over a year). A month named in the name is completed to the 1st of
  that month (D10, `DetailedBillSep2022` is `(2022-09-01)`), and the evidence says so; a day written on the pages
  does not replace it. A day that could be either way stands as its year, unless exactly one full day is written on
  the pages within that year, which then completes it, with its quote and page (so does a bare year). With no date
  in the name, a model's verified date is used; the pages alone are not (they hold many dates);
- **author**: the name's (an identity of the box preferred), else the model's if its quote was found on its page;
- **tags**: only the name's. A model's tags are never used;
- **a time stamp** in the name (`2025_07_02_22_25_01`) is a date that says when the file was made: it is used when
  nothing better is there and is held under "confident" like a creation date;
- **the PDF's properties** (D8): an Author property counts only when it names an identity of the box, and after
  the name and the model; a creation date is used only when nothing else gives a date, is said to be when the PDF
  was made, and keeps a proposal under "confident";
- **subject**: what the name leaves, else the PDF's title, else the model's, else `Document`.

What is missing is listed in `missing`; a name is composed from what is known, never invented. **Confidence** is
Caixa's rule, not a model's score: 0 when the date or the author is missing; otherwise 0.5, +0.2 for a full
day, +0.2 for an identity of the box, +0.1 when a second source agrees with the date.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Optional

from caixa.documents.evidence import TextDate
from caixa.library.names import Reading, _fold

#: The most a proposal that rests on the PDF's creation date can be sure of (under "confident", 0.9).
MOST_FROM_PROPERTIES = 0.6
#: The longest quote kept as evidence (characters).
QUOTE = 80
_UNSAFE = re.compile(r'[/\\:*?"<>|\x00-\x1f]')


@dataclass
class Proposal:
    """A proposed name and why (see the module text)."""

    name: str
    parts: dict[str, Any] = field(default_factory=dict)
    evidence: list[dict[str, Any]] = field(default_factory=list)
    confidence: float = 0.0
    missing: list[str] = field(default_factory=list)


def _safe(text: str) -> str:
    return " ".join(_UNSAFE.sub(" ", text or "").split()).strip(" .")


def _row(part: str, source: str, quote: Optional[str], page: Optional[int], note: str) -> dict[str, Any]:
    return {"part": part, "source": source, "quote": (quote or "")[:QUOTE] or None, "page": page, "note": note}


def _from_the_name(reading: Reading, part: str) -> list[dict[str, Any]]:
    return [_row(part, "name", s["from"], None, s["how"]) for s in reading.sources if s["part"] == part]


def _the_date(
    reading: Reading, days: Iterable[TextDate], model: Mapping[str, Any]
) -> tuple[Optional[str], list[dict[str, Any]], bool, Optional[str]]:
    """The date to propose, its evidence, whether a second source agrees with it, and where it came from."""
    asked = model.get("date") if isinstance(model.get("date"), dict) else None
    said = str(asked["value"]) if asked and asked.get("verified") and asked.get("value") else None
    if reading.date and reading.precision == "day":
        agrees = any(d.value == reading.date for d in days) or bool(said and said == reading.date)
        return reading.date, _from_the_name(reading, "date"), agrees, "timestamp" if reading.date_weak else "name"
    if reading.date and reading.precision == "month":  # D10: a month named in the name is completed to its 1st
        first = f"{reading.date}-01"
        evidence = _from_the_name(reading, "date")
        evidence.append(_row("date", "name", reading.date, None,
                             f"the name gives only a month ({reading.date}); the 1st stands for the day ({first})"))  # fmt: skip
        return first, evidence, bool(said and said == first), "name"
    if reading.date:  # a year (alone, or of a day that could be either way)
        evidence = _from_the_name(reading, "date")
        year = reading.date[:4]
        if reading.ambiguous:
            evidence.append(_row("date", "name", reading.date, None,
                                 f"ambiguous: it could be {' or '.join(reading.ambiguous)}; the year stands"))  # fmt: skip
        within = {d.value for d in days if d.value.startswith(reading.date)}
        if len(within) == 1:
            found = next(d for d in days if d.value in within)
            evidence.append(_row("date", "page", found.text, found.page, "the only day written on the pages within it"))
            return found.value, evidence, False, "page"
        return year, evidence, bool(said and said.startswith(year)), "name"
    if said:
        precision = str(asked.get("precision") or "") if asked else ""
        value = said if precision == "day" and len(said) == 10 else said[:4]
        return value, [_row("date", "model", asked.get("evidence"), asked.get("page"), "read by the local model, found on its page")], False, "model"  # fmt: skip
    return None, [], False, None


def _the_author(
    reading: Reading, model: Mapping[str, Any], known: frozenset[str], properties: Mapping[str, Any]
) -> tuple[Optional[str], list[dict[str, Any]], bool, Optional[str]]:
    """The author to propose, its evidence, whether it is an identity of the box, and where it came from."""
    folded = {_fold(name): name for name in known}
    if reading.author:
        own = folded.get(_fold(reading.author))
        return own or reading.author, _from_the_name(reading, "author"), own is not None, "name"
    asked = model.get("author") if isinstance(model.get("author"), dict) else None
    if asked and asked.get("verified") and asked.get("name"):
        who = str(asked["name"])
        own = folded.get(_fold(who))
        return own or who, [_row("author", "model", asked.get("evidence"), asked.get("page"), "read by the local model, found on its page")], own is not None, "model"  # fmt: skip
    said = str(properties.get("author") or "").strip()  # the weakest: only an identity of the box counts
    if said and _fold(said) in folded:
        return folded[_fold(said)], [_row("author", "properties", said, None, "the PDF's Author property names an identity of the box")], True, "properties"  # fmt: skip
    return None, [], False, None


def compose(
    reading: Reading,
    days: Iterable[TextDate] = (),
    model: Optional[Mapping[str, Any]] = None,
    title: Optional[str] = None,
    identities: frozenset[str] = frozenset(),
    properties: Optional[Mapping[str, Any]] = None,
) -> Proposal:
    """The proposal for one file (see the module text). `days` are the dates written on its pages, `model` a
    checked model answer (`enrich._checked`), `title` the PDF's own, `identities` the box's identities' names and
    `properties` what the PDF's own properties say (`author`, and `created` as YYYY-MM-DD): weak evidence (D8)."""
    days = list(days)
    asked = model or {}
    given = properties or {}
    date, date_evidence, agrees, date_from = _the_date(reading, days, asked)
    if date is None and given.get("created"):  # when nothing else gives a date: when the file was made
        date, date_from = str(given["created"]), "properties"
        date_evidence = [_row("date", "properties", date, None, "when the PDF was made (not necessarily the date of the document)")]
    author, author_evidence, known, author_from = _the_author(reading, asked, frozenset(identities), given)
    subject = reading.subject or _safe(title or "") or _safe(str(asked.get("title") or "")) or "Document"
    evidence = date_evidence + author_evidence
    evidence += _from_the_name(reading, "tag")
    if not reading.subject:
        evidence.append(_row("subject", "properties" if title else "model" if asked.get("title") else "none", subject, None, "what the name leaves is empty"))  # fmt: skip
    pieces = [f"({date})" if date else "", _safe(subject), f"({_safe(author)})" if author else ""]
    pieces += [f"[{_safe(tag)}]" for tag in reading.tags if _safe(tag)]
    missing = [part for part, value in (("date", date), ("author", author)) if not value]
    confidence = 0.0
    if not missing:
        confidence = 0.5 + (0.2 if date and len(date) == 10 else 0.0) + (0.2 if known else 0.0) + (0.1 if agrees else 0.0)
        if date_from in ("properties", "timestamp"):
            confidence = min(confidence, MOST_FROM_PROPERTIES)  # (never confident: it says when the file was made)
    return Proposal(
        name=" ".join(piece for piece in pieces if piece),
        parts={"date": date, "author": author, "subject": _safe(subject), "tags": list(reading.tags),
               "date_from": date_from, "author_from": author_from},
        evidence=evidence,
        confidence=round(min(confidence, 1.0), 2),
        missing=missing,
    )


__all__ = ["Proposal", "compose"]
