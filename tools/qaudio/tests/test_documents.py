"""The documents: their links lead somewhere, and what they say of the purposes is true."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from qaudio import answers

DOCUMENTS = sorted((Path(__file__).resolve().parents[1] / "docs").glob("*.md"))


def anchor(heading: str) -> str:
    return re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")


@pytest.mark.parametrize("document", DOCUMENTS, ids=lambda path: path.stem)
def test_the_links_inside_lead_to_a_heading(document: Path) -> None:
    text = document.read_text("utf-8")
    headings = {anchor(one) for one in re.findall(r"^#+ (.*)$", text, re.M)}
    links = re.findall(r"\]\(#([^)]+)\)", text)
    assert links and set(links) <= headings


def test_the_example_of_names_can_be_read() -> None:
    [rules] = [one for one in DOCUMENTS if "Rules" in one.name]
    [example] = re.findall(r"```yaml\n(.*?)```", rules.read_text("utf-8"), re.S)
    assert set(yaml.safe_load(example)) == set(answers.PARTS)
