"""about.md: its templates, and that whatever a person wrote in it stays."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from qaudio import about, facts
from qaudio.errors import QaudioError
from test_matching import LANTERNS

SAID: dict[str, Any] = {
    "asked_at": "2026-12-25T10:00:00.000Z",
    "musicbrainz": {
        "id": LANTERNS, "name": "Paper Lanterns", "type": "Group", "from": "Porto", "area": "Portugal", "began": "1974", "ended": "1990-05",
        "genres": ["jazz", "folk"], "links": {"official homepage": ["https://lanterns.example"]},
        "with": [
            {"type": "member of band", "turned": True, "id": "x", "name": "Rui Prado", "as": ["guitar", "original"], "began": "1974", "ended": "1980"},
            {"type": "member of band", "turned": True, "id": "y", "name": "Ana Reis"},
            {"type": "member of band", "turned": True, "id": "x", "name": "Rui Prado", "as": ["piano"], "began": "1985"},
        ],
    },
    "wikidata": "Q11",
    "text": {"text": "The [Paper] Lanterns*\n1. were a band.", "link": "https://en.wikipedia.org/wiki/L", "licence": "CC BY-SA 4.0"},
    "picture": {"by": "Inês Lobo", "link": "https://commons.wikimedia.org/wiki/File:L", "licence": "CC BY 2.0"},
}  # fmt: skip

FRESH = """\
---
artist: The Paper Lanterns
type: band
from: Porto, Portugal
founded: '1974'
ended: 1990-05
genres:
- jazz
- folk
members:
- Rui Prado (guitar, piano, 1974–1980, 1985–)
- Ana Reis
website: https://lanterns.example
musicbrainz: https://musicbrainz.org/artist/11111111-0000-4000-8000-000000000001
wikidata: https://www.wikidata.org/wiki/Q11
text_from: https://en.wikipedia.org/wiki/L
text_licence: CC BY-SA 4.0
picture_by: Inês Lobo
picture_from: https://commons.wikimedia.org/wiki/File:L
picture_licence: CC BY 2.0
looked_up: '2026-12-25'
---

# The Paper Lanterns

The \\[Paper\\] Lanterns\\*

1\\. were a band.

