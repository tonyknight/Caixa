"""What the documents say is so: their links, and the README's commands, names, searches and examples."""

from __future__ import annotations

import json
import re
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest
import video_family

from qvideo import cli, commands
from qvideo.vault import Vault

PLACE = Path(__file__).resolve().parents[1]
README = (PLACE / "README.md").read_text("utf-8")
DOCUMENTS = [PLACE / "README.md", *sorted((PLACE / "docs").glob("*.md"))]


def blocks(language: str) -> list[str]:
    """What stands in the README as an example of a language."""
    return re.findall(rf"^```{language}\n(.+?)\n```$", README, re.M | re.S)


def table(head: str) -> list[list[str]]:
    """The lines of the README's table that begins so."""
    lines = README.split(head)[1].split("\n\n")[0].splitlines()[2:]
    return [[cell.strip() for cell in line.strip("|").split(" |")] for line in lines]


def anchor(heading: str) -> str:
    return re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")


@pytest.mark.parametrize("document", DOCUMENTS, ids=lambda path: path.stem)
def test_every_link_leads_somewhere(document: Path) -> None:
    text = re.sub(r"^ *```.+?^ *```$", "", document.read_text("utf-8"), flags=re.M | re.S)
    links = re.findall(r"\]\((?:<([^>]+)>|([^)\s]+))\)", text)
    assert links
    for one, other in links:
        name, _, heading = (one or other).partition("#")
        if name.startswith("https://"):
            continue
        path = document.parent / name if name else document
        assert path.exists(), name
        if heading:
            headings = re.findall(r"^#+ (.+)$", path.read_text("utf-8"), re.M)
            assert heading in {anchor(one) for one in headings}, heading


def test_every_command_is_one_qvideo_has() -> None:
    lines = [line for block in blocks("bash") for line in block.splitlines()]
    said = [shlex.split(line)[1:] for line in lines if line.startswith("qvideo ")]
    assert {words[0] for words in said} == {"import", "scan", "rebuild", "lookup", "tags", "serve"}
    for words in said:
        cli.parser().parse_args(words)


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is not installed")
def test_every_search_can_be_read_and_every_field_is_there() -> None:
    searches = [
        one for line in table("| Search | Finds |") for one in re.findall(r"`([^`]+)`", line[0])
    ]
    assert len(searches) >= 20
    program = """
import { load } from "./tests/page/load.mjs";
const qvideo = load("core", "query");
const used = new Set(JSON.parse(process.argv[1]).flatMap((text) => {
  const parts = qvideo.query.parse(text);
  if (!parts.length) throw new Error(text);
  return parts.map(({ field }) => field);
}));
const left = Object.keys(qvideo.FIELDS).filter((field) => !used.has(field));
if (left.length) throw new Error(`not in the README: ${left}`);
"""
    order = ["node", "--input-type=module", "-e", program, json.dumps(searches)]
    ran = subprocess.run(order, cwd=PLACE, capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr


def vault_of(tmp_path: Path, names: list[str], purpose: str) -> Path:
    """A vault with a film under each of the names."""
    source, vault = tmp_path / "from", tmp_path / purpose
    source.mkdir()
    for k, name in enumerate(names):
        made = tmp_path / f"{k}.mp4"
        video_family.film(made, "avc", k, 1)
        made.rename(source / name)
    Vault.create(vault, purpose, look_up=False).close()
    assert commands.take_in(vault, source).videos == len(names)
    return vault


def test_the_names_of_entertainment_are_read_so(tmp_path: Path) -> None:
    lines = table("| Name | Artist | Title | Year | |")
    vault = vault_of(tmp_path, [line[0].strip("`") for line in lines], "entertainment")
    found = {one.path.split("/")[-1]: one for one in commands.videos(vault)}
    for name, artist, title, year, more in lines:
        one = found[name.strip("`")]
        guests = "".join(f"with {guest}" for guest in one.guests)
        assert (*one.by, one.title, (one.date or "")[:4]) == (artist, title, year)
        assert (one.note or "") + guests == more

    # The examples of playlists and of a text are of the same videos.
    (listed, asked), [text] = blocks("json"), blocks("markdown")
    [assistant] = [one for one in blocks("text") if "assistant" not in one and "creator" in one]
    (vault / "Playlists").mkdir(exist_ok=True)
    (vault / "Playlists" / "Down by the water.json").write_text(listed, "utf-8")
    (vault / "Playlists" / "The early eighties.json").write_text(asked, "utf-8")
    (vault / "Marta Quill" / "about.md").write_text(text, "utf-8")
    commands.scan(vault)
    with Vault.open(vault) as opened:
        ask = opened.database.execute
        found_there = ask("SELECT p.title, count(*), count(video_id) FROM cx_playlist p JOIN cx_playlist_entry USING (playlist_id) GROUP BY 1").fetchall()  # fmt: skip
        assert ("Down by the water", 2, 2) in found_there
        [query] = ask("SELECT query FROM cx_playlist WHERE title = 'The early eighties'").fetchone()
        assert query == json.loads(asked)["playlist"]["query"]
        [fields, body, notes] = ask("SELECT fields, body, a.notes FROM cx_about a JOIN cx_name USING (name_id) WHERE name = 'Marta Quill'").fetchone()  # fmt: skip
        assert json.loads(fields)["seen_live"] == "Lisbon, 2006"
        assert body.startswith("Marta Quill is") and notes.startswith("*Low Tide*")
        # What an assistant is told of the database is so.
        words = set(re.findall(r"\bcx_\w+", assistant))
        assert words == {"cx_video", "cx_title", "cx_year", "cx_credit", "cx_name"}
        ask("SELECT cx_title, cx_year, name FROM cx_video JOIN cx_credit USING (video_id) JOIN cx_name USING (name_id)").fetchone()  # fmt: skip


def test_the_names_of_home_videos_are_read_so(tmp_path: Path) -> None:
    lines = table("| Name | When | Tags | Title |")
    vault = vault_of(tmp_path, [line[0].strip("`") for line in lines], "home")
    found = {one.path.split("/")[-1]: one for one in commands.videos(vault)}
    months = {"June": "06", "July": "07"}
    for name, when, tags, title in lines:
        one = found[name.strip("`")]
        day, _, time = when.partition(", ")
        said = day.split()
        if len(said) == 3:
            assert one.date == f"{said[2]}-{months[said[1]]}-{int(said[0]):02}"
        else:
            assert one.date == day
        assert (one.time or "", ", ".join(one.tags), one.title or "") == (time, tags, title)
    # The answers, written by hand.
    [answers] = blocks("yaml")
    (vault / ".qvideo" / "tags.yaml").write_text(answers, "utf-8")
    commands.scan(vault)
    kinds = {one.name: one.kind for one in commands.tags(vault)}
    assert kinds == {"Ana Cruz": "person", "Rui Prado": "person", "Lake House": "subject"}
