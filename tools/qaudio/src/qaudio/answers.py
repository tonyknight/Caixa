"""What the owner says about names, in `.qaudio/names.yaml`: which are one, which are not, which stand for
several, and which page is about someone (Rules, section 6). It may be written by hand."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Sequence

import yaml

from qaudio import names
from qaudio.errors import QaudioError
from qaudio.files import write_text

FILE = "names.yaml"
HEAD = "# Who is who. qaudio follows this at the next import or scan. Notes of your own behind a # are not kept when qaudio writes here.\n"
PARTS = {
    "same": "Each name as it should be shown, and the other ways it is written.",
    "different": "These are not one, whatever they look like.",
    "several": "A name that stands for several.",
    "links": "A page elsewhere about someone, or several.",
    "leave": "Nothing is looked up about these.",
    "back": "The way back to what this vault is part of: its name, and a link.",
}
WEB = re.compile(r"https?://\S+", re.IGNORECASE)
# What begins otherwise is a path from the vault's folder, as it is written in a web page.
ELSEWHERE = re.compile(r"[a-z][a-z0-9+.-]*:|[/\\]|.*[\x00-\x1f]", re.IGNORECASE | re.DOTALL)
WHO = re.compile(r"https?://(?:[\w-]+\.)?(?:musicbrainz|wikidata)\.org/", re.IGNORECASE)


@dataclass(frozen=True)
class Back:
    """The way back to another program."""

    name: str
    link: str


@dataclass
class Answers:
    same: dict[str, list[str]] = field(default_factory=dict)
    different: list[list[str]] = field(default_factory=list)
    several: dict[str, list[str]] = field(default_factory=dict)
    links: dict[str, list[str]] = field(default_factory=dict)
    leave: list[str] = field(default_factory=list)
    back: Back | None = None

    def __post_init__(self) -> None:
        self._work_out()

    def _work_out(self) -> None:
        self._own: dict[str, str] = {}  # names written alike that are not one: a key for each
        for some in self.different:
            seen: set[str] = set()
            for name in some:
                key = names.key(name)
                if key in seen:
                    self._own[_exact(name)] = f"{key} {_exact(name)}"
                seen.add(key)
        self._first: dict[str, str] = {}  # by a key: that of the name that is shown
        self.chosen: dict[str, str] = {}
        for shown, others in self.same.items():
            first = self._first.get(self._key(shown), self._key(shown))
            self.chosen[first] = shown
            for one in (shown, *others):
                self._first[self._key(one)] = first
        self._apart = {
            frozenset((self.key(one), self.key(other)))
            for some in self.different for at, one in enumerate(some) for other in some[at + 1 :]
        }  # fmt: skip
        self._several = {self._key(name): who for name, who in self.several.items()}
        self._links = {self.key(name): "\n".join(some) for name, some in self.links.items()}
        self._leave = {self.key(name) for name in self.leave}

    def _key(self, name: str) -> str:
        return self._own.get(_exact(name)) or names.key(name)

    def key(self, name: str) -> str:
        """How a name is compared, when the owner is heard."""
        key = self._key(name)
        return self._first.get(key, key)

    def apart(self, one: str, other: str) -> bool:
        """Whether two keys are said to be different."""
        return frozenset((one, other)) in self._apart

    def who(self, name: str) -> list[str] | None:
        """Those a name stands for, if the owner says so."""
        return self._several.get(self._key(name))

    def link(self, key: str) -> str | None:
        """The pages about someone, a line for each."""
        return self._links.get(key)

    def leaves(self, key: str) -> bool:
        """Whether nothing is to be looked up about someone."""
        return key in self._leave

    # --- answering ---

    def say_same(self, shown: str, other: str) -> None:
        """These are one, to be shown as the first."""
        others: list[str] = []
        for name in [
            name for name in self.same if self.key(name) in (self.key(shown), self.key(other))
        ]:
            others += [name, *self.same.pop(name)]
        everyone = dict.fromkeys(one for one in (*others, other) if one != shown)
        self.different = [some for some in self.different if not {shown, other} <= set(some)]
        self.same[shown] = list(everyone)
        self._work_out()

    def say_different(self, one: str, other: str) -> None:
        self.different.append([one, other])
        self._work_out()

    def say_link(self, name: str, page: str) -> None:
        """This page at MusicBrainz or Wikidata is about them: it takes the place of another there."""
        others = [
            link
            for one in [one for one in self.links if self.key(one) == self.key(name)]
            for link in self.links.pop(one)
        ]
        self.links[name] = [*(one for one in others if not WHO.match(one)), page]
        self._work_out()

    def say_pages(self, name: str, pages: Sequence[str]) -> None:
        """These are the pages elsewhere about them, beside the one that says who they are."""
        there = [
            link
            for one in [one for one in self.links if self.key(one) == self.key(name)]
            for link in self.links.pop(one)
        ]
        links = list(dict.fromkeys((*(one for one in there if WHO.match(one)), *pages)))
        if links:
            self.links[name] = links
        self._work_out()

    def say_leave(self, name: str) -> None:
        """Nothing is to be looked up about them."""
        if not self.leaves(self.key(name)):
            self.leave.append(name)
            self._work_out()

    def text(self) -> str:
        """All that says who is who, as JSON, to see whether it was changed."""
        return json.dumps(
            [self.same, self.different, self.several, self.links],
            ensure_ascii=False,
            sort_keys=True,
        )


def _exact(name: str) -> str:
    return " ".join(name.casefold().split())


def may_lead(link: str) -> bool:
    """Whether it is a web address, or a path from the vault's folder."""
    return bool(WEB.fullmatch(link) or link and not ELSEWHERE.match(link))