## Notes
"""

ARTIST = about.template("artist")


def values(**other: Any) -> dict[str, Any]:
    return {**facts.artist("The Paper Lanterns", SAID), **other}


def test_a_new_file_is_as_its_template_says() -> None:
    content, mine = about.written(None, ARTIST, values(), None)
    assert content == FRESH
    said = about.read(content)
    assert said.fields == mine["fields"] and said.text == mine["text"] and said.notes == ""
    assert about.written(content, ARTIST, values(), mine) == (
        content,
        mine,
    )  # and nothing changes by itself


def test_what_is_still_as_qaudio_wrote_it_follows_a_new_answer() -> None:
    content, mine = about.written(None, ARTIST, values(), None)
    new = values(genres=["fado"], text="Another text.", website=None, died="1999")
    content, _ = about.written(content, ARTIST, new, mine)
    said = about.read(content)
    assert said.fields["genres"] == ["fado"] and said.text == "Another text."
    assert "website" not in said.fields
    assert list(said.fields)[2:5] == ["from", "died", "founded"]  # in its place


def test_what_the_owner_wrote_or_changed_or_took_out_stays() -> None:
    content, mine = about.written(None, ARTIST, values(), None)
    own = (
        content.replace("from: Porto, Portugal\n", "from:   Vila do Conde   # says their aunt\n")
        .replace("website: https://lanterns.example\n", "")
        .replace("genres:\n", "# mine\nseen: [1979, 1981]\ngenres:\n")
        .replace("were a band.", "were the band of my youth.")
        .replace("## Notes\n", "## Notes\n\nSeen in Porto.\n\n## More\n\n`x`\n")
    )
    for _ in range(2):  # however often it is looked up again
        new = values(
            **{
                "from": "Braga",
                "genres": ["fado"],
                "text": "New.",
                "website": "https://new.example",
            }
        )
        content, mine = about.written(own, ARTIST, new, mine)
        assert content == own.replace("- jazz\n- folk\n", "- fado\n")
        said = about.read(content)
        assert said.fields["seen"] == [1979, 1981] and said.fields["from"] == "Vila do Conde"
        assert said.notes == "Seen in Porto.\n\n## More\n\n`x`"
        own = content


def test_a_file_that_was_there_before_is_filled_up() -> None:
    content, mine = about.written("My band.\n", ARTIST, values(), None)
    assert about.read(content).text == "My band." and about.read(content).fields == mine["fields"]
    own = "---\nartist: Lanterns\nfrom:\n---\n## Notes\nMine."
    content, _ = about.written(own, ARTIST, values(), None)
    said = about.read(content)
    assert (said.fields["artist"], said.fields["from"], said.notes) == ("Lanterns", None, "Mine.")
    assert said.text.endswith("were a band.") and "# The Paper Lanterns\n" in content


def test_what_cannot_be_read_says_where() -> None:
    with pytest.raises(QaudioError, match="line 3"):
        about.read("---\nartist: X\nfrom: [a\n---\n")
    with pytest.raises(QaudioError, match="name: value"):
        about.read("---\n- a\n---\n")
    assert (
        about.read("").fields == {}
        and about.read("---\r\nartist: X\r\n---\r\nText\r\n").text == "Text"
    )


def test_a_template_of_the_vaults_own(tmp_path: Path) -> None:
    (tmp_path / "templates").mkdir()
    (tmp_path / "templates/artist.md").write_text(
        "---\nartist: {name}\nstyle: {genres}\nborn or founded: {born}{founded}\nmy stars:\nkept by: me\ndied: {died}\n---\n"
        "# {name} ({from})\n\n## Who\n\n{text}\n\n## Bands\n\n### All\n\n{member_of}\n\n## Players\n\n{members}\n\n## Notes\n\nSeen:\n"
    )
    content, _ = about.written(None, about.template("artist", tmp_path), values(text="Text."), None)
    assert content == (
        "---\nartist: The Paper Lanterns\nstyle:\n- jazz\n- folk\nborn or founded: '1974'\nmy stars:\nkept by: me\n---\n\n"
        "# The Paper Lanterns (Porto, Portugal)\n\n## Who\n\nText.\n\n## Players\n\nRui Prado (guitar, piano, 1974–1980, 1985–), Ana Reis\n\n"
        "## Notes\n\nSeen:\n"
    )
    assert about.template("album", tmp_path).head.startswith(
        "album: {name}"
    )  # the others are qaudio's


def test_a_person_an_album_and_a_show() -> None:
    known = {"id": LANTERNS, "type": "Person", "began": "1948", "with": [{"type": "member of band", "id": "x", "name": "Paper Lanterns", "as": ["piano"]}]}  # fmt: skip
    said = facts.artist("Rui Prado", {"musicbrainz": known})
    assert (said["type"], said["born"], said["founded"], said["member_of"], said["members"]) == ("person", "1948", None, ["Paper Lanterns (piano)"], [])  # fmt: skip
    one = facts.album("Night Ferry", "Lanterns", {"musicbrainz": {"id": "n", "type": "Album", "kinds": ["Live"], "first": "1976-03"}}, "2026-12-25T1")  # fmt: skip
    assert (one["type"], one["released"], one["looked_up"]) == (
        "live album",
        "1976-03",
        "2026-12-25",
    )
    show = facts.show("The Harbour Watch", {"facts": {"began": 1941, "ended": 1950, "hosts": ["Tomás Vale"]}, "wikidata": "Q21"})  # fmt: skip
    assert (show["years"], show["hosts"], show["wikidata"]) == ("1941–1950", ["Tomás Vale"], "https://www.wikidata.org/wiki/Q21")  # fmt: skip
    for kind, some in (("album", one), ("show", show)):
        fields, title, _text = about.filled(about.template(kind), some)
        assert next(iter(fields)) == kind and title.startswith("# ") and None not in fields.values()
    assert facts.years("1941", "1941") == "1941" and facts.years(None, None) is None


def test_a_text_for_the_page_asks_for_nothing_from_elsewhere() -> None:
    said = about.as_html("## Life\n\n<script>x</script> ![a](https://b.example/c.png) [d](javascript:e) *f* [g](https://h.example)")  # fmt: skip
    assert said.startswith("<h3>Life</h3>\n") and "<script" not in said and "<img" not in said
    assert "javascript:e)" in said and 'href="javascript' not in said and "<em>f</em>" in said
    assert '<a href="https://h.example" target="_blank" rel="noreferrer">g</a>' in said
    assert about.as_html(" \n") == ""
