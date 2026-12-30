"""A vault that is a Git repository: read safely, and its history carried over (Istanbul/Obsidian, D13 to D19; Rules, section 10).

A repository can name programs for Git to run: hooks, filters, monitors, helpers, transports. None is run here: each call switches
them off, only commands are used that write nothing, and no lock is taken in the vault.

`history` reads what `git fast-export` says of every commit that touched a note, follows each note through its renames, and can
write it to a new repository at the same time, by `git fast-import`. What is no note is left out: a link of the file system, a
name that is no text. The new repository is made as a whole each time, so it cannot differ from the vault's."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import IO, Iterable, Iterator, Mapping, Optional
from unicodedata import normalize

from caixa.collectors.inputs import InputError
from caixa.parallel import USUAL_WORKERS, in_parallel

from .vault import is_note

GIT = ".git"
#: What the box's branch is called when the vault has no branch checked out.
BRANCH = "main"
#: Caixa's own folder in the box's repository: `commits` says which commit is which, the vault's first.
OWN = "caixa"
#: What no repository's settings may decide.
_SAFE = {
    "core.fsmonitor": "false",
    "core.hooksPath": os.devnull,
    "core.attributesFile": os.devnull,
    "core.pager": "cat",
    "protocol.allow": "never",
    "safe.directory": "*",  # (it guards against programs in a repository's settings, and none is run)
    "gc.auto": "0",
    "maintenance.auto": "false",
    "diff.renameLimit": "1000",
}
_ENVIRONMENT = {
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_OPTIONAL_LOCKS": "0",
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_NO_LAZY_FETCH": "1",
    "LC_ALL": "C",
}
#: The notes of a vault, as `is_note` has them.
_NOTES = (":(icase)*.md", ":(exclude,glob)**/.*/**", ":(exclude,glob).*/**", ":(exclude,glob)**/.*")
_FILES = (b"100644", b"100755")
#: The settings of the box's repository: nothing is to change by itself in it, nor in the notes beside it.
_BOXES = {
    "core.logAllRefUpdates": "false",
    "core.symlinks": "false",
    "core.autocrlf": "false",
    "core.fileMode": "false",
    "gc.auto": "0",
}

INSTALL = (
    "On a Mac: xcode-select --install, or brew install git.",
    "On Linux: your system's package git. On Windows: https://git-scm.com.",
)


class GitError(InputError):
    """Git could not do what was asked."""


def installed() -> bool:
    if shutil.which("git") is None:
        return False
    try:  # (a Mac has a `git` that only offers to install it)
        return subprocess.run(["git", "--version"], capture_output=True, stdin=subprocess.DEVNULL).returncode == 0
    except OSError:
        return False


class Repository:
    """A repository, by its folder."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def command(self, *said: str) -> list[str]:
        settings = [part for name, value in _SAFE.items() for part in ("-c", f"{name}={value}")]
        return ["git", "--no-pager", *settings, "-C", str(self.folder), *said]

    def environment(self) -> dict[str, str]:
        kept = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        return {**kept, **_ENVIRONMENT, "GIT_CEILING_DIRECTORIES": str(self.folder.parent)}

    def start(self, *said: str, **how: object) -> "subprocess.Popen[bytes]":
        return subprocess.Popen(self.command(*said), env=self.environment(), **how)  # type: ignore[call-overload,no-any-return]

    def run(self, *said: str, given: bytes = b"") -> bytes:
        done = subprocess.run(self.command(*said), env=self.environment(), input=given, capture_output=True)
        if done.returncode:
            raise self.wrong(done.stderr)
        return done.stdout

    def wrong(self, said: bytes) -> GitError:
        lines = [line for line in said.decode("utf-8", "replace").splitlines() if line.strip()]
        return GitError(f"Git cannot read the repository {self.folder.name}.", lines[-3:])

    # --- the last commit ---

    def last(self, commit: str) -> str:
        """The last commit up to this one that touched a note; "" when none did."""
        said = self.run("rev-list", "-1", "--full-history", "--simplify-merges", commit, "--", *_NOTES)
        return said.decode().strip()

    def head(self) -> str:
        return self.run("rev-parse", "--verify", "HEAD^{commit}").decode().strip()

    def branch(self) -> str:
        """The branch that is checked out; "" when it is a commit by itself."""
        done = subprocess.run(self.command("symbolic-ref", "--short", "-q", "HEAD"), env=self.environment(), capture_output=True)
        return done.stdout.decode("utf-8", "replace").strip()

    def notes(self, commit: str) -> tuple[dict[str, str], list[str]]:
        """The notes of a commit: path, and what Git calls their text. And the names that are no text."""
        found, strange = {}, []
        for line in self.run("ls-tree", "-r", "-z", commit).split(b"\0"):
            about, _tab, name = line.partition(b"\t")
            if not name:
                continue
            mode, _kind, text = about.split(b" ")
            if mode not in _FILES:
                continue
            path = _text(name)
            if path is None:
                strange.append(name.decode("utf-8", "replace"))
            elif is_note(path):
                found[path] = text.decode()
        return found, [name for name in strange if is_note(name)]

    def contents(self, texts: Iterable[str]) -> dict[str, bytes]:
        """Texts by what Git calls them, as they are committed: no filter changes them."""
        wanted = list(dict.fromkeys(texts))
        if not wanted:
            return {}
        said = self.run("cat-file", "--batch", given="".join(f"{one}\n" for one in wanted).encode())
        found, at = {}, 0
        for one in wanted:
            end = said.index(b"\n", at)
            about = said[at:end].split(b" ")
            if len(about) != 3:
                raise GitError(f"The repository {self.folder.name} is not whole: a note of its last commit is missing.")
            size = int(about[2])
            found[one] = said[end + 1 : end + 1 + size]
            at = end + 2 + size
        return found

    def refs(self) -> dict[str, str]:
        said = self.run("for-each-ref", "--format=%(refname) %(objectname)").decode("utf-8", "replace")
        return dict(line.rsplit(" ", 1) for line in said.splitlines())


