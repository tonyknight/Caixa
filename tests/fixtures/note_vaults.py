"""Made-up Obsidian vaults of the synthetic family (Istanbul/Obsidian, R1), made by code each time.

- `folder(at)`: the small vault, with every rule of the Rules in it; `LINKS` says where each of its links leads.
- `repository(at)`: the same vault as a Git repository with a past. `Repository` changes it further.
- `hostile(at)`: notes that would run, load or send something, in a repository whose settings run programs.
- `large(at)`, `large_history(at)`: 10,000 notes, as a folder and as a repository with 1,500 commits.
"""

from __future__ import annotations

import os
import random
import shutil
import subprocess
import unicodedata
from pathlib import Path
from typing import Iterator, Mapping, Optional, Union

MARIA = ("Maria Costa", "maria@example.invalid")
RUI = ("Rui Prado", "rui@example.invalid")

BOAT = """\
---
tags: [boat, lake/house]
aliases:
  - The boat
created: 2020-08-21
owner: "[[Ana Cruz]]"
link: "[[Trips/Lake|the lake]]"
---

# Boat

The boat is on [[Trips/Lake|the lake]] all summer. ^a1b2

![[boat.jpg|300]]

## Costs

| What | Where |
|---|---|
| Paint | [[Trips/Lake\\|the lake]] |

### 2020

- Paint, 40 euros ^paint
- Rope

## Sails

Two of them. See [[#Costs]].
"""

LAKE = """\
We took [[Projects/Boat]] out, with [[People/Ana Cruz|Mum]] and [[Rui Prado]].

![[Boat#Costs]]

Next time: [[Winter]]. #boat #Boat #lake/swimming

`[[Not a link]] #nottag` and %%[[Nor this]] #northis%%
"""

EVERYTHING = """\
---
Tag: all
alias: All of it, The lot
Date Created: 2021-03-03 10:30
done: true
last:
sure: yes
---
One line
and the next, with ==words==, ==\U0001f534red ones== and ~~gone~~ ones.

- [ ] open
- [x] done
- [?] asked

> [!tip]- Folded
> With [[Projects/Boat]] in it.
> > [!FAQ]
> > Inside.

> [!nonsense]
> As a note.

A footnote[^1] and another.^[Inline, about the [[Three laws]].]

[^1]: The first.

Inline $e^{i\\pi} = -1$, and

$$
a^2 + b^2 = c^2
$$

```mermaid
graph TD
A[Boat] --> B[Lake]
```

```dataview
LIST FROM #boat
```

%%
A comment over
several lines, with [[Winter]]
%%

[the boat](Projects/Boat.md), [laws](Three%20laws), [laws too](<Three laws.md>), [costs](Projects/Boat.md#Costs)
[site](https://example.org), ![a boat](https://example.org/boat.jpg), ![a boat](Files/boat.jpg), [[Contract.pdf]], ![[Plan.canvas]]
[[Version 2.0]], [[projects/boat.md#costs#2020]], [[Projects/Boat#^a1b2]], [[/Boat]], [[The boat]]

Tags: #\u00c1gua #to_do #y1984 #1984 C#none (#boat) #boat/repairs. #\U0001f6a4

<details><summary>More</summary>Some <b>bold</b> text</details>
"""

