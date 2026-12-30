"""A note as HTML that can do nothing but show it (Istanbul/Obsidian, D25, D27 to D29; Rules, sections 7 to 9).

The pieces that `grammar` found are written as HTML, with whatever HTML the note has of its own between them, and the
whole of it is cleaned at the end: what is not on the lists below is gone, wherever it came from.

A link to a note or a file has only its number here (`data-link`), since where it leads depends on the other notes. The
page joins the two. Other marks for the page: `data-embed`, a link in whose place the note is shown; `data-tag`;
`data-place`, what a link can lead to in a note (`h3` the fourth heading, `b-a1b2` a block, `f0` a footnote); `data-to`, a
link to such a place in the same note; `data-task`, the sign of a task; `data-callout`; `data-lang`, of a block of code."""

from __future__ import annotations

import html
import re
from functools import lru_cache
from typing import Any, Mapping, Optional, Sequence

import nh3
from markdown_it.common.utils import escapeHtml
from markdown_it.renderer import RendererHTML
from markdown_it.token import Token

from .grammar import SILENT, alt_of, is_outside, name_of, options
from .reading import Note

TAGS = frozenset(
    "p h1 h2 h3 h4 h5 h6 ul ol li dl dt dd table caption thead tbody tfoot tr th td section "
    "b i u s em strong small sub sup mark kbd code pre blockquote hr br span div details summary abbr cite q del ins a".split()
)
ATTRIBUTES: dict[str, set[str]] = {
    "*": {"title", "lang", "data-place"},
    "a": {"href", "data-link", "data-embed", "data-tag", "data-to"},
    "li": {"data-task"},
    "ol": {"start"},
    "pre": {"data-lang"},
    "div": {"data-callout"},
    "details": {"data-callout", "open"},
    "th": {"colspan", "rowspan"},
    "td": {"colspan", "rowspan"},
}
CLASSES: dict[str, set[str]] = {
    "mark": {f"hl-{colour}" for colour in ("red", "orange", "yellow", "green", "blue", "purple")},
    "div": {"callout", "callout-title", "math"},
    "details": {"callout"},
    "summary": {"callout-title"},
    "span": {"math", "display", "absent"},
    "p": {"absent"},
    "section": {"footnotes"},
    "th": {"left", "center", "right"},
    "td": {"left", "center", "right"},
}
#: The other names of each kind of callout. What is none of them is a note.
CALLOUTS = {
    "note": "", "abstract": "summary tldr", "info": "", "todo": "", "tip": "hint important", "success": "check done", "question": "help faq",
    "warning": "caution attention", "failure": "fail missing", "danger": "error", "bug": "", "example": "", "quote": "cite",
}  # fmt: skip
_KIND = {name: kind for kind, others in CALLOUTS.items() for name in (kind, *others.split())}

_IMAGE = re.compile(r"<img\b[^>]*>", re.I)
_ATTRIBUTE = re.compile(r"\b(src|alt)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s\"'>]+))", re.I)
_WEB = re.compile(r"(?:https?://|mailto:)", re.I)


def draw(note: Note) -> str:
    """The note as clean HTML."""
    drawn = ""
    if note.broken:
        drawn += f'<pre data-lang="yaml"><code>{escapeHtml(note.broken)}</code></pre>\n'
    if note.drawing:
        drawn += '<p class="absent">A drawing, made with a plugin</p>\n'
    _places(note.tokens)
    drawn += _renderer().render(note.tokens, options(note.strict), {})
    return clean(drawn)


def clean(drawn: str) -> str:
    return nh3.clean(
        drawn,
        tags=set(TAGS),
        clean_content_tags=set(SILENT),
        attributes=ATTRIBUTES,
        attribute_filter=_only_to_the_web,
        link_rel=None,
        url_schemes={"http", "https", "mailto"},
        allowed_classes=CLASSES,
    )


def _only_to_the_web(_tag: str, name: str, value: str) -> Optional[str]:
    """Addresses that would lead somewhere in the box, or nowhere, are left out: a note's links have numbers."""
    return value if name != "href" or _WEB.match(value) else None


def _places(tokens: Sequence[Token]) -> None:
    number = 0
    for token in tokens:
        places = []
        if token.type == "heading_open":
            places.append(f"h{number}")
            number += 1
        if "mark" in token.meta:
            places.append(f"b-{token.meta['mark']}")
        if places:
            token.attrSet("data-place", " ".join(places))


def _outside(address: str, words: str) -> str:
    """A link in place of a picture on the internet, which is never asked for."""
    shown = words or re.sub(r"^\w+:/*", "", address)
    return f'<a href="{escapeHtml(address)}">{escapeHtml(shown)} (picture on the internet)</a>'