def of(folder: Path) -> Optional[Repository]:
    """The repository that a vault is: one of its own, with a commit (D13)."""
    if not os.path.lexists(folder / GIT):
        return None
    if not installed():
        raise InputError(f"{folder.name} is a Git repository, and Git is not installed on this computer.", list(INSTALL))
    found = Repository(folder)
    done = subprocess.run(
        found.command("rev-parse", "--verify", "-q", "HEAD^{commit}"), env=found.environment(), capture_output=True
    )
    if done.returncode == 0:
        return found
    found.run("rev-parse", "--git-dir")  # (says what is wrong with it)
    if found.branch() and not found.refs().get(f"refs/heads/{found.branch()}"):
        return None  # (nothing was ever committed)
    raise found.wrong(done.stderr or b"Its last commit cannot be read.")


def state(folder: Path) -> Optional[dict[str, str]]:
    """Where everything of the box's repository stands that a commit can hang on; `None` when it is no repository."""
    if not (folder / GIT).is_dir():
        return None
    found = Repository(folder)
    try:
        refs = found.refs()
        done = subprocess.run(found.command("rev-parse", "--verify", "-q", "HEAD"), env=found.environment(), capture_output=True)
    except GitError:
        return None
    return {**refs, "HEAD": done.stdout.decode().strip()} if done.returncode == 0 else refs


def ours(folder: Path) -> bool:
    """Whether the box's repository has nothing but what Caixa put there."""
    now = state(folder)
    return now is not None and set(now.values()) <= {here for _name, here in which(folder)}


def around(folder: Path) -> Optional[Path]:
    """The larger repository that a folder is somewhere in."""
    return next((one for one in folder.parents if os.path.lexists(one / GIT)), None)


