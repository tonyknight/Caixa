"""Drawing the shell (InterfaceUpdates R2, R14): the dashboard (`index.html`) and the page of every
section that draws its own, each with the sidebar every page shares.

The shell's facts (each section's count, the sidebar) are gathered once per draw. Every link is
relative to the page it is on, so the pages work opened from disk. A page is written only when its
text changed (through a `.part` file); a page no longer wanted (its section gone) is removed, with
its folder when that is left empty. Every file drawn is recorded in `.caixa/shell-pages.json`, so
reset finds them, and the next draw knows what is no longer wanted.

A section's `draw` returns its page's content as HTML that Caixa made (escaping everything it was
given), or `None` when another part of Caixa draws that page.
"""

from __future__ import annotations

import json
import posixpath
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Optional, Sequence
from urllib.parse import quote

from caixa.box import Box
from caixa.shell.sections import GROUP_LABELS, GROUPS, Card, Child, Section, sections

TEMPLATES = Path(__file__).resolve().parent / "templates"
RECORD = "shell-pages.json"
HOME = "index.html"


@dataclass
class Drawn:
    written: list[str] = field(default_factory=list)
    unchanged: int = 0
    removed: list[str] = field(default_factory=list)


@dataclass
class Shell:
    """What a section's `draw` is given: the box, the sections and their counts, and links."""

    box: Box
    sections: Sequence[Section]
    counts: dict[str, int]
    #: {section: {key: [the pieces' links, from the section's page]}} (`caixa.shell.data`)
    pieces: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    #: {section: its children in this box} (subcategories, accounts), gathered once
    children: dict[str, list[Child]] = field(default_factory=dict)

    def href(self, target: str, here: str) -> str:
        """`target` (a path in the box, perhaps with `#view`) as a link from the page `here`."""
        path, _, view = target.partition("#")
        relative = posixpath.relpath(path, posixpath.dirname(here) or ".")
        return quote(relative, safe="/()@") + (f"#{view}" if view else "")


def _environment() -> Any:
    import chattr
    from jinja2 import ChoiceLoader, Environment, FileSystemLoader, select_autoescape

    chattrs = Path(chattr.__file__).resolve().parent / "templates"
    return Environment(
        loader=ChoiceLoader([FileSystemLoader(str(TEMPLATES)), FileSystemLoader(str(chattrs))]),
        autoescape=select_autoescape(["html"]),
        keep_trailing_newline=False,
    )


def _count_text(section: Section, count: int) -> str:
    return "not yet" if section.planned else f"{count:,}"


def _missing(shell: Shell, section: Section) -> bool:
    """Whether a section's page is not there to link to: the shell does not draw it and nothing
    else has (Documents ▸ PDF before the first PDF). It shows, with no link."""
    return not section.planned and not _has_page(shell, section.path)


def _has_page(shell: Shell, path: str) -> bool:
    """Whether a page is there to link to (`path` with no `#`): one the shell draws, or one on disk."""
    path = path.split("#", 1)[0]
    drawn = {s.path for s in shell.sections if s.draw is not None}
    # a section that holds something has its page, drawn by what holds it (the documents' pages)
    held = {s.path for s in shell.sections if not s.planned and shell.counts.get(s.key)}
    return path in drawn or path in held or (shell.box.root / path).is_file()


