"""`about.md`: what is known of an artist, an album or a show, for people and for qaudio (D26 to D28; Rules,
section 15).

At its top stand the fields, as YAML between two lines of `---`; then a title, the text, and `## Notes`,
which are the owner's own. A template says which fields there are, and in which order. The owner may change
all of it: a new answer goes only where the file still has what qaudio wrote.
"""

from __future__ import annotations

import datetime
import re
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any, Mapping

import yaml
from markdown_it import MarkdownIt

from qaudio.errors import QaudioError

READER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)  # (the quick one, where there is one)
WRITER = getattr(yaml, "CSafeDumper", yaml.SafeDumper)

FILE = "about.md"
KINDS = ("artist", "album", "show")  # each is also the field that says whom the file is about
FOLDER = "templates"  # in `.qaudio`: a vault's own

VALUE = re.compile(r"\{(\w+)\}")
HEAD = re.compile(r"\A\ufeff?---[ \t]*\n(.*?)^---[ \t]*(?:\n|\Z)", re.DOTALL | re.MULTILINE)
FIELD = re.compile(r"([^\s#:'\"\-][^:]*|'[^']+'|\"[^\"]+\")\s*:(?:\s|$)")
TITLE = re.compile(r"\A\s*#[ \t]+[^\n]*(?:\n|\Z)")
NOTES = re.compile(r"^##[ \t]+Notes[ \t]*#*[ \t]*$", re.MULTILINE | re.IGNORECASE)
SIGNS = re.compile(r"([\\*_`\[\]<])")  # what means something in Markdown
FIRST = re.compile(r"^(\s*)([#>+-]|\d+(?=[.)]))", re.MULTILINE)  # and at the beginning of a line


@dataclass
class About:
    """What such a file says."""

    fields: dict[str, Any] = field(default_factory=dict)
    text: str = ""
    notes: str = ""


@dataclass
class _Parts:
    """A file as it is written, line for line."""

    before: str = ""  # comments before the first field
    lines: dict[str, str] = field(default_factory=dict)  # those of each field, with what follows it
    fields: dict[str, Any] = field(default_factory=dict)
    title: str = ""
    text: str = ""
    rest: str = ""  # from `## Notes` on


def read(content: str) -> About:
    parts = _parts(content)
    notes = NOTES.sub("", parts.rest, count=1).strip()
    return About(parts.fields, parts.text.strip(), notes)


def _parts(content: str) -> _Parts:
    content = content.replace("\r\n", "\n")
    parts = _Parts()
    head = HEAD.match(content)
    if head:
        try:
            said = yaml.load(head[1], READER)
        except yaml.YAMLError as error:
            where = getattr(error, "context_mark", None) or getattr(error, "problem_mark", None)
            line = f"line {where.line + 2}" if where else "its fields"
            raise QaudioError(f"{line} cannot be read: {getattr(error, 'problem', error)}") from error  # fmt: skip
        if said is not None and not isinstance(said, dict):
            raise QaudioError("between the lines of `---` stand fields: `name: value`")
        parts.fields = {str(name): _plain(value) for name, value in (said or {}).items()}
        at = ""
        for line in head[1].splitlines(keepends=True):
            if found := FIELD.match(line):
                at = str(yaml.load(found[1], READER))
                parts.lines[at] = ""
            if at:
                parts.lines[at] += line
            else:
                parts.before += line
    body = content[head.end() :] if head else content
    if title := TITLE.match(body):
        parts.title, body = title[0].strip(), body[title.end() :]
    notes = NOTES.search(body)
    parts.text = body[: notes.start()] if notes else body
    parts.rest = body[notes.start() :] if notes else ""
    return parts


def _plain(value: Any) -> Any:
    """A date is what stands there: a text."""
    if isinstance(value, dict):
        return {str(name): _plain(one) for name, one in value.items()}
    if isinstance(value, list):
        return [_plain(one) for one in value]
    return value.isoformat() if isinstance(value, (datetime.date, datetime.datetime)) else value


# --- For the page ----------------------------------------------------------------------------------------