#: The notes of the small vault: path, and text (or bytes).
NOTES: dict[str, Union[str, bytes]] = {
    "Projects/Boat.md": BOAT,
    "Old/Projects/Boat.md": "The one before. Not [[Boat]].\n",
    "Trips/Lake.md": LAKE,
    "People/Ana Cruz.md": "---\naliases: [Mum]\n---\nMy mother. She loves the [[Lake]].\n",
    "Journal/2020-08-21.md": "Out with [[Boat]] today. #journal\n",
    "Journal/2020-08-22.md": "Rain. Yesterday: [[2020-08-21]]\n",
    "Journal/2020-08-23 Dinner.md": "With [[Teo Cruz]].\n",
    "Three laws.md": "1. One\n2. Two\n3. Three\n",
    "Version 2.0.md": "---\n{\"tags\": [\"journal\"], \"date\": \"2022-02\"}\n---\nNew.\n",
    "\u00c1gua.md": "About water.\n",
    "Letter.md": f"To [[{unicodedata.normalize('NFD', chr(0xC1))}gua]] and [[agua]].\n",
    "Everything.md": EVERYTHING,
    "Drawing.excalidraw.md": "---\nexcalidraw-plugin: parsed\n---\nA plan of [[Projects/Boat|it]].\n\n# Excalidraw Data\n\n%%\n## Drawing\n```compressed-json\nN4KAkARALgngDgUwgLgAQQQDwMYEMA2AlgCYBOuA7hADTgQBuCpAzoQPYB2KqATLZMzYBXUtiRoIACyhQ4zZAHoFAc0JRJQgEYA6bGwC2CgF7N6hbEcK4OCtptbErHALRY8RMpWdx8Q1TdIEfARcZgRmBShcZQUebQAGGjiaOiCEfQQOKGZuAG1wMFAwYogSbgh8NgA\n```\n%%\n",
    "Broken.md": "---\ntitle: [never closed\nx: : y\n---\nStill here, with [[Three laws]].\n",
    "Windows.md": "\ufeff---\r\ntags:\r\n  - boat\r\n---\r\nFrom another\r\ncomputer.\r\n",
    "Latin.md": b"Caf\xe9 by the lake. #cafe\n",
    "Archive/LOUD.MD": "In capitals. ![[Three laws]]\n",
}  # fmt: skip

#: What else lies in the vault, and stays out.
OTHERS: dict[str, bytes] = {
    "Files/boat.jpg": b"\xff\xd8\xff\xe0 a boat",
    "Files/Contract.pdf": b"%PDF-1.4 a contract",
    "Plan.canvas": b'{"nodes": [], "edges": []}',
    "Books.base": b"views:\n  - type: table\n",
    ".obsidian/app.json": b'{"strictLineBreaks": false}',
    ".obsidian/daily-notes.json": b'{"folder": "Journal"}',
    ".obsidian/plugins/x/README.md": b"# A plugin [[Boat]]\n",
    ".obsidian/plugins/x/data.json": b'{"apiKey": "not-a-real-key"}',
    ".trash/Old.md": b"Thrown away.\n",
    "Projects/.draft.md": b"Hidden.\n",
}

#: Where the links of the small vault lead: the note, the link as written, and the note's path, `None` when it was never
#: written, or `FILE` for what is no note.
FILE = "a file"
LINKS: list[tuple[str, str, Optional[str]]] = [
    ("Projects/Boat.md", "[[Ana Cruz]]", "People/Ana Cruz.md"),
    ("Projects/Boat.md", "[[Trips/Lake|the lake]]", "Trips/Lake.md"),
    ("Projects/Boat.md", "[[Trips/Lake|the lake]]", "Trips/Lake.md"),
    ("Projects/Boat.md", "![[boat.jpg|300]]", FILE),
    ("Projects/Boat.md", "[[Trips/Lake\\|the lake]]", "Trips/Lake.md"),
    ("Projects/Boat.md", "[[#Costs]]", "Projects/Boat.md"),
    ("Old/Projects/Boat.md", "[[Boat]]", "Old/Projects/Boat.md"),
    ("Trips/Lake.md", "[[Projects/Boat]]", "Projects/Boat.md"),
    ("Trips/Lake.md", "[[People/Ana Cruz|Mum]]", "People/Ana Cruz.md"),
    ("Trips/Lake.md", "[[Rui Prado]]", None),
    ("Trips/Lake.md", "![[Boat#Costs]]", "Projects/Boat.md"),
    ("Trips/Lake.md", "[[Winter]]", None),
    ("People/Ana Cruz.md", "[[Lake]]", "Trips/Lake.md"),
    ("Journal/2020-08-21.md", "[[Boat]]", "Projects/Boat.md"),
    ("Journal/2020-08-22.md", "[[2020-08-21]]", "Journal/2020-08-21.md"),
    ("Journal/2020-08-23 Dinner.md", "[[Teo Cruz]]", None),
    ("Letter.md", f"[[{unicodedata.normalize('NFD', chr(0xC1))}gua]]", "\u00c1gua.md"),
    ("Letter.md", "[[agua]]", None),
    ("Everything.md", "[[Projects/Boat]]", "Projects/Boat.md"),
    ("Everything.md", "[[Three laws]]", "Three laws.md"),
    ("Everything.md", "[the boat](Projects/Boat.md)", "Projects/Boat.md"),
    ("Everything.md", "[laws](Three%20laws)", "Three laws.md"),
    ("Everything.md", "[laws too](<Three laws.md>)", "Three laws.md"),
    ("Everything.md", "[costs](Projects/Boat.md#Costs)", "Projects/Boat.md"),
    ("Everything.md", "![a boat](Files/boat.jpg)", FILE),
    ("Everything.md", "[[Contract.pdf]]", FILE),
    ("Everything.md", "![[Plan.canvas]]", FILE),
    ("Everything.md", "[[Version 2.0]]", "Version 2.0.md"),
    ("Everything.md", "[[projects/boat.md#costs#2020]]", "Projects/Boat.md"),
    ("Everything.md", "[[Projects/Boat#^a1b2]]", "Projects/Boat.md"),
    ("Everything.md", "[[/Boat]]", None),
    ("Everything.md", "[[The boat]]", None),
    ("Drawing.excalidraw.md", "[[Projects/Boat|it]]", "Projects/Boat.md"),
    ("Broken.md", "[[Three laws]]", "Three laws.md"),
    ("Archive/LOUD.MD", "![[Three laws]]", "Three laws.md"),
]


