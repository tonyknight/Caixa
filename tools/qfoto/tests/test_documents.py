"""What the documents say is so: the README's commands, searches and links."""

from __future__ import annotations

import json
import re
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

from qfoto import cli

PLACE = Path(__file__).resolve().parents[1]
PROJECT = PLACE.parents[1] / "docs/ai/Istanbul/Phase1.5/qfoto"
README = (PLACE / "README.md").read_text("utf-8")
DOCUMENTS = [PLACE / "README.md", *sorted((PLACE / "docs").glob("*.md"))]


def test_every_command_is_one_qfoto_has() -> None:
    blocks = re.findall(r"^```bash\n(.+?)\n```$", README, re.M | re.S)
    commands = [
        line for block in blocks for line in block.splitlines() if line.startswith("qfoto ")
    ]
    assert {command.split()[1] for command in commands} == {
        "import",
        "scan",
        "rebuild",
        "serve",
        "maps",
    }
    for command in commands:
        cli._parser().parse_args(shlex.split(command)[1:])


@pytest.mark.skipif(shutil.which("node") is None, reason="Node is not installed")
def test_every_search_can_be_read() -> None:
    table = README.split("| Search | Finds |")[1].split("\n\n")[0]
    searches = [
        search
        for line in table.splitlines()[2:]
        for search in re.findall(r"`([^`]+)`", line.split(" | ")[0])
    ]
    assert len(searches) >= 15
    program = """
import { load } from "./tests/gallery/load.mjs";
const qfoto = load("core", "query");
for (const text of JSON.parse(process.argv[1])) if (!qfoto.query.parse(text).length) throw new Error(text);
"""
    order = ["node", "--input-type=module", "-e", program, json.dumps(searches)]
    ran = subprocess.run(order, cwd=PLACE, capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr


@pytest.mark.parametrize("document", DOCUMENTS, ids=lambda path: path.name)
def test_every_link_leads_somewhere(document: Path) -> None:
    text = re.sub(r"^```.+?^```$", "", document.read_text("utf-8"), flags=re.M | re.S)
    for one, other in re.findall(r"\]\((?:<([^>]+)>|([^)\s]+))\)", text):
        link = one or other
        if link.startswith("https://"):
            continue
        name, _, heading = link.partition("#")
        path = document.parent / name if name else document
        assert path.is_file(), link
        if heading:
            headings = re.findall(r"^#+ (.+)$", path.read_text("utf-8"), re.M)
            marks = {re.sub(r"[^\w\- ]", "", one).lower().replace(" ", "-") for one in headings}
            assert heading in marks, link


@pytest.mark.skipif(not PROJECT.is_dir(), reason="only in Caixa's repository")
@pytest.mark.parametrize("name", ["(2026-12-24) qfoto Rules.md", "(2026-12-24) qfoto Schema.md"])
def test_the_documents_are_the_projects_own(name: str) -> None:
    """qfoto's repository has the Rules and the Schema too, word for word."""
    assert (PLACE / "docs" / name).read_text("utf-8") == (PROJECT / name).read_text("utf-8")