def waiting(
    repository: Repository,
    there: Iterable[str],
    texts: Mapping[str, str],
    unread: Iterable[str] = (),
    workers: int = USUAL_WORKERS,
) -> list[str]:
    """The notes that are not as the last commit has them, line ends aside: Git is not asked, as it would run filters for that."""
    names = {normalize("NFC", path): path for path in there}  # (a Mac can write an accent in another way than Git does)
    committed = {normalize("NFC", path): path for path in texts}
    missing = {path for name, path in committed.items() if name not in names} - set(unread)
    found = [*missing, *(path for name, path in names.items() if name not in committed)]
    both = [(names[name], path) for name, path in committed.items() if name in names]
    kind = "sha256" if any(len(text) == 64 for text in texts.values()) else "sha1"

    def other(some: list[tuple[str, str]]) -> list[str]:
        """Those whose text is another. Git is asked for its own only where the bytes differ at all."""
        now = {}
        for here, path in some:
            try:
                data = repository.folder.joinpath(*here.split("/")).read_bytes()
            except OSError:
                continue
            if hashlib.new(kind, b"blob %d\0" % len(data) + data).hexdigest() != texts[path]:
                now[path] = data
        said = repository.contents(texts[path] for path in now)
        return [path for path, data in now.items() if _lines(data) != _lines(said[texts[path]])]

    parts = [both[at : at + 200] for at in range(0, len(both), 200)]
    in_parallel(parts, other, lambda _part, future: found.extend(future.result()), workers)
    return sorted(found)