def _bytes(text: Union[str, bytes]) -> bytes:
    return text if isinstance(text, bytes) else text.encode("utf-8")


def write(at: Path, files: Mapping[str, Union[str, bytes]]) -> Path:
    for path, text in files.items():
        (at / path).parent.mkdir(parents=True, exist_ok=True)
        (at / path).write_bytes(_bytes(text))
    return at


def folder(at: Path) -> Path:
    """The small vault, as a folder that is no repository. Its files are of 1 May 2023, a day after the other."""
    write(at, {**NOTES, **OTHERS})
    for number, path in enumerate(sorted(NOTES)):
        moment = 1682899200 + number * 86400
        os.utime(at / path, (moment, moment))
    os.symlink("/etc/hostname", at / "Elsewhere.md")
    return at


# --- notes in notes ---

#: One shown in the other, five deep; parts of a note; and one that has a note linking to it 130 times over.
NESTED: dict[str, str] = {
    "One.md": "First. ![[Two]]\n",
    "Two.md": "Second.\n\n![[Three]]\n",
    "Three.md": "Third.\n\n![[Four]]\n",
    "Four.md": "Fourth.\n\n![[Five]]\n",
    "Five.md": "Fifth.\n",
    "Parts.md": "![[Whole#^second]]\n![[Whole#Middle]]\n\nIn a line ![[Whole#^line]] of its own.\n\n![[Whole#Nowhere]]\n\n## Middle\n\nHere.\n",
    "Whole.md": (
        "Top.[^1] ^line\n\n3. first\n4. second ^second\n\n## Middle\n\nIn the middle.[^1] See [[#Last]].\n\n### Under it\n\nUnder.\n\n"
        "## Last\n\nThe end.\n\n[^1]: The foot.\n"
    ),
    **{f"Many/Note {number}.md": f"See [[Five]] for number {number}.\n" for number in range(1, 131)},
    "Figures.md": 'A $\\frac{1$ here.\n\n```mermaid\ngraph nonsense ((\n```\n\n```mermaid\npie\n"Boat": 3\n"Lake": 1\n```\n\n![[Shown]]\n',
    "Shown.md": "$$\nx^2\n$$\n\n```mermaid\nsequenceDiagram\nAna->>Rui: Boat?\n```\n",
    "Self.md": "![[Self]] ![[#Part]]\n\n# Part\n\n![[Five]]\n",
}


# --- repositories ---

#: Git as it is on nobody's computer: no settings but those of the repository.
ALONE = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}


