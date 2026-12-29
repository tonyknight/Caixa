"""Artists that the made-up sources know, and a vault with one of them: `made`, `known`, `source` and `root`, fixtures."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Iterator

import pytest
from made_up_video_sources import Artist, MadeUp, album, link, number, sung
from video_family import film

from qvideo import cli
from qvideo.lookup import asking

LANTERNS, RUI, ANA, OTHER = (number(1, one) for one in range(1, 5))

WIKIDATA = "https://www.wikidata.org/wiki/"

FERRY = ("The Paper Lanterns", "Night Ferry")

SALT = ("Rui Prado", "Nowhere")  # (two have this name, and neither has this song)

NEW = ("--purpose", "entertainment")

SHOT = "Lanterns 1975.jpg"

LANTERN = "The Paper Lanterns"


@pytest.fixture
def made(monkeypatch: pytest.MonkeyPatch) -> Iterator[MadeUp]:
    with MadeUp() as sources:
        band = Artist(LANTERNS, "The Paper Lanterns", relations=[link("wikidata", f"{WIKIDATA}Q11")])  # fmt: skip
        painter = Artist(OTHER, "Rui Prado", [album(3, "Rope")], more={"disambiguation": "a painter", "area": {"name": "Portugal"}})  # fmt: skip
        sources.add(band, Artist(RUI, "Rui Prado", [album(2, "Salt")]), painter)
        sources.songs.append(sung("Night Ferry", band))
        sources.entities["Q11"] = {"labels": {}, "pages": {"enwiki": "The Paper Lanterns"}}
        sources.articles["en", "The Paper Lanterns"] = "They were a band."
        monkeypatch.setattr(asking, "SOURCES", sources.sources)
        yield sources


def run(*given: str | Path) -> int:
    return cli.main([str(one) for one in given])


def mark(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()[:16]


@pytest.fixture
def known(made: MadeUp) -> MadeUp:  # noqa: F811
    """The Paper Lanterns with a text and a picture."""
    made.entities["Q11"]["claims"] = {"P18": [SHOT]}
    made.pictures[SHOT] = {"Artist": "Inês Lobo", "LicenseShortName": "CC BY-SA 3.0"}
    made.artists[LANTERNS].more |= {"type": "Group", "area": {"name": "Portugal"}}
    return made


@pytest.fixture
def source(tmp_path: Path) -> Path:
    """Two artists: one is found, one is not."""
    for look, name in enumerate(("[The Paper Lanterns] [Night Ferry] [1981]", "[Olle Brandt] [Rope]")):  # fmt: skip
        film(tmp_path / "from" / f"{name}.mp4", "avc", look, 1)
    return tmp_path / "from"


@pytest.fixture
def root(tmp_path: Path, known: MadeUp, source: Path) -> Path:
    assert run("import", source, "--to", tmp_path / "v", *NEW) == 0
    return tmp_path / "v"