def _lines(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


# --- the history ---


@dataclass(frozen=True)
class Version:
    """A text that a note once had. `commit`: its number in the export."""

    commit: int
    when: datetime
    path: str
    text: str  # what Git calls it


@dataclass
class Past:
    """A note through the history, under all its names."""

    versions: list[Version] = field(default_factory=list)
    names: list[str] = field(default_factory=list)  # its paths, the first one first

    def called(self, path: str) -> None:
        if not self.names or self.names[-1] != path:
            self.names.append(path)

    def when(self, text: str) -> datetime:
        """Since when it has the text it has."""
        return next((one.when for one in reversed(self.versions) if one.text == text), self.versions[-1].when)


@dataclass
class History:
    commits: list[tuple[int, str]] = field(default_factory=list)  # their numbers in the export, and in the vault
    notes: dict[str, Past] = field(default_factory=dict)  # of the last commit, by path
    before: Optional[dict[str, Past]] = None  # and of the commit that was asked for

    @property
    def last(self) -> str:
        return self.commits[-1][1] if self.commits else ""


@dataclass(frozen=True)
class _Entry:
    past: Past
    mode: bytes
    text: bytes  # its mark in the export, or its own name


class _Tree:
    """The notes at each commit, kept as what each one changed of its first parent's; 0 is before the first."""

    def __init__(self) -> None:
        self.now: dict[str, _Entry] = {}
        self.at = 0
        self.up, self.depth = {0: 0}, {0: 0}
        self.changes: dict[int, list[tuple[str, Optional[_Entry], Optional[_Entry]]]] = {0: []}

    def add(self, commit: int, parent: int, changes: Mapping[str, Optional[_Entry]]) -> None:
        self.go(parent)
        self.up[commit], self.depth[commit] = parent, self.depth[parent] + 1
        self.changes[commit] = [(path, self.now.get(path), entry) for path, entry in changes.items()]
        self._redo(commit)

    def go(self, to: int) -> None:
        ahead = []
        while self.depth[self.at] > self.depth[to]:
            self._undo()
        while self.depth[to] > self.depth[self.at]:
            ahead.append(to)
            to = self.up[to]
        while self.at != to:
            self._undo()
            ahead.append(to)
            to = self.up[to]
        for commit in reversed(ahead):
            self._redo(commit)

    def _undo(self) -> None:
        for path, old, _new in self.changes[self.at]:
            self._set(path, old)
        self.at = self.up[self.at]

    def _redo(self, commit: int) -> None:
        for path, _old, new in self.changes[commit]:
            self._set(path, new)
        self.at = commit

    def _set(self, path: str, entry: Optional[_Entry]) -> None:
        if entry is None:
            self.now.pop(path, None)
        else:
            self.now[path] = entry


@dataclass
class _Commit:
    mark: int = 0
    name: str = ""
    header: list[bytes] = field(default_factory=list)  # who and when, as Git writes it
    message: bytes = b""
    parents: list[int] = field(default_factory=list)
    changes: list[tuple[bytes, ...]] = field(default_factory=list)


def history(repository: Repository, commit: str, into: Optional[IO[bytes]] = None, branch: str = "", before: str = "") -> History:
    """Every commit up to this one that touched a note. `into`: where to write it for `git fast-import`, onto `branch`. `before`: a
    commit whose notes are asked for as well."""
    said = repository.start(
        "fast-export", "--signed-tags=strip", "--reencode=no", "--show-original-ids", "-M", "--full-history", "--simplify-merges",
        *([] if into else ["--no-data"]), commit, "--", *_NOTES,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
    )  # fmt: skip
    assert said.stdout is not None and said.stderr is not None
    try:
        found = _Reader(repository, said.stdout, into, branch, before).read()
        wrong = said.stderr.read()
        if said.wait():
            raise repository.wrong(wrong)
        return found
    finally:
        if said.poll() is None:
            said.kill()
        said.stdout.close()
        said.stderr.close()
        said.wait()


class _Reader:
    def __init__(self, repository: Repository, said: IO[bytes], into: Optional[IO[bytes]], branch: str, before: str) -> None:
        self.repository, self.said, self.into, self.branch, self.before = repository, said, into, branch, before
        self.tree = _Tree()
        self.found = History()
        self.instead: dict[int, int] = {0: 0}  # a commit → the one that stands for it, when it has no note itself
        self.texts: dict[bytes, str] = {}  # a text's mark → what Git calls it
        self.held: dict[bytes, bytes] = {}  # texts that no commit has used yet

    def read(self) -> History:
        now: Optional[_Commit] = None
        for line in iter(self.said.readline, b""):
            word, _space, rest = line.rstrip(b"\n").partition(b" ")
            if word in (b"commit", b"blob", b"reset", b"tag", b"done"):
                if now is not None:
                    self._commit(now)
                now = _Commit() if word == b"commit" else None
                if word == b"blob":
                    self._blob()
                elif word == b"commit":
                    assert now is not None
                    self._head(now)
            elif word == b"data":
                self.said.read(int(rest))  # (of a tag)
            elif now is None or not word:
                continue
            elif word in (b"from", b"merge"):
                now.parents.append(int(rest.lstrip(b":")))
            elif word in (b"M", b"D", b"R"):
                now.changes.append(_change(word, rest))
            else:
                raise GitError(f"Git says something of {self.repository.folder.name} that Caixa does not know: {_shown(line)}")
        if now is not None:
            self._commit(now)
        last = self.instead[max(self.instead)]
        self.tree.go(last)
        self.found.notes = {path: entry.past for path, entry in self.tree.now.items()}
        if self.into is not None:
            self.into.write(b"done\n")
            self.into.flush()
        return self.found

    def _blob(self) -> None:
        mark = self.said.readline().split(b" ")[1].strip()
        name = self.said.readline().split(b" ")[1].strip()
        self.texts[mark] = name.decode()
        self.held[mark] = self.said.read(int(self.said.readline().split(b" ")[1]))

    def _head(self, now: _Commit) -> None:
        for line in iter(self.said.readline, b""):
            word, _space, rest = line.rstrip(b"\n").partition(b" ")
            if word == b"mark":
                now.mark = int(rest.lstrip(b":"))
            elif word == b"original-oid":
                now.name = rest.decode()
            elif word == b"data":
                now.message = self.said.read(int(rest))
                return
            elif word == b"gpgsig":
                self.said.read(int(self.said.readline().split(b" ")[1]))
            else:
                now.header.append(line)

    def _commit(self, now: _Commit) -> None:
        parents = [one for one in dict.fromkeys(self.instead[one] for one in now.parents) if one]
        first = parents[0] if parents else 0
        touched = [path for path in (_text(change[-1]) for change in now.changes) if path is not None]
        others = []
        for parent in parents[1:]:
            self.tree.go(parent)
            others.append({path: self.tree.now[path] for path in touched if path in self.tree.now})
        self.tree.go(first)
        changes = self._changes(now, others)
        if not changes and len(parents) < 2:
            self.instead[now.mark] = first
        else:
            self.instead[now.mark] = now.mark
            self.tree.add(now.mark, first, changes)
            self.found.commits.append((now.mark, now.name))
            if self.into is not None:
                self._write(now, parents, changes)
        if now.name == self.before:
            self.found.before = {path: entry.past for path, entry in self.tree.now.items()}
        self.held.clear()

    def _changes(self, now: _Commit, others: list[dict[str, _Entry]]) -> dict[str, Optional[_Entry]]:
        """What a commit does to the notes. `others`: what its other parents have at the same paths."""
        made: dict[str, Optional[_Entry]] = {}
        when = _when(now.header)
        here = self.tree.now

        def at(path: Optional[str]) -> Optional[_Entry]:
            return None if path is None else made[path] if path in made else here.get(path)

        for word, *said in now.changes:
            path = _text(said[-1])
            if word == b"D":
                if path is not None and at(path):
                    made[path] = None
                continue
            if word == b"R":
                old = _text(said[0])
                was = at(old)
                if old is None or was is None:
                    continue
                made[old] = None
                if path is not None and is_note(path):
                    made[path] = now_it = next((one[path] for one in others if path in one and one[path].text == was.text), was)
                    now_it.past.called(path)
                continue
            mode, text = said[0], said[1]
            was = at(path)
            if path is None or mode not in _FILES or not is_note(path):
                if path is not None and was:
                    made[path] = None  # (a link of the file system took its place)
                continue
            brought = next((one[path] for one in others if path in one and one[path].text == text), None)
            past = brought.past if brought else was.past if was else Past()
            name = self.texts.get(text) or text.decode()
            known = was is not None and was.text == text or others and any(one.text == name for one in past.versions)
            if brought is None and not known:
                past.versions.append(Version(now.mark, when, path, name))
            past.called(path)
            made[path] = _Entry(past, mode, text)
        return {path: entry for path, entry in made.items() if not _same(entry, here.get(path))}

    def _write(self, now: _Commit, parents: list[int], changes: Mapping[str, Optional[_Entry]]) -> None:
        assert self.into is not None
        used = dict.fromkeys(entry.text for entry in changes.values() if entry is not None and entry.text in self.held)
        said = [b"blob\nmark %s\ndata %d\n%s\n" % (mark, len(self.held[mark]), self.held[mark]) for mark in used]
        said.append(b"commit refs/heads/%s\nmark :%d\n" % (self.branch.encode(), now.mark))
        said += now.header
        said.append(b"data %d\n%s\n" % (len(now.message), now.message))
        said += [b"%s :%d\n" % (b"merge" if number else b"from", parent) for number, parent in enumerate(parents)]
        said += [b"D %s\n" % _quoted(path) for path, entry in changes.items() if entry is None]
        said += [
            b"M %s %s %s\n" % (entry.mode, entry.text, _quoted(path)) for path, entry in changes.items() if entry is not None
        ]
        self.into.write(b"".join(said) + b"\n")


def _same(one: Optional[_Entry], other: Optional[_Entry]) -> bool:
    if one is None or other is None:
        return one is other
    return (one.mode, one.text) == (other.mode, other.text)


_ESCAPED = re.compile(rb'\\([abfnrtv"\\]|[0-7]{3})')
_SIGNS = {b"a": b"\a", b"b": b"\b", b"f": b"\f", b"n": b"\n", b"r": b"\r", b"t": b"\t", b"v": b"\v", b'"': b'"', b"\\": b"\\"}
_PATH = re.compile(rb'"((?:[^"\\]|\\.)*)"|([^ ]+)')


def _unquoted(path: bytes) -> bytes:
    if not path.startswith(b'"'):
        return path
    return _ESCAPED.sub(lambda one: _SIGNS.get(one.group(1)) or bytes([int(one.group(1), 8)]), path[1:-1])


def _quoted(path: str) -> bytes:
    return b'"' + path.encode().replace(b"\\", b"\\\\").replace(b'"', b'\\"').replace(b"\n", b"\\n") + b'"'


def _change(word: bytes, rest: bytes) -> tuple[bytes, ...]:
    """`M <mode> <text> <path>`, `D <path>` or `R <old> <new>`, with their names as they are."""
    if word == b"M":
        mode, text, path = rest.split(b" ", 2)
        return word, mode, text, _unquoted(path)
    if word == b"D":
        return word, _unquoted(rest)
    old = _PATH.match(rest)
    assert old is not None
    return word, _unquoted(old.group(0)), _unquoted(rest[old.end() + 1 :])


def _text(name: bytes) -> Optional[str]:
    try:
        return name.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _shown(line: bytes) -> str:
    return line.decode("utf-8", "replace").strip()[:80]


_WHEN = re.compile(rb"> (-?\d+) ([+-])(\d{2})(\d{2})$")


def _when(header: list[bytes]) -> datetime:
    """When a commit was written, by its author."""
    for line in sorted(header, key=lambda one: not one.startswith(b"author ")):
        found = _WHEN.search(line.rstrip(b"\n"))
        if found:
            minutes = min(int(found.group(3)) * 60 + int(found.group(4)), 24 * 60 - 1)
            zone = timezone(timedelta(minutes=-minutes if found.group(2) == b"-" else minutes))
            try:
                return datetime.fromtimestamp(int(found.group(1)), zone)
            except (OverflowError, ValueError, OSError):
                break
    return datetime.fromtimestamp(0, timezone.utc)


# --- a repository of the box's own ---


def carry_over(repository: Repository, commit: str, branch: str, at: Path) -> tuple[History, str]:
    """Make a repository of the notes in the folder `at`, which must not be there, with every commit that touched one. Gives the
    history, and the last commit's name in it."""
    at.mkdir(parents=True)
    made = Repository(at)
    branch = branch or BRANCH
    kind = "sha256" if len(commit) == 64 else "sha1"
    made.run("init", "-q", "--template=", f"--object-format={kind}")
    for name, value in _BOXES.items():
        made.run("config", name, value)
    made.run("symbolic-ref", "HEAD", f"refs/heads/{branch}")
    own = at / GIT / OWN
    own.mkdir()
    marks = own / "marks"
    writing = made.start(
        "fast-import",
        "--quiet",
        "--done",
        f"--export-marks={marks}",
        stdin=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
    )
    assert writing.stdin is not None and writing.stderr is not None
    try:
        try:
            found = history(repository, commit, writing.stdin, branch)
            writing.stdin.close()
        except BrokenPipeError:
            raise made.wrong(writing.stderr.read()) from None
        wrong = writing.stderr.read()
        if writing.wait():
            raise made.wrong(wrong)
    finally:
        if writing.poll() is None:
            writing.kill()
        for pipe in (writing.stdin, writing.stderr):
            try:
                pipe.close()
            except BrokenPipeError:
                pass
        writing.wait()
    names = dict(line.split(" ", 1) for line in marks.read_text().splitlines())
    marks.unlink()
    (own / "commits").write_text("".join(f"{name} {names[f':{mark}']}\n" for mark, name in found.commits), "ascii")
    if found.commits:
        made.run("read-tree", "HEAD")
    return found, names[f":{found.commits[-1][0]}"] if found.commits else ""


def which(at: Path) -> Iterator[tuple[str, str]]:
    """The commits of the box's repository at `at`: their names in the vault, and here."""
    try:
        lines = (at / GIT / OWN / "commits").read_text("ascii").splitlines()
    except OSError:
        return
    for line in lines:
        name, _space, here = line.partition(" ")
        yield name, here


__all__ = [
    "GitError",
    "History",
    "Past",
    "Repository",
    "Version",
    "around",
    "carry_over",
    "history",
    "installed",
    "of",
    "ours",
    "state",
    "waiting",
    "which",
]
