"""What the owner says about names, in `.qaudio/names.yaml`: which are one, which are not, which stand for
several, and which page is about someone (Rules, section 6). It may be written by hand."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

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
    "links": "A page elsewhere about someone.",
    "leave": "Nothing is looked up about these.",
}


@dataclass
class Answers:
    same: dict[str, list[str]] = field(default_factory=dict)
    different: list[list[str]] = field(default_factory=list)
    several: dict[str, list[str]] = field(default_factory=dict)
    links: dict[str, str] = field(default_factory=dict)
    leave: list[str] = field(default_factory=list)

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
        self._links = {self.key(name): link for name, link in self.links.items()}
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
        """This page is about them."""
        self.links = {
            one: link for one, link in self.links.items() if self.key(one) != self.key(name)
        }
        self.links[name] = page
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
    return Answers(
        lists("same"), [[text(one, "different") for one in some] for some in different], lists("several"),
        {text(name, "links"): text(link, "links") for name, link in links.items()},
        [text(name, "leave") for name in leave],
    )  # fmt: skip


def write(path: Path, answers: Answers) -> None:
    lines = [HEAD]
    for part, what in PARTS.items():
        said = getattr(answers, part)
        lines.append(f"# {what}\n")
        shown = yaml.safe_dump(
            {part: said},
            allow_unicode=True,
            sort_keys=False,
            width=1000,
            default_flow_style=False if part in ("links", "leave") else None,
        )
        lines.append(shown if said else f"{part}:\n")
    write_text(path, "".join(lines))
