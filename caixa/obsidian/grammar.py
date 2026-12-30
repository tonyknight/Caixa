"""How a note is written: Markdown, and what Obsidian adds to it (Rules, sections 3, 4 and 7).

markdown-it-py reads the Markdown; the rules here add links in double brackets, tags, highlights, comments, addresses of
the internet, callouts, tasks and the marks of blocks. Reading and drawing both work on what `parse` gives, so that a link
is one for both or for neither.

Every link to a note or a file has a number, `meta["link"]`, in the order in which they stand in the note."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Optional
from urllib.parse import unquote

from markdown_it import MarkdownIt
from markdown_it.rules_block import StateBlock
from markdown_it.rules_core import StateCore
from markdown_it.rules_inline import StateInline
from markdown_it.token import Token
from markdown_it.utils import OptionsDict
from mdit_py_plugins.dollarmath import dollarmath_plugin
from mdit_py_plugins.footnote import footnote_plugin

#: HTML that goes with all that is in it.
SILENT = frozenset({"script", "style", "template", "noscript", "title", "svg", "math"})
#: A highlight's colours, by the sign it begins with.
COLOURS = {"\U0001f534": "red", "\U0001f7e0": "orange", "\U0001f7e1": "yellow", "\U0001f7e2": "green", "\U0001f535": "blue", "\U0001f7e3": "purple"}  # fmt: skip

WIKI = re.compile(r"(!?)\[\[([^\[\]\n|]*)(?:\|([^\[\]\n]*))?\]\]")
_TAG = re.compile(r"#([^\u2000-\u200c\u200e-\u206f\u2e00-\u2e7f\u3000-\u303f'!\"#$%&()*+,.:;<=>?@^`{|}~\[\]\\\s]+)")
_BEFORE_TAG = frozenset(" \t\n\u00a0([{\"'\u201c\u2018\u00ab*_~=|>%")
_SCHEME = re.compile(r"[a-zA-Z][a-zA-Z0-9+.-]*:|//")
_ADDRESS = re.compile(r"://[^\s<>\"`|\\]+")
_SIZE = re.compile(r"\d+(?:x\d+)?")
_CALLOUT = re.compile(r"\[!([^\]\n]+)\]([+-]?)[ \t]*(.*)")
_TASK = re.compile(r"\[([^\]\n])\](?:[ \t]+|$)")
_MARK = re.compile(r"(?:^|[ \t\n])\^([A-Za-z0-9-]+)[ \t]*$")


def place_of(written: str) -> tuple[str, str]:
    """`Boat#Costs` in its two parts."""
    target, _sign, place = written.partition("#")
    return target.strip().rstrip("\\").strip(), place.strip()


def usual_words(target: str, place: str) -> str:
    """What a link shows that says nothing of its own."""
    name = target[:-3] if target.lower().endswith(".md") else target
    return " > ".join(part.strip() for part in (name, *place.split("#")) if part.strip())


def is_outside(address: str) -> bool:
    """Whether an address leads out of the vault."""
    return _SCHEME.match(address) is not None


# --- pieces in a line ---


def _wiki(state: StateInline, silent: bool) -> bool:
    found = WIKI.match(state.src, state.pos, state.posMax)
    if found is None:
        return False
    sign, before, shown = found.groups()
    target, place = place_of(before)
    if not target and not place:
        return False
    if not silent:
        token = state.push("wikilink", "", 0)
        own = [part.strip() for part in (shown or "").split("|") if not (sign and _SIZE.fullmatch(part.strip()))]
        token.content = "|".join(filter(None, own)) or usual_words(target, place)
        token.meta = {"target": target, "place": place, "embed": bool(sign)}
    state.pos = found.end()
    return True


def _tag(state: StateInline, silent: bool) -> bool:
    if state.src[state.pos] != "#" or state.linkLevel:
        return False
    if state.pos and state.src[state.pos - 1] not in _BEFORE_TAG:
        return False
    found = _TAG.match(state.src, state.pos, state.posMax)
    name = found.group(1).strip("/") if found else ""
    if found is None or not name or name.isdecimal():
        return False
    if not silent:
        state.push("tag", "", 0).content = name
    state.pos = found.start() + 1 + found.group(1).index(name) + len(name)
    return True


def _comment(state: StateInline, silent: bool) -> bool:
    if not state.src.startswith("%%", state.pos):
        return False
    end = state.src.find("%%", state.pos + 2, state.posMax)
    if end < 0:
        return _as_text(state, silent, "%%")
    state.pos = end + 2
    return True


def _as_text(state: StateInline, silent: bool, sign: str) -> bool:
    """The sign, and all like it that follow, are text: none of them has another end to look for."""
    end = state.pos
    while state.src.startswith(sign, end, state.posMax):
        end += len(sign)
    if not silent:
        state.pending += state.src[state.pos : end]
    state.pos = end
    return True


def _highlight(state: StateInline, silent: bool) -> bool:
    start = state.pos
    if not state.src.startswith("==", start) or start + 2 >= state.posMax:
        return False
    if state.src[start + 2].isspace() or state.src[start + 2] == "=":
        return _as_text(state, silent, "=")
    end = state.src.find("==", start + 2, state.posMax)
    while end > 0 and state.src[end - 1].isspace():
        end = state.src.find("==", end + 2, state.posMax)
    if end < 0:
        return _as_text(state, silent, "=")
    if not silent:
        most, opening = state.posMax, state.push("highlight_open", "mark", 1)
        state.pos, state.posMax = start + 2, end
        colour = COLOURS.get(state.src[state.pos])
        if colour:
            opening.attrSet("class", f"hl-{colour}")
            state.pos += 1
        state.md.inline.tokenize(state)
        state.posMax = most
        state.push("highlight_close", "mark", -1)
    state.pos = end + 2
    return True


def _address(state: StateInline, silent: bool) -> bool:
    """An address of the internet that stands in the text as it is."""
    if silent or state.linkLevel or state.src[state.pos] != ":":
        return False
    scheme = next((one for one in ("https", "http") if state.pending.endswith(one)), None)
    found = _ADDRESS.match(state.src, state.pos, state.posMax) if scheme else None
    if scheme is None or found is None or state.pending[: -len(scheme)][-1:].isalnum():
        return False
    rest = found.group()
    while rest and (rest[-1] in ".,;:!?'*_" or rest[-1] == ")" and rest.count(")") > rest.count("(")):
        rest = rest[:-1]
    if len(rest) < 4 or not state.md.validateLink(scheme + rest):
        return False
    state.pending = state.pending[: -len(scheme)]
    state.push("link_open", "a", 1).attrSet("href", state.md.normalizeLink(scheme + rest))
    state.push("text", "", 0).content = scheme + rest
    state.push("link_close", "a", -1)
    state.pos += len(rest)
    return True


# --- blocks ---


def _comment_block(state: StateBlock, first: int, last: int, silent: bool) -> bool:
    """A comment that begins a line and ends on a later one, whatever is in it."""
    start, end = state.bMarks[first] + state.tShift[first], state.eMarks[first]
    if state.is_code_block(first) or not state.src.startswith("%%", start) or "%%" in state.src[start + 2 : end]:
        return False
    for line in range(first + 1, last):
        begins = state.bMarks[line] + state.tShift[line]
        at = state.src.find("%%", begins, state.eMarks[line])
        if at < 0:
            continue
        if not silent:
            rest = at + 2 + len(state.src[at + 2 : state.eMarks[line]]) - len(state.src[at + 2 : state.eMarks[line]].lstrip())
            if rest < state.eMarks[line]:  # (words after the comment: they are a line of their own)
                state.bMarks[line], state.tShift[line], state.sCount[line] = rest, 0, state.blkIndent
                state.line = line
            else:
                state.line = line + 1
        return True
    return False


def _callouts(state: StateCore) -> None:
    """`> [!tip] Title`: the title gets a place of its own, and the quotation says what it is."""
    tokens, out, number = state.tokens, [], 0
    while number < len(tokens):
        token = tokens[number]
        out.append(token)
        number += 1
        if token.type != "blockquote_open" or number + 2 >= len(tokens) or tokens[number].type != "paragraph_open":
            continue
        begins, inline, ends = tokens[number : number + 3]
        first, _line, rest = inline.content.partition("\n")
        found = _CALLOUT.match(first)
        if found is None:
            continue
        kind, fold, title = found.groups()
        token.meta = {"callout": kind.strip().lower(), "fold": fold}
        name = Token("inline", "", 0, content=title or kind.strip().title(), children=[], level=inline.level, map=inline.map)
        out += [
            Token("callout_title_open", "div", 1, level=begins.level),
            name,
            Token("callout_title_close", "div", -1, level=ends.level),
        ]
        inline.content = rest.lstrip()
        out += [begins, inline, ends] if inline.content else []
        number += 3
    state.tokens = out


def _tasks_and_marks(state: StateCore) -> None:
    """The sign of a task, and `^a1b2`, by which other notes link to a block, are taken out of the text."""
    out: list[Token] = []
    opened: dict[int, Token] = {}
    tokens = state.tokens
    skip = -1
    for number, token in enumerate(tokens):
        if number <= skip:
            continue
        following = tokens[number + 1] if number + 1 < len(tokens) else None
        if token.type in ("paragraph_open", "heading_open") and following is not None and following.type == "inline":
            item = out[-1] if out and out[-1].type == "list_item_open" else None
            task = _TASK.match(following.content) if item else None
            if item and task:
                item.meta = {**item.meta, "task": task.group(1)}
                following.content = following.content[task.end() :]
            mark = _MARK.search(following.content)
            if mark:
                before = following.content[: mark.start()].rstrip()
                whose = (item or token) if before else opened.get(token.level)
                if whose is not None:
                    whose.meta = {**whose.meta, "mark": mark.group(1)}
                    following.content = before
                    if not before:
                        skip = number + 2
                        continue
        if token.nesting == 1 or token.type in ("fence", "math_block", "code_block", "html_block"):
            opened[token.level] = token
            opened.pop(token.level + 1, None)
        out.append(token)
    state.tokens = out


def _number(state: StateCore) -> None:
    """Links to notes and files get their number, and say where they lead in one way, however they are written."""
    number = 0
    for token in state.tokens:
        for child in token.children or ():
            if child.type in ("link_open", "image"):
                address = str(child.attrGet("href" if child.type == "link_open" else "src") or "")
                if not address or is_outside(address):
                    continue
                target, place = place_of(unquote(address))
                child.meta = {"target": target, "place": place, "embed": child.type == "image"}
            elif child.type != "wikilink":
                continue
            child.meta["link"] = number
            number += 1


@lru_cache(maxsize=2)
def _grammar(strict: bool) -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": True, "breaks": not strict, "maxNesting": 100})
    md.enable(["table", "strikethrough"])
    md.use(footnote_plugin).use(dollarmath_plugin, allow_space=False, allow_digits=False, double_inline=True)
    md.inline.ruler.before("escape", "comment", _comment)
    md.inline.ruler.before("link", "wiki", _wiki)
    md.inline.ruler.before("link", "tag", _tag)
    md.inline.ruler.before("link", "highlight", _highlight)
    md.inline.ruler.before("link", "address", _address)
    md.block.ruler.before("fence", "comment", _comment_block, {"alt": ["paragraph", "reference", "blockquote", "list"]})
    md.core.ruler.before("inline", "callouts", _callouts)
    md.core.ruler.before("inline", "tasks_and_marks", _tasks_and_marks)
    md.core.ruler.push("number", _number)
    return md


def options(strict: bool = False) -> OptionsDict:
    return _grammar(strict).options


def parse(body: str, strict: bool = False) -> list[Token]:
    """A note's pieces. `strict`: the vault takes a single line break for a space."""
    return _grammar(strict).parse(body, {})


def alt_of(image: Token) -> str:
    """The words of a picture's link, without the size that Obsidian puts there."""
    words = "".join(child.content for child in image.children or () if child.type in ("text", "code_inline", "tag", "wikilink"))
    return "|".join(part.strip() for part in words.split("|") if part.strip() and not _SIZE.fullmatch(part.strip()))


def name_of(target: str) -> str:
    return target.rstrip("/").rsplit("/", 1)[-1]


def html_name(content: str) -> Optional[tuple[str, bool]]:
    """The name of an HTML tag in a line, and whether it ends one."""
    found = re.match(r"<(/?)([a-zA-Z][a-zA-Z0-9-]*)", content)
    return (found.group(2).lower(), bool(found.group(1))) if found else None