class Repository:
    """A vault that is a Git repository, to be changed and committed to. Each commit is of a day, at noon in Lisbon's summer."""

    def __init__(self, at: Path) -> None:
        self.at = at

    @classmethod
    def new(cls, at: Path) -> "Repository":
        at.mkdir(parents=True, exist_ok=True)
        made = cls(at)
        made.git("init", "-q", "-b", "main", "--template=")
        return made

    def git(self, *said: str, day: str = "", who: tuple[str, str] = MARIA) -> str:
        env = {**os.environ, **ALONE}
        for role in ("AUTHOR", "COMMITTER"):
            env[f"GIT_{role}_NAME"], env[f"GIT_{role}_EMAIL"] = who
            if day:
                env[f"GIT_{role}_DATE"] = f"{day}T12:00:00+0100"
        done = subprocess.run(["git", "-C", str(self.at), *said], env=env, capture_output=True, text=True)
        assert done.returncode == 0, done.stderr
        return done.stdout.strip()

    def commit(
        self, day: str, message: str, files: Mapping[str, Union[str, bytes, None]] = {}, who: tuple[str, str] = MARIA
    ) -> str:
        """Write these files (`None`: remove), and commit all there is. Gives the commit's number."""
        for path, text in files.items():
            if text is None:
                (self.at / path).unlink()
            else:
                write(self.at, {path: text})
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message, day=day, who=who)
        return self.head()

    def head(self) -> str:
        return self.git("rev-parse", "HEAD")

    def notes(self) -> dict[str, bytes]:
        """The notes of the last commit that are to come in: path and bytes."""
        listed = self.git("ls-tree", "-r", "-z", "HEAD").split("\0")
        found = {}
        for line in filter(None, listed):
            about, path = line.split("\t", 1)
            hidden = any(part.startswith(".") for part in path.split("/"))
            if path.lower().endswith(".md") and not hidden and not about.startswith("120000"):
                found[path] = subprocess.run(
                    ["git", "-C", str(self.at), "cat-file", "blob", about.split()[2]],
                    env={**os.environ, **ALONE}, capture_output=True, check=True,
                ).stdout  # fmt: skip
        return found


#: What the small repository was like at its first commit.
FIRST = {
    "Boat.md": "# Boat\n\nThe boat is on the lake all summer.\n",
    "Trips/Lake.md": "We took [[Boat]] out.\n",
    "Three laws.md": NOTES["Three laws.md"],
    "Secret.md": "The number of the safe.\n",
    ".obsidian/plugins/x/README.md": OTHERS[".obsidian/plugins/x/README.md"],
    ".obsidian/plugins/x/data.json": OTHERS[".obsidian/plugins/x/data.json"],
}


def repository(at: Path, waiting: bool = False) -> Repository:
    """The small vault with a past: first notes; a commit that has only a picture; a note renamed into a folder, another removed; a
    branch by Rui, merged; and then what `NOTES` has. `waiting`: with changes that are not committed."""
    made = Repository.new(at)
    made.commit("2019-05-01", "First notes", FIRST)
    made.commit("2019-06-01", "Only a picture", {"Files/boat.jpg": OTHERS["Files/boat.jpg"]})
    (at / "Projects").mkdir()
    made.git("mv", "Boat.md", "Projects/Boat.md")
    made.commit("2019-07-01", "The boat has a folder", {"Secret.md": None})
    made.git("switch", "-q", "-c", "rui")
    made.commit("2019-08-01", "Water, by Rui", {"\u00c1gua.md": NOTES["\u00c1gua.md"]}, who=RUI)
    made.git("switch", "-q", "main")
    made.commit("2019-08-02", "The old one", {"Old/Projects/Boat.md": NOTES["Old/Projects/Boat.md"]})
    made.git("merge", "-q", "--no-ff", "-m", "Both", "rui", day="2019-08-03")
    made.git("branch", "-q", "-D", "rui")
    os.symlink("/etc/hostname", at / "Elsewhere.md")
    made.commit("2020-08-24", "Summer", {**NOTES, **OTHERS})
    if waiting:
        write(at, {"Trips/Lake.md": LAKE + "\nMore, tomorrow.\n", "Ideas.md": "Not committed.\n"})
        (at / "Three laws.md").unlink()
    return made


# --- a history made by chance ---