RENDERED = 2  # counts how `as_html` changes


def _renderer() -> MarkdownIt:
    """Without HTML of its own, and without pictures: the page asks for nothing from elsewhere."""
    made = MarkdownIt("commonmark", {"html": False}).disable("image")

    def outside(self: Any, tokens: Any, at: int, options: Any, env: Any) -> str:
        tokens[at].attrSet("target", "_blank")  # so that the music plays on
        tokens[at].attrSet("rel", "noreferrer")
        said: str = self.renderToken(tokens, at, options, env)
        return said

    made.add_render_rule("link_open", outside)
    return made


HTML = _renderer()


def as_html(text: str) -> str:
    """A text as the page shows it; its headings are beneath the page's own."""
    if not text.strip():
        return ""
    tokens = HTML.parse(text)
    for token in tokens:
        if token.type.startswith("heading_"):
            token.tag = f"h{min(6, int(token.tag[1]) + 1)}"
    said: str = HTML.renderer.render(tokens, HTML.options, {})
    return said


# qaudio's own templates, read as it starts, as the page's files are (`pages.py`).
TEMPLATES = {
    one.name: one.read_text("utf-8")
    for one in (resources.files("qaudio") / "data" / FOLDER).iterdir()
    if one.name.endswith((".md", ".html"))
}


def shown(kind: str, own: Path) -> str:
    """The HTML template: that of a vault, when it has one of its own, else qaudio's; without what it says of itself."""
    path = own / FOLDER / f"{kind}.html"
    content = path.read_text("utf-8") if path.is_file() else TEMPLATES[f"{kind}.html"]
    return re.sub(r"<!--.*?-->\s*", "", content, flags=re.DOTALL).strip()


# --- Templates -------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Template:
    head: str
    title: str
    body: str
    rest: str


def template(kind: str, own: Path | None = None) -> Template:
    """That of a vault, when it has one of its own, else qaudio's; `own`: the vault's `.qaudio`."""
    path = own / FOLDER / f"{kind}.md" if own else None
    if path and path.is_file():
        content = path.read_text("utf-8").replace("\r\n", "\n")
    else:
        content = TEMPLATES[f"{kind}.md"]
    head = HEAD.match(content)
    body = content[head.end() :] if head else content
    title = TITLE.match(body)
    body = body[title.end() :] if title else body
    notes = NOTES.search(body)
    return Template(
        head[1] if head else "",
        title[0].strip() if title else "",
        body[: notes.start()] if notes else body,
        body[notes.start() :] if notes else "",
    )


def filled(made: Template, values: Mapping[str, Any]) -> tuple[dict[str, Any], str, str]:
    """The fields that have a value, the title, and the text. A line, or a paragraph, whose value is not known is
    left out, and so is a heading with nothing under it."""
    fields: dict[str, Any] = {}
    for line in made.head.splitlines():
        name, colon, said = line.partition(":")
        if not colon or name.lstrip().startswith("#"):
            continue
        said = said.strip()
        alone = VALUE.fullmatch(said)
        value = values.get(alone[1]) if alone else _said(said, values)
        if value or not VALUE.search(said):
            fields[name.strip()] = value or None
    blocks: list[str] = []
    for block in re.split(r"\n{2,}", made.body.strip()):
        if one := _said(block, values):
            while blocks and _is_heading(one) and _level(blocks[-1]) >= _level(one):
                blocks.pop()
            blocks.append(one)
    while blocks and _is_heading(blocks[-1]):
        blocks.pop()
    return fields, _said(made.title, values) or "", "\n\n".join(blocks)


def _said(text: str, values: Mapping[str, Any]) -> str | None:
    """A text with its values; None when it has places for some, and none is known."""
    places = VALUE.findall(text)
    if places and not any(values.get(one) for one in places):
        return None
    return VALUE.sub(lambda place: _line(values.get(place[1])), text)


def _line(value: Any) -> str:
    if isinstance(value, list):
        return ", ".join(map(str, value))
    return "" if value is None else str(value)


