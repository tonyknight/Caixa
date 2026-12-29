"""Who is a person and what is a subject among the tags of home videos (Rules, section 7).

`.qvideo/tags.yaml` has the owner's answers and may be written by hand. `.qvideo/people.json` is written by another program
that knows people: how each is called, their other names, a page about them, and the way back to that program. The owner says
what something is; the program, how a person is called.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterator, Sequence

import yaml

from qvideo.answers import may_lead
from qvideo.errors import QvideoError
from qvideo.files import write_text
from qvideo.metadata import key

FILE = "tags.yaml"
PEOPLE = "people.json"
VERSION = 1  # of people.json
HEAD = "# Who and what the tags in the names of these videos are. qvideo follows this at the next import or scan. Notes of your own\n# behind a # are not kept when qvideo writes here.\n"
PARTS = {
    "people": "Who is a person, and the other ways each is written.",
    "subjects": "What is something else: an event, a place, a thing.",
    "none": "What is no tag at all, such as a remark in brackets.",
}
KINDS = {"people": "person", "subjects": "subject", "none": "none"}


@dataclass
class Answers:
    """What the owner says: each name as it should be shown, with the other ways it is written."""

    people: dict[str, list[str]] = field(default_factory=dict)
    subjects: dict[str, list[str]] = field(default_factory=dict)
    none: list[str] = field(default_factory=list)

    def say(self, name: str, part: str) -> None:
        """This is a person (`people`), a subject, or nothing: and so are the other ways it is written."""
        shown, others = name, list[str]()
        for one in (self.people, self.subjects):
            for there in [there for there, more in one.items() if _has((there, *more), name)]:
                shown, others = there, one.pop(there)
        self.none = [one for one in self.none if key(one) != key(name)]
        if part == "none":
            self.none += [shown, *others]
        else:
            self._part(part)[shown] = others

    def unsay(self, name: str) -> None:
        """Nothing is said of this, however it is written: it is asked about again."""
        for one in (self.people, self.subjects):
            one.pop(next((there for there in one if key(there) == key(name)), ""), None)
            for there, more in one.items():
                one[there] = [other for other in more if key(other) != key(name)]
        self.none = [one for one in self.none if key(one) != key(name)]

    def _part(self, part: str) -> dict[str, list[str]]:
        return {"people": self.people, "subjects": self.subjects}[part]

    def say_same(self, name: str, shown: str, part: str = "people") -> None:
        """This is another way to write one, who or which is `part` when nothing was said of it yet."""
        both = [
            (one, there)
            for one in (self.people, self.subjects)
            for there, more in one.items()
            if _has((there, *more), shown)
        ]
        if not both:
            self.say(shown, part)
            both = [(self._part(part), shown)]
        [(where, first)] = both
        mine = [name]
        for one in (self.people, self.subjects):
            for there in [there for there, more in one.items() if there != first and _has((there, *more), name)]:  # fmt: skip
                mine += [there, *one.pop(there)]
        self.none = [one for one in self.none if key(one) != key(name)]
        known = {key(one) for one in (first, *where[first])}
        where[first] += [one for one in dict.fromkeys(mine) if key(one) not in known]


def _has(names: Sequence[str], name: str) -> bool:
    return key(name) in map(key, names)


@dataclass(frozen=True)
class Person:
    """One person, as another program knows them; `link` is a page about them."""

    name: str
    names: tuple[str, ...] = ()
    link: str | None = None


@dataclass(frozen=True)
class Back:
    """Where the way back leads, and what it is called."""

    name: str
    link: str


@dataclass(frozen=True)
class People:
    people: tuple[Person, ...] = ()
    back: Back | None = None


@dataclass(eq=False)
class One:
    """A person, a subject or nothing, by all that was said of it."""

    name: str
    kind: str
    said_by: str
    names: list[str]
    link: str | None = None


class Said:
    """What the owner and the other program say together."""

    def __init__(self, answers: Answers | None = None, people: People | None = None) -> None:
        self.answers, self.people = answers or Answers(), people or People()
        self.back = self.people.back
        self._by_key: dict[str, One] = {}
        for one in self._answered():
            for name in one.names:
                there = self._by_key.setdefault(key(name), one)
                if there is not one and (one.kind, there.kind) != ("none", "none"):
                    raise QvideoError(f"“{name}” stands there twice: for {there.name}, and for {one.name}.")  # fmt: skip
        for person in self.people.people:
            self._bring(person)
        self._keys: dict[One, str] = {}  # the one that each is kept by
        for its, one in self._by_key.items():
            if its == key(one.name) or one not in self._keys:
                self._keys[one] = its

    def _answered(self) -> Iterator[One]:
        said = self.answers
        for name, others in said.people.items():
            yield One(name, "person", "owner", [name, *others])
        for name, others in said.subjects.items():
            yield One(name, "subject", "owner", [name, *others])
        for name in said.none:
            yield One(name, "none", "owner", [name])

    def _bring(self, person: Person) -> None:
        """A person of the other program: whoever has one of their names is them, but for what the owner says is no person."""
        names = [person.name, *person.names]
        there = list(dict.fromkeys(one for name in names if (one := self._by_key.get(key(name))) and one.kind == "person"))  # fmt: skip
        one = there[0] if there else One(person.name, "person", "program", [])
        for other in there[1:]:
            one.names += other.names
        one.name, one.link = person.name, person.link
        for name in [*one.names, *names]:
            if (now := self._by_key.get(key(name))) is None or now in there:
                self._by_key[key(name)] = one
                if name not in one.names:
                    one.names.append(name)

    def key(self, tag: str) -> str:
        """How a tag is kept, when everyone is heard."""
        one = self._by_key.get(key(tag))
        return self._keys[one] if one else key(tag)

    def of(self, its: str) -> One | None:
        """What is said of the tag that is kept so."""
        return self._by_key.get(its)

    def text(self) -> str:
        """All of it as JSON, to see whether it was changed, and to have it as it was followed."""
        return json.dumps([asdict(self.answers), asdict(self.people)], ensure_ascii=False, sort_keys=True)  # fmt: skip


def of(text: str) -> Said:
    """The other way."""
    if not text:
        return Said()
    said, known = json.loads(text)
    people = tuple(Person(one["name"], tuple(one["names"]), one["link"]) for one in known["people"])
    return Said(Answers(**said), People(people, Back(**known["back"]) if known["back"] else None))


def followed(database: sqlite3.Connection) -> Said:
    """What was said when it was last followed."""
    [(said,)] = database.execute("SELECT answers_said FROM cx_vault")
    return of(json.loads(said).get("tags", "") if said else "")


def waiting(database: sqlite3.Connection) -> list[tuple[str, int, str]]:
    """The tags of which nobody has said what they are, those of the most videos first: each with how many, and the path of one."""
    return database.execute(
        "SELECT tag, count(DISTINCT video_id) AS many, min(file_path) FROM cx_tag JOIN cx_video_tag USING (tag_id) JOIN cx_video USING (video_id)"
        " WHERE kind IS NULL AND missing_since IS NULL GROUP BY tag_id ORDER BY many DESC, tag_key"
    ).fetchall()  # fmt: skip


def called(database: sqlite3.Connection, name: str) -> tuple[str, str | None] | None:
    """Who or what here has this name, as it is shown, and what it is."""
    found: tuple[str, str | None] | None = database.execute("SELECT tag, kind FROM cx_tag WHERE tag_key = ? AND kind IS NOT 'none'", (followed(database).key(name),)).fetchone()  # fmt: skip
    return found


# --- the files -------------------------------------------------------------------------------------------


def read(folder: Path) -> Said:
    """What both files in this folder say; nothing where there is none. One that is wrong is an error that says where."""
    answers, people = read_answers(folder / FILE), read_people(folder / PEOPLE)
    try:
        return Said(answers, people)
    except QvideoError as error:
        raise QvideoError(f"{folder / FILE}: {error}") from error


def read_answers(path: Path) -> Answers:
    try:
        said = yaml.safe_load(path.read_text("utf-8"))
    except FileNotFoundError:
        return Answers()
    except (yaml.YAMLError, UnicodeDecodeError) as error:
        raise QvideoError(f"{path} cannot be read: {error}") from error
    if said is None:
        return Answers()

    def refuse(what: str) -> QvideoError:
        return QvideoError(f"{path}: {what}")

    if not isinstance(said, dict) or set(said) - set(PARTS):
        raise refuse(f"only {', '.join(f'`{part}`' for part in PARTS)} are known here.")

    def text(value: Any, part: str) -> str:
        if isinstance(value, bool) or not isinstance(value, (str, int, float)) or not key(str(value)):  # fmt: skip
            raise refuse(f"under `{part}`, {value!r} should be a tag. One that YAML takes for something else is written in quotes.")  # fmt: skip
        return str(value).strip()

    def lists(part: str) -> dict[str, list[str]]:
        found = said.get(part) or {}
        if isinstance(found, list):  # (a plain list of names is as clear)
            found = dict.fromkeys(text(one, part) for one in found)
        if not isinstance(found, dict):
            raise refuse(f"under `{part}` stands each name, with a list of the other ways it is written: `Name: [another]`.")  # fmt: skip
        return {
            text(name, part): [text(one, part) for one in (others if isinstance(others, list) else [others]) if one is not None]
            for name, others in found.items()
        }  # fmt: skip

    none = said.get("none") or []
    if not isinstance(none, list):
        raise refuse("under `none` stands a list: `[copy, final]`.")
    return Answers(lists("people"), lists("subjects"), [text(one, "none") for one in none])


def write(path: Path, answers: Answers) -> None:
    lines = [HEAD]
    for part, what in PARTS.items():
        said = getattr(answers, part)
        shown = yaml.safe_dump({part: said}, allow_unicode=True, sort_keys=False, width=1000, default_flow_style=None)  # fmt: skip
        lines += [f"# {what}\n", shown if said else f"{part}:\n"]
    write_text(path, "".join(lines))


def read_people(path: Path) -> People:
    try:
        said = json.loads(path.read_text("utf-8"))
        return _people(said)
    except FileNotFoundError:
        return People()
    except QvideoError as error:
        raise QvideoError(f"{path}: {error}") from error
    except ValueError as error:
        raise QvideoError(f"{path} cannot be read: {error}") from error


def write_people(path: Path, people: Sequence[Person], back: Back | None = None) -> bool:
    """Write the file for another program; False when it says so already."""
    said: dict[str, Any] = {"people_version": VERSION}
    if back:
        said["back"] = asdict(back)
    said["people"] = [{name: value for name, value in asdict(one).items() if value} for one in people]  # fmt: skip
    text = json.dumps(said, ensure_ascii=False, indent=1) + "\n"
    _people(json.loads(text))  # (so that nothing is written that could not be read)
    return write_text(path, text)


def _people(said: Any) -> People:
    _parts(said, {"people_version", "back", "people"}, "the file")
    if (version := said.get("people_version")) != VERSION:
        raise QvideoError(f"its people_version should be {VERSION}, and is {version}.")
    back, listed = said.get("back"), said.get("people") or []
    whose: dict[str, Person] = {}
    if back is not None:
        _parts(back, {"name", "link"}, "back")
        back = Back(_text(back, "name", "back"), _link(back, "back"))
    if not isinstance(listed, list):
        raise QvideoError("`people` should be a list.")
    people = []
    for number, one in enumerate(listed, start=1):
        where = f"person {number}"
        _parts(one, {"name", "names", "link"}, where)
        names = one.get("names") or []
        if not isinstance(names, list) or not all(isinstance(each, str) and key(each) for each in names):  # fmt: skip
            raise QvideoError(f"{where}: `names` should be a list of names.")
        person = Person(_text(one, "name", where), tuple(" ".join(each.split()) for each in names), _link(one, where) if one.get("link") else None)  # fmt: skip
        for name in (person.name, *person.names):
            if whose.setdefault(key(name), person) is not person:
                raise QvideoError(f"“{name}” is given to two people, {whose[key(name)].name} and {person.name}.")  # fmt: skip
        people.append(person)
    return People(tuple(people), back)


def _parts(said: Any, known: set[str], where: str) -> None:
    if not isinstance(said, dict) or set(said) - known:
        raise QvideoError(f"{where} should have {', '.join(f'`{one}`' for one in sorted(known))}, and nothing else.")  # fmt: skip


def _text(said: dict[str, Any], part: str, where: str) -> str:
    value = said.get(part)
    if not isinstance(value, str) or not key(value):
        raise QvideoError(f"{where} needs a `{part}`.")
    return " ".join(value.split())


def _link(said: dict[str, Any], where: str) -> str:
    link = said.get("link")
    if not isinstance(link, str) or not may_lead(link):
        raise QvideoError(f"{where}: `link`, {link!r}, should be a web address, or a path from the vault's folder.")  # fmt: skip
    return link
