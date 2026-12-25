"""What the documents say is so: their links, and the README's commands, searches and examples."""

from __future__ import annotations

import json
import re
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from audio_family import Family

from qaudio import about, answers, cli, commands
from qaudio.vault import Vault

PLACE = Path(__file__).resolve().parents[1]
README = (PLACE / "README.md").read_text("utf-8")
DOCUMENTS = [PLACE / "README.md", *sorted((PLACE / "docs").glob("*.md"))]


def blocks(language: str) -> list[str]:
    """What stands in the README as an example of a language."""
    return re.findall(rf"^```{language}\n(.+?)\n```$", README, re.M | re.S)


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


def test_the_example_of_names_can_be_read() -> None:
    [rules] = [one for one in DOCUMENTS if "Rules" in one.name]
    [example] = re.findall(r"```yaml\n(.*?)```", rules.read_text("utf-8"), re.S)
    assert set(yaml.safe_load(example)) == set(answers.PARTS)


def test_every_command_is_one_qaudio_has() -> None:
    lines = [line for block in blocks("bash") for line in block.splitlines()]
    said = [shlex.split(line)[1:] for line in lines if line.startswith("qaudio ")]
    known = {"import", "scan", "rebuild", "history", "names", "lookup", "serve"}
    assert {words[0] for words in said} == known
    for words in said:
        cli.parser().parse_args(words)


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is not installed")
def test_every_search_can_be_read_and_every_field_is_there() -> None:
    table = README.split("| Search | Finds |")[1].split("\n\n")[0]
    searches = [
        search
        for line in table.splitlines()[2:]
        for search in re.findall(r"`([^`]+)`", line.split(" | ")[0])
    ]
    assert len(searches) >= 25
    program = """
import { load } from "./tests/page/load.mjs";
const qaudio = load("core", "query");
const used = new Set(JSON.parse(process.argv[1]).flatMap((text) => {
  const parts = qaudio.query.parse(text);
  if (!parts.length) throw new Error(text);
  return parts.map(({ field }) => field);
}));
const left = Object.keys(qaudio.FIELDS).filter((field) => !used.has(field));
if (left.length) throw new Error(`not in the README: ${left}`);
"""
    order = ["node", "--input-type=module", "-e", program, json.dumps(searches)]
    ran = subprocess.run(order, cwd=PLACE, capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr


def test_the_examples_of_playlists_and_of_a_text_work(family: Family, tmp_path: Path) -> None:
    listed, asked = blocks("json")
    [text], [assistant] = blocks("markdown"), [one for one in blocks("text") if "assistant" not in one and "playlist" in one and "creator" in one]  # fmt: skip
    vault = tmp_path / "Music"
    commands.take_in(vault, family.music)
    (vault / "Playlists" / "Down by the water.json").write_text(listed, "utf-8")
    (vault / "Playlists" / "Quiet Sundays.json").write_text(asked, "utf-8")
    (vault / "Ana Reis" / "about.md").write_text(text, "utf-8")
    commands.scan(vault)
    with Vault.open(vault) as opened:
        ask = opened.database.execute
        found = ask("SELECT p.title, count(*), count(recording_id) FROM cx_playlist p JOIN cx_playlist_entry USING (playlist_id) GROUP BY 1").fetchall()  # fmt: skip
        assert ("Down by the water", 3, 3) in found
        [query] = ask("SELECT query FROM cx_playlist WHERE title = 'Quiet Sundays'").fetchone()
        assert query == json.loads(asked)["playlist"]["query"]
        [fields, body, notes] = ask("SELECT fields, body, a.notes FROM cx_about a JOIN cx_name USING (name_id) WHERE name = 'Ana Reis'").fetchone()  # fmt: skip
        assert json.loads(fields)["seen_live"] == "Lisbon, 2006"
        assert body.startswith("Ana Reis is") and notes.startswith("*Beacon*")
        # What an assistant is told of the database is so.
        words = set(re.findall(r"\bcx_\w+", assistant))
        assert words == {"cx_recording", "cx_title", "cx_year", "cx_credit", "cx_name"}
        ask("SELECT cx_title, cx_year, name FROM cx_recording JOIN cx_credit USING (recording_id) JOIN cx_name USING (name_id)").fetchone()  # fmt: skip


def test_the_example_of_a_template_is_like_qaudios_own() -> None:
    [example] = blocks("html")
    own = about.shown("artist", PLACE / "nowhere")
    assert example.replace("Seen live", "Born").replace("seen_live", "born") in own