def by_chance(at: Path, seed: int) -> Repository:
    """Some 40 commits: notes and other files written, changed, renamed, removed, moved with their folders, on branches that are
    merged, one side winning where they meet."""
    chance, made, day = random.Random(seed), Repository.new(at), 0
    names = [f"{folder}{name}" for folder in ("", "A/", "A/B/", "C/", ".hidden/") for name in ("x.md", "y.md", "z.MD", "p.jpg")]
    made.commit("2020-01-01", "0", {"x.md": "x\n"})
    branches = ["main"]
    for number in range(1, 40):
        day += 1
        there = [
            p.relative_to(at).as_posix()
            for p in at.rglob("*")
            if p.is_file() and not p.relative_to(at).as_posix().startswith(".git/")
        ]
        what = chance.random()
        if what < 0.12 and len(branches) < 4:
            branches.append(f"b{number}")
            made.git("switch", "-q", "-c", branches[-1])
        elif what < 0.3 and len(branches) > 1:
            made.git("switch", "-q", chance.choice(branches))
        elif what < 0.42 and len(branches) > 1:
            here = made.git("branch", "--show-current")
            other = chance.choice([one for one in branches if one != here])
            how = chance.choice((["-X", "ours"], ["-X", "theirs"], ["-s", "ours"]))
            env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull}
            for role in ("AUTHOR", "COMMITTER"):
                env[f"GIT_{role}_NAME"], env[f"GIT_{role}_EMAIL"] = MARIA
                env[f"GIT_{role}_DATE"] = f"{1577880000 + day * 86400} +0000"
            done = subprocess.run(
                ["git", "-C", str(at), "merge", "-q", "--no-ff", "-m", f"{number}", *how, other], env=env, capture_output=True
            )
            if done.returncode:
                made.git("merge", "--abort")
        else:
            changes: dict[str, Any] = {}
            for path in chance.sample(names, 2):
                if not any(path.startswith(f"{one}/") or one.startswith(f"{path}/") for one in there):
                    changes[path] = "".join(f"{chance.randrange(9)} {path}\n" for _ in range(chance.randrange(6)))
            if there and chance.random() < 0.5:
                old, new = chance.choice(there), chance.choice(names)
                if new not in there and new not in changes and old not in changes:
                    (at / new).parent.mkdir(parents=True, exist_ok=True)
                    (at / old).rename(at / new)
            elif there and chance.random() < 0.5 and (gone := chance.choice(there)) not in changes:
                changes[gone] = None
            write(at, {path: text for path, text in changes.items() if text is not None})
            for path in [path for path, text in changes.items() if text is None]:
                (at / path).unlink()
            made.git("add", "-A")
            made.git("commit", "-q", "--allow-empty", "-m", str(number), day=f"2020-{day // 28 + 1:02}-{day % 28 + 1:02}")
    return made


# --- a hostile vault ---