def _pictures(source: str) -> str:
    """The pictures in a piece of HTML, by their names."""

    def named(found: re.Match[str]) -> str:
        said = {one[0].lower(): html.unescape(one[1] or one[2] or one[3]).strip() for one in _ATTRIBUTE.findall(found.group())}
        address = said.get("src", "")
        if _WEB.match(address):
            return _outside(address, said.get("alt", ""))
        if not address or is_outside(address):
            return ""
        return f'<span class="absent">{escapeHtml(name_of(address))} (not in the box)</span>'

    return _IMAGE.sub(named, source) if "<" in source else source


class _Renderer(RendererHTML):
    """What each piece is written as. Those that are not here are written as in any Markdown."""

    def wikilink(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        token = tokens[idx]
        embed = ' data-embed=""' if token.meta["embed"] else ""
        return f'<a data-link="{token.meta["link"]}"{embed}>{escapeHtml(token.content)}</a>'

    def tag(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        name = escapeHtml(tokens[idx].content)
        return f'<a data-tag="{name}">#{name}</a>'

    def link_open(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        token = tokens[idx]
        if "link" in token.meta:
            return f'<a data-link="{token.meta["link"]}">'
        return self.renderToken(tokens, idx, options, env)

    def image(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        token = tokens[idx]
        words = alt_of(token)
        if "link" in token.meta:
            return f'<a data-link="{token.meta["link"]}" data-embed="">{escapeHtml(words or name_of(token.meta["target"]))}</a>'
        address = str(token.attrGet("src") or "")
        return _outside(address, words) if _WEB.match(address) else escapeHtml(words)

    def html_inline(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        return _pictures(tokens[idx].content)

    def html_block(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        return _pictures(tokens[idx].content)

    def list_item_open(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        if "task" in tokens[idx].meta:
            tokens[idx].attrSet("data-task", tokens[idx].meta["task"])
        return self.renderToken(tokens, idx, options, env)

    def th_open(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        side = str(tokens[idx].attrGet("style") or "").rpartition(":")[2]
        return f'<{tokens[idx].tag} class="{side}">' if side else f"<{tokens[idx].tag}>"

    td_open = th_open

    def fence(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        said = tokens[idx].info.split()
        lang = f' data-lang="{escapeHtml(said[0].lower())}"' if said else ""
        return f"<pre{lang}{_place(tokens[idx])}><code>{escapeHtml(tokens[idx].content)}</code></pre>\n"

    # formulas

    def math_inline(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        return f'<span class="math">{escapeHtml(tokens[idx].content)}</span>'

    def math_inline_double(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        return f'<span class="math display">{escapeHtml(tokens[idx].content.strip())}</span>'

    def math_block(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        return f'<div class="math"{_place(tokens[idx])}>{escapeHtml(tokens[idx].content.strip())}</div>\n'

    math_block_label = math_block

    # callouts

    def blockquote_open(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        said = tokens[idx].meta
        fold = said.get("fold", "")
        tag = "blockquote" if "callout" not in said else "details" if fold else "div"
        env.setdefault("quotes", []).append(tag)
        if tag == "blockquote":
            return f"<blockquote{_place(tokens[idx])}>\n"
        kind = _KIND.get(said["callout"], "note")
        opened = ' open=""' if fold == "+" else ""
        return f'<{tag} class="callout" data-callout="{kind}"{opened}{_place(tokens[idx])}>\n'

    def blockquote_close(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        return f"</{env['quotes'].pop()}>\n"

    def callout_title_open(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        return f'<{_title(env)} class="callout-title">'

    def callout_title_close(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        return f"</{_title(env)}>\n"

    # footnotes

    def footnote_ref(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        number, again = tokens[idx].meta["id"], tokens[idx].meta.get("subId", 0)
        place = "" if again else f' data-place="r{number}"'
        return f'<sup{place}><a data-to="f{number}">{number + 1}</a></sup>'

    def footnote_block_open(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        return '<section class="footnotes">\n<ol>\n'

    def footnote_block_close(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        return "</ol>\n</section>\n"

    def footnote_open(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        return f'<li data-place="f{tokens[idx].meta["id"]}">'

    def footnote_close(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        return "</li>\n"

    def footnote_anchor(self, tokens: Sequence[Token], idx: int, options: Any, env: Any) -> str:
        if tokens[idx].meta.get("subId", 0):
            return ""
        return f' <a data-to="r{tokens[idx].meta["id"]}">\u21a9</a>'


def _place(token: Token) -> str:
    place = token.attrGet("data-place")
    return f' data-place="{escapeHtml(str(place))}"' if place else ""


def _title(env: Mapping[str, Any]) -> str:
    return "summary" if env["quotes"][-1] == "details" else "div"


@lru_cache(maxsize=1)
def _renderer() -> _Renderer:
    return _Renderer()