def of(text: str) -> Answers:
    return Answers(*json.loads(text)) if text else Answers()


def read(path: Path) -> Answers:
    """What the file says; nothing when there is none."""
    try:
        said = yaml.safe_load(path.read_text("utf-8"))
    except FileNotFoundError:
        return Answers()
    except (yaml.YAMLError, UnicodeDecodeError) as error:
        raise QaudioError(f"{path} cannot be read: {error}") from error
    if said is None:
        return Answers()

    def refuse(what: str) -> QaudioError:
        return QaudioError(f"{path}: {what}")

    if not isinstance(said, dict) or set(said) - set(PARTS):
        raise refuse(f"only {', '.join(f'`{part}`' for part in PARTS)} are known here.")

    def text(value: Any, part: str) -> str:
        """A name of digits, such as 311, is a number to YAML."""
        if (
            isinstance(value, bool)
            or not isinstance(value, (str, int, float))
            or not str(value).strip()
        ):
            raise refuse(
                f"under `{part}`, {value!r} should be a name. Names that YAML takes for something else are written in quotes."
            )
        return str(value).strip()

    def lists(part: str) -> dict[str, list[str]]:
        found = said.get(part) or {}
        if not isinstance(found, dict):
            raise refuse(
                f"under `{part}` stands each name with a list behind it: `Name: [another, a third]`."
            )
        return {
            text(name, part): [
                text(one, part) for one in (others if isinstance(others, list) else [others])
            ]
            for name, others in found.items()
        }

    different = said.get("different") or []
    if not isinstance(different, list) or not all(
        isinstance(some, list) and len(some) > 1 for some in different
    ):
        raise refuse("under `different` stand lists of two names or more: `- [one, another]`.")
    leave = said.get("leave") or []
    if not isinstance(leave, list):
        raise refuse("under `leave` stands a list of names: `- Name`.")
    links = said.get("links") or {}
    if not isinstance(links, dict):
        raise refuse("under `links` stands each name with an address behind it.")

    def address(value: Any, part: str) -> str:
        link = text(value, part)
        if not may_lead(link):
            raise refuse(
                f"under `{part}`, {link!r} should be a web address, or a path from the vault's folder."
            )
        return link

    back = said.get("back")
    if back and not (isinstance(back, dict) and set(back) == {"name", "link"}):
        raise refuse("under `back` stand a `name` and a `link`.")
    return Answers(
        lists("same"), [[text(one, "different") for one in some] for some in different], lists("several"),
        {text(name, "links"): [address(one, "links") for one in (some if isinstance(some, list) else [some])] for name, some in links.items()},
        [text(name, "leave") for name in leave],
        Back(text(back["name"], "back"), address(back["link"], "back")) if back else None,
    )  # fmt: skip


def write(path: Path, answers: Answers) -> None:
    lines = [HEAD]
    for part, what in PARTS.items():
        said = getattr(answers, part)
        if part == "links":
            said = {name: some[0] if len(some) == 1 else some for name, some in said.items()}
        elif isinstance(said, Back):
            said = asdict(said)
        lines.append(f"# {what}\n")
        shown = yaml.safe_dump(
            {part: said},
            allow_unicode=True,
            sort_keys=False,
            width=1000,
            default_flow_style=False if part in ("links", "leave", "back") else None,
        )
        lines.append(shown if said else f"{part}:\n")
    write_text(path, "".join(lines))