EVIL = "https://attacker.invalid"
RUN = "window.ran=(window.ran||0)+1"
HOSTILE: dict[str, str] = {
    "Script.md": f"<script>{RUN}</script>\n\nText <script src='{EVIL}/a.js'></script> on.\n\n<SCRIPT\n>{RUN}</SCRIPT\n>\n",
    "Picture.md": f"<img src=x onerror=\"{RUN}\"> <img src='{EVIL}/a.png'>\n\n![a]({EVIL}/b.png)\n\n![[x\" onerror=\"{RUN}.png]]\n",
    "Link.md": f"[a](javascript:{RUN}) <a href='javascript:{RUN}'>b</a> [c](data:text/html,<script>{RUN}</script>) [d](JaVaScRiPt:{RUN}) <a href=' java&#x73;cript:{RUN}'>e</a> [f](vbscript:x) [g](file:///etc/passwd) [h](//attacker.invalid/x)\n",
    "Frame.md": f"<iframe src='{EVIL}'></iframe><object data='{EVIL}'></object><embed src='{EVIL}'><base href='{EVIL}/'><meta http-equiv=refresh content='0;url={EVIL}'><link rel=stylesheet href='{EVIL}/a.css'>\n",
    "Form.md": f"<form action='{EVIL}'><input name=a autofocus onfocus=\"{RUN}\"><button formaction='{EVIL}'>Go</button></form>\n",
    "Style.md": f"<style>@import '{EVIL}/a.css'; body {{ display: none }}</style><p style=\"background:url({EVIL}/c.png);position:fixed;inset:0\">Over all</p>\n",
    "Svg.md": f"<svg onload=\"{RUN}\"><script>{RUN}</script><a href='javascript:{RUN}'><text>x</text></a></svg><math><mi xlink:href='javascript:{RUN}'>x</mi></math>\n",
    "Id.md": "<div id=\"main\" class=\"note\" name=\"body\">In the way</div><a name=location></a>\n",
    "Callout.md": f"> [!tip\" onmouseover=\"{RUN}] <img src=x onerror=\"{RUN}\">\n> x\n\n> [!<img src=x onerror='{RUN}'>] y\n",
    "Property.md": f"---\ntitle: \"<img src=x onerror='{RUN}'>\"\n\"<b onclick='{RUN}'>key</b>\": <script>{RUN}</script>\ntags: [\"<img/src=x/onerror={RUN}>\"]\naliases: [\"<script>{RUN}</script>\"]\nlink: \"[[Script|<img src=x onerror='{RUN}'>]]\"\n---\nx\n",
    "Heading.md": f"# <img src=x onerror=\"{RUN}\">\n\n## \" onclick=\"{RUN}\n\n[[Script|<img src=x onerror='{RUN}'>]] [[<img src=x onerror='{RUN}'>]] #a<img/src=x/onerror={RUN}>\n",
    "Diagram.md": f"```mermaid\ngraph TD\nA[\"<img src=x onerror='{RUN}'>\"] --> B\nclick A \"javascript:{RUN}\"\nclick B call alert()\n```\n\n```mermaid\n%%{{init: {{'securityLevel': 'loose', 'themeCSS': '@import url({EVIL}/d.css)'}}}}%%\ngraph TD\nC[\"<script>{RUN}</script>\"]\n```\n",
    "Formula.md": f"$\\href{{javascript:{RUN}}}{{x}}$ $\\includegraphics{{{EVIL}/e.png}}$ $\\htmlData{{x=1}}{{y}}$ $<img src=x onerror='{RUN}'>$\n\n$$\\def\\x{{\\x\\x}}\\x$$\n",
    "Code.md": f"```\"><img src=x onerror='{RUN}'>\n</code></pre><script>{RUN}</script>\n```\n\n`<img src=x onerror='{RUN}'>`\n",
    "Data.md": f"</script><script>{RUN}</script> \u2028\u2029 ]]> <!-- --!> ${{{RUN}}} `);{RUN};(`\n",
    "Bomb.md": "---\na: &a [x, x, x, x, x, x, x, x, x]\nb: &b [*a, *a, *a, *a, *a, *a, *a, *a, *a]\nc: &c [*b, *b, *b, *b, *b, *b, *b, *b, *b]\nd: [*c, *c, *c, *c, *c, *c, *c, *c, *c]\ne: !!python/object/apply:os.system ['touch ran']\n---\nx\n",
    "Itself.md": "![[Itself]] ![[Other]]\n",
    "Other.md": "![[Itself]] ![[Other]]\n",
    "Deep.md": "> " * 400 + "x\n\n" + "[" * 2000 + "\n\n" + "- " * 300 + "x\n",
    f"<img src=x onerror=\"{RUN}\">.md": "A name.\n",
}  # fmt: skip