def _is_heading(block: str) -> bool:
    return bool(re.fullmatch(r"#+[ \t][^\n]*", block))


def _level(block: str) -> int:
    """Of a heading, how deep it is; a text is above all of them."""
    return len(block) - len(block.lstrip("#")) if _is_heading(block) else 0


# --- Writing ---------------------------------------------------------------------------------------------


def written(
    there: str | None, made: Template, values: Mapping[str, Any], before: Mapping[str, Any] | None
) -> tuple[str, dict[str, Any]]:
    """What the file is to be, and what of it is qaudio's. `there`: what it is now, `before`: what qaudio wrote
    the last time. What the owner wrote, changed or took out stays so."""
    fields, title, text = filled(made, values)
    mine = {"fields": fields, "text": text}
    if there is None:
        head = "".join(_field(name, value) for name, value in fields.items())
        return _whole(head, title, text, made.rest or "## Notes\n"), mine
    parts = _parts(there)
    old: Mapping[str, Any] = (before or {}).get("fields", {})
    at: str | None = None  # the field before, so that a new one comes behind it
    for name, value in fields.items():
        if name in parts.fields:
            if name in old and parts.fields[name] == old[name] and value != old[name]:
                parts.lines[name] = _field(name, value) + _after(parts.lines[name])
            at = name
        elif name not in old:
            parts.lines = _behind(parts.lines, at, name, _field(name, value))
            at = name
    for name in set(old) - set(fields):
        if name in parts.fields and parts.fields[name] == old[name]:
            del parts.lines[name]  # what is not known any more
    now = parts.text.strip()
    if not now and not (before or {}).get("text") or before and now == before.get("text"):
        now = text
    else:
        now = parts.text.strip("\n")
    head = parts.before + "".join(parts.lines.values())
    return _whole(head, parts.title or title, now, parts.rest or "## Notes\n"), mine


def noted(there: str | None, made: Template, names: Mapping[str, str], text: str) -> str:
    """The file with these notes, and all else as it is. `names`: whom it is about, for a file that is not there yet."""
    content = (there if there is not None else written(None, made, names, None)[0]).replace("\r\n", "\n")  # fmt: skip
    rest = _parts(content).rest
    heading = NOTES.search(rest)
    text = text.replace("\r\n", "\n").strip()
    before = content[: len(content) - len(rest)].rstrip("\n")
    return f"{before}\n\n{heading[0] if heading else '## Notes'}\n" + (
        f"\n{text}\n" if text else ""
    )


def _whole(head: str, title: str, text: str, rest: str) -> str:
    parts = [one for one in (title, text.strip("\n"), rest.strip("\n")) if one]
    return f"---\n{head}---\n\n" + "\n\n".join(parts) + "\n"


def _field(name: str, value: Any) -> str:
    if value is None:
        return f"{name}:\n"
    said: str = yaml.dump({name: value}, None, WRITER, allow_unicode=True, sort_keys=False, width=100_000, default_flow_style=False)  # fmt: skip
    return said


def _after(lines: str) -> str:
    """The comments that follow a field's lines."""
    all = lines.splitlines(keepends=True)
    last = max((at for at, line in enumerate(all) if line.strip() and not line.startswith("#")), default=0)  # fmt: skip
    return "".join(all[last + 1 :])


def _behind(lines: dict[str, str], at: str | None, name: str, said: str) -> dict[str, str]:
    """The fields with a new one behind another, or before all."""
    if at is None:
        return {name: said, **lines}
    made = {}
    for one, there in lines.items():
        made[one] = there
        if one == at:
            made[name] = said
    return made


def escaped(text: str) -> str:
    """A plain text as Markdown: its signs mean nothing, and each of its lines is a paragraph."""
    said = FIRST.sub(r"\1\\\2", SIGNS.sub(r"\\\1", text))
    said = re.sub(r"^(\s*)\\(\d+)(?=[.)])", r"\1\2\\", said, flags=re.MULTILINE)
    return "\n\n".join(line.strip() for line in said.splitlines() if line.strip())