def _sidebar(shell: Shell, here: str, current: Optional[str]) -> list[dict[str, Any]]:
    groups = []
    parents = {s.key: s.parent for s in shell.sections}

    def depth_of(key: str) -> int:  # how many sections it sits beneath
        depth, parent = 0, parents.get(key)
        while parent and depth < len(parents):
            depth, parent = depth + 1, parents.get(parent)
        return depth

    for group in GROUPS:
        entries: list[dict[str, Any]] = []
        for s in shell.sections:
            if s.group != group or s.hidden:
                continue
            depth = depth_of(s.key)
            entries.append({
                "key": s.key, "label": s.label, "href": shell.href(s.page, here),
                "count_text": _count_text(s, shell.counts[s.key]), "depth": depth,
                "planned": s.planned, "current": s.key == current, "category": s.category,
                "sub": None, "missing": _missing(shell, s),
            })  # fmt: skip
            for child in shell.children.get(s.key, []):
                entries.append({
                    "key": child.key, "label": child.label, "href": shell.href(child.page, here),
                    "count_text": f"{child.count:,}", "depth": depth + child.depth,
                    "planned": False, "current": child.key == current,
                    "category": child.category, "sub": child.sub,
                })  # fmt: skip
        if entries:
            groups.append({"label": GROUP_LABELS[group], "entries": entries})
    return groups


def _span(box: Box) -> str:
    """The box's years, from its items' first and last dates: `2019–2024`, `2024`, or nothing."""
    if not box.master_path.exists():
        return ""
    with box.master(read_only=True) as master:
        row = master.connection.execute(
            "SELECT MIN(substr(timestamp_utc, 1, 4)), MAX(substr(timestamp_utc, 1, 4)) FROM items "
            "WHERE timestamp_utc != ''"
        ).fetchone()
    first, last = row or (None, None)
    if not first:
        return ""
    return str(first) if first == last else f"{first}–{last}"


def _spark(values: Sequence[float]) -> list[int]:
    """A card's bars as heights, the highest 100."""
    top = max((float(v) for v in values), default=0.0)
    return [round(100 * float(v) / top) if top else 0 for v in values]


def _cards(shell: Shell) -> list[dict[str, Any]]:
    found = []
    for s in shell.sections:
        if s.parent or s.hidden or s.group != "collections":  # a card for each collection (R4)
            continue
        card = (
            Card(0, "Not imported yet") if s.planned
            else s.card(shell.box) if s.card is not None
            else Card(shell.counts[s.key], "")
        )  # fmt: skip
        found.append({
            "key": s.key, "label": s.label, "href": shell.href(s.page, HOME),
            "count_text": _count_text(s, card.count), "line": card.line,
            "spark": _spark(card.spark), "top": list(card.top), "planned": s.planned,
            "missing": _missing(shell, s),
        })  # fmt: skip
    return found


def _write(box: Box, relative: str, text: str, drawn: Drawn) -> None:
    target = box.root / relative
    if target.is_file() and target.read_text(encoding="utf-8") == text:
        drawn.unchanged += 1
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    part.write_text(text, encoding="utf-8")
    part.replace(target)
    drawn.written.append(relative)