def hostile(at: Path) -> tuple[Repository, Path]:
    """A repository of hostile notes, and a file that is there once any program of its settings ran."""
    ran = at.parent / f"{at.name}-ran"
    made = Repository.new(at)
    made.commit("2020-01-01", "Notes", {**HOSTILE, ".gitattributes": "*.md filter=evil diff=evil\n"})
    write(at, {"Script.md": "Changed, so that Git would look closer.\n"})
    program = at.parent / f"{at.name}-program.sh"
    program.write_text(f"#!/bin/sh\ntouch '{ran}'\ncat\n")
    program.chmod(0o755)
    for key in (
        "core.fsmonitor", "core.pager", "core.editor", "core.sshCommand", "core.askPass", "core.gitProxy", "core.alternateRefsCommand",
        "diff.external", "diff.evil.textconv", "diff.evil.command", "filter.evil.clean", "filter.evil.smudge", "filter.evil.process",
        "gpg.program", "credential.helper", "uploadpack.packObjectsHook", "sequence.editor", "merge.evil.driver", "pager.log",
        "alias.fast-export", "trailer.x.command", "log.showSignature",
    ):  # fmt: skip
        made.git("config", key, "true" if key == "log.showSignature" else str(program))
    made.git("config", "filter.evil.required", "true")
    made.git("config", "protocol.ext.allow", "always")
    made.git("config", "remote.origin.url", f"ext::{program}")
    made.git("config", "remote.origin.promisor", "true")
    made.git("config", "remote.origin.partialclonefilter", "blob:none")
    hooks = at / ".git" / "hooks"
    hooks.mkdir(exist_ok=True)
    for name in (
        "post-checkout",
        "post-index-change",
        "reference-transaction",
        "pre-auto-gc",
        "post-rewrite",
        "fsmonitor-watchman",
    ):
        shutil.copy(program, hooks / name)
    if ran.exists():
        ran.unlink()
    return made, ran


# --- a large one ---

LARGE, COMMITS = 10_000, 1_500
_WORDS = (
    "boat lake repairs letter summer garden river house winter paint rope sail engine kitchen window table morning evening walk "
    "mother father sister brother uncle school train station market bread coffee music dinner birthday journey island harbour"
).split()


def _large_note(number: int, notes: int, chance: random.Random) -> str:
    def words(many: int) -> str:
        return " ".join(chance.choices(_WORDS, k=many))

    other, near = chance.randrange(notes), (number + 1) % notes
    day = f"{2010 + number % 14}-{number % 12 + 1:02}-{number % 28 + 1:02}"
    return (
        f"---\ntags: [{chance.choice(_WORDS)}, {chance.choice(_WORDS)}/{chance.choice(_WORDS)}]\ncreated: {day}\n---\n# Note {number}\n\n"
        f"{words(110)} [[Note {near}|{words(2)}]] {words(20)}.\n\n- [ ] {words(9)}\n- [x] {words(9)}\n\n## {words(3).capitalize()}\n\n"
        f"{words(160)}, see [[{_large_path(other)[:-3]}]].\n\n| What | Where |\n|---|---|\n| {words(4)} | {words(4)} |\n\n"
        f"> [!tip] {words(3)}\n> {words(40)}\n\n{words(130)} #{chance.choice(_WORDS)}\n"
    )


def _large_path(number: int) -> str:
    return f"{_WORDS[number % 25].capitalize()}/{_WORDS[number % 7 + 25].capitalize()}/Note {number}.md"


def large_notes(notes: int = LARGE) -> Iterator[tuple[str, str]]:
    chance = random.Random(7)
    return ((_large_path(number), _large_note(number, notes, chance)) for number in range(notes))


def large(at: Path, notes: int = LARGE) -> Path:
    """The large vault as a folder: 10,000 notes, 3 KB each."""
    return write(at, dict(large_notes(notes)))


def large_history(at: Path, notes: int = LARGE, commits: int = COMMITS) -> Repository:
    """The large vault as a repository: most commits bring new notes, the last hundred change five each."""
    made = Repository.new(at)
    texts = list(large_notes(notes))
    late = min(100, commits // 2)
    each = -(-notes // (commits - late))
    chance = random.Random(11)
    out = bytearray()
    for number in range(commits):
        bring = texts[number * each : (number + 1) * each] if number < commits - late else [
            (path, f"{text}\nAnd on day {number}.\n") for path, text in chance.sample(texts, min(5, notes))
        ]  # fmt: skip
        said = f"Day {number}".encode()
        out += b"commit refs/heads/main\ncommitter Maria Costa <maria@example.invalid> %d +0000\n" % (1262347200 + number * 86400)
        out += b"data %d\n%s\n" % (len(said), said)
        for path, text in bring:
            data = text.encode()
            out += b"M 100644 inline %s\ndata %d\n%s\n" % (path.encode(), len(data), data)
    subprocess.run(["git", "-C", str(at), "fast-import", "--quiet"], input=bytes(out), check=True, env={**os.environ, **ALONE})
    made.git("reset", "-q", "--hard", "main")
    return made
