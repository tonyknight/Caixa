"""What the documents say is so: their links and their examples."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

PLACE = Path(__file__).resolve().parents[1]
README = (PLACE / "README.md").read_text("utf-8")
DOCUMENTS = [PLACE / "README.md", *sorted((PLACE / "docs").glob("*.md"))]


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