def _record(box: Box) -> list[str]:
    try:
        found = json.loads((box.caixa_dir / RECORD).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [str(r) for r in found] if isinstance(found, list) else []


def _tidy(box: Box, folder: Path) -> None:
    root = box.root.resolve()
    while folder.resolve() != root and folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()
        folder = folder.parent


def chrome(box: Box) -> Callable[..., dict[str, Any]]:
    """The sidebar and brand for pages the shell does not draw itself (the document pages, whose
    home link is their own): the counts gathered once, then `chrome(box)(page, current)`."""
    found = sections()
    shell = Shell(box, found, {s.key: s.count(box) for s in found})
    shell.children = {s.key: list(s.children(box)) for s in found if s.children is not None}
    span = _span(box)

    def for_page(page: str, current: Optional[str] = None) -> dict[str, Any]:
        return {"sidebar": _sidebar(shell, page, current), "box_name": box.name, "box_span": span,
                "box_home": shell.href(HOME, page)}  # fmt: skip

    return for_page


def fingerprint() -> str:
    """What draws a box's pages: Chattr's templates, the shell's and the documents' (and their
    scripts). A box drawn with another is redrawn when it is opened (`Box.pages`)."""
    import hashlib

    from chattr.pages import templates_fingerprint

    digest = hashlib.sha256(f"chattr {templates_fingerprint()}\0".encode())
    here = Path(__file__).resolve().parent
    for folder in (here / "templates", here.parent / "documents" / "templates"):
        for file in sorted(p for p in folder.rglob("*") if p.is_file()):
            digest.update(f"{folder.parent.name}/{file.relative_to(folder).as_posix()}\0".encode())
            digest.update(file.read_bytes())
    return digest.hexdigest()[:16]


def draw_shell(box: Box) -> Drawn:
    """Draw the dashboard and every section's own page that changed (see the module text)."""
    found = sections()
    shell = Shell(box, found, {s.key: s.count(box) for s in found})
    shell.children = {s.key: list(s.children(box)) for s in found if s.children is not None}
    environment = _environment()
    common = {"box_name": box.name, "box_span": _span(box)}
    pages: dict[str, str] = {}
    from caixa.shell import dashboard

    pages[HOME] = environment.get_template("index.html").render(
        title=box.name, home=HOME, sidebar=_sidebar(shell, HOME, None), cards=_cards(shell),
        totals=dashboard.totals(box, shell.counts, common["box_span"],
                                frozenset([HOME, *_record(box)])),
        years=dashboard.years(box), sources=dashboard.SOURCE_LABELS,
        identities=dashboard.identities(box, shell.counts),
        needs=[{**n, "href": shell.href(n["page"], HOME) if _has_page(shell, n["page"]) else None}
               for n in dashboard.needs(box, shell.counts)],
        recent=dashboard.recent(box), **common,
    )  # fmt: skip
    from markupsafe import Markup

    from caixa.shell.data import FOLDER, pieces

    for s in found:  # each section's data, beside its page (D11), before its page is drawn
        if s.data is None:
            continue
        for key, rows in s.data(box).items():
            # a key may name its folder (`Mail/<account>/conversations`); else the page's own
            folder = posixpath.dirname(key) if "/" in key else posixpath.dirname(s.path)
            links = []
            for name, text in pieces(posixpath.basename(key), rows):
                relative = posixpath.join(folder, FOLDER, name)
                pages[relative] = text
                links.append(shell.href(relative, posixpath.join(folder, HOME)))
            shell.pieces.setdefault(s.key, {})[key] = links
    for s in found:
        if s.draw is None or s.path in pages:
            continue
        given = s.draw(box, shell)
        if given is None:
            continue
        # one page's content, or {path: (heading, content)} for several
        several = {s.path: (s.label, given)} if isinstance(given, str) else dict(given)
        for path, (heading, content) in several.items():
            pages[path] = environment.get_template("section.html").render(
                title=f"{heading} · {box.name}", heading=heading, content=Markup(content),
                home=shell.href(HOME, path), sidebar=_sidebar(shell, path, s.key), **common,
            )  # fmt: skip
    drawn = Drawn()
    for relative, text in pages.items():
        _write(box, relative, text, drawn)
    for old in _record(box):
        if old not in pages:
            gone = box.root / old
            if gone.is_file():
                gone.unlink()
                _tidy(box, gone.parent)
            drawn.removed.append(old)
    (box.caixa_dir / RECORD).write_text(
        json.dumps(sorted(pages), ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    return drawn


def redraw(box: Box) -> tuple[int, Optional[str]]:
    """Draw the shell after the pages it draws from were drawn (an import, a refresh, the document
    pages), and record what drew them: `(pages written, None)`. A failure is kept to a warning,
    `(0, warning)`: the work that came before is kept, and Update the pages draws them again."""
    import traceback

    from caixa.collectors.base import Cancelled

    try:
        drawn = draw_shell(box)
    except Cancelled:
        raise
    except Exception as error:
        traceback.print_exc()
        return 0, (
            f"The box's pages were not redrawn ({type(error).__name__}: {error}); "
            "Update the pages draws them."
        )
    box.mark_pages(fingerprint())
    return len(drawn.written), None


__all__ = ["Drawn", "HOME", "RECORD", "Shell", "chrome", "draw_shell", "fingerprint", "redraw"]
