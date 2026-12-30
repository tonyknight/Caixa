"""What a note says: links, tags, headings, words (Istanbul/Obsidian, Rules, sections 1 to 6)."""

from __future__ import annotations

import time
import unicodedata
from typing import Optional

import pytest
from note_vaults import FILE, HOSTILE, LINKS, NOTES

from caixa.obsidian.links import Places, is_file
from caixa.obsidian.reading import Link, Note, read


def note(text: str, path: str = "Trips/Day.md") -> Note:
    return read(text.encode("utf-8"), path)


def links(text: str) -> list[tuple[str, str, str, bool]]:
    return [(one.target, one.place, one.shown, one.embed) for one in note(text).links]


@pytest.mark.parametrize(
    "written, target, place, shown, embed",
    [
        ("[[Boat]]", "Boat", "", "Boat", False),
        ("[[Boat.md]]", "Boat.md", "", "Boat", False),
        ("[[Projects/Boat]]", "Projects/Boat", "", "Projects/Boat", False),
        ("[[Boat|the boat]]", "Boat", "", "the boat", False),
        ("[[Boat\\|the boat]]", "Boat", "", "the boat", False),
        ("[[Boat#Costs]]", "Boat", "Costs", "Boat > Costs", False),
        ("[[Boat#Costs#2020]]", "Boat", "Costs#2020", "Boat > Costs > 2020", False),
        ("[[#Costs]]", "", "Costs", "Costs", False),
        ("[[Boat#^a1b2]]", "Boat", "^a1b2", "Boat > ^a1b2", False),
        ("![[Boat]]", "Boat", "", "Boat", True),
        ("![[Boat#Costs]]", "Boat", "Costs", "Boat > Costs", True),
        ("[the boat](Projects/Boat.md)", "Projects/Boat.md", "", "the boat", False),
        ("[the boat](Three%20laws)", "Three laws", "", "the boat", False),
        ("[the boat](<Three laws.md>)", "Three laws.md", "", "the boat", False),
        ("[the **boat**](Boat.md#Costs%20now)", "Boat.md", "Costs now", "the boat", False),
        ("[the boat](%C3%81gua.md)", "\u00c1gua.md", "", "the boat", False),
        ("[[boat.jpg]]", "boat.jpg", "", "boat.jpg", False),
        ("![[boat.jpg|300]]", "boat.jpg", "", "boat.jpg", True),
        ("![[Files/boat.jpg|A boat|300]]", "Files/boat.jpg", "", "A boat", True),
        ("![a boat](Files/boat.jpg)", "Files/boat.jpg", "", "a boat", True),
        ("![a boat|300](Files/boat.jpg)", "Files/boat.jpg", "", "a boat", True),
        ("![300x200](Files/boat.jpg)", "Files/boat.jpg", "", "boat.jpg", True),
    ],
)
def test_a_link(written: str, target: str, place: str, shown: str, embed: bool) -> None:
    for text in (
        written,
        f"See {written}.",
        f"- *{written}*",
        f"> {written}",
        f"| a |\n|---|\n| {written} |" if "|" not in written else written,
    ):
        assert links(text) == [(target, place, shown, embed)], text


@pytest.mark.parametrize(
    "text",
    [
        "`[[Boat]]`", "```\n[[Boat]]\n```", "    [[Boat]]", "%%[[Boat]]%%", "%%\n[[Boat]]\n\n[[Boat]]\n%%", "$[[Boat]]$", "$$\n[[Boat]]\n$$",
        "[[]]", "[[|x]]", "\\[[Boat]]", "[[Bo\nat]]", "[site](https://example.org)", "<https://example.org>", "[mail](mailto:a@example.invalid)",
        "https://example.org/[[x", "![x](https://example.org/a.jpg)", "[x](//example.org/a)", "[x](obsidian://open?file=Boat)",
    ],
)  # fmt: skip
def test_what_is_no_link_to_a_note(text: str) -> None:
    assert not note(text).links


def test_links_in_a_table_in_footnotes_and_in_callouts() -> None:
    assert links("| a | b |\n|---|---|\n| [[Boat\\|the boat]] | [[Lake]] |") == [
        ("Boat", "", "the boat", False),
        ("Lake", "", "Lake", False),
    ]
    assert [one.target for one in note("a[^1] b^[see [[C]]]\n\n[^1]: see [[B]]\n").links] == ["B", "C"]
    assert [one.target for one in note("> [!tip] On [[A]]\n> and [[B]]\n> > [!x]\n> > [[C]]").links] == ["A", "B", "C"]


def test_links_in_properties() -> None:
    said = note('---\nowner: "[[Ana Cruz|Mum]]"\nplaces: ["[[Lake]]", "on [[Boat]]"]\nup: [[Trips]]\n---\n[[Rope]]')
    assert said.links == [
        Link("Ana Cruz", "", "Mum", False, "owner", "owner"),
        Link("Lake", "", "Lake", False, "places", "places"),
        Link("Trips", "", "Trips", False, "up", "up"),
        Link("Rope", "", "Rope", False, "Rope"),
    ]


def test_the_line_around_a_link() -> None:
    said = note("# On [[Boat]]\n\nFirst line.\nWe took **the [[Lake|big lake]]** road,\nand on.\n\n- one [[Rope]]\n- two")
    assert [one.around for one in said.links] == ["On Boat", "We took the big lake road,", "one Rope"]
    [long] = note("word " * 200 + "[[Lake]]" + " after" * 200).links
    assert "word Lake after" in long.around and len(long.around) <= 242 and long.around[0] == long.around[-1] == "\u2026"


@pytest.mark.parametrize(
    "text, tags",
    [
        ("#boat", ["boat"]),
        ("On #\u00c1gua and #lake-house, #to_do.", ["\u00c1gua", "lake-house", "to_do"]),
        ("#\U0001f6a4", ["\U0001f6a4"]),
        ("#boat/repairs", ["boat/repairs"]),
        ("#boat/", ["boat"]),
        ("#1984 #y1984", ["y1984"]),
        ("C#boat page#boat a/#boat &#35;boat", []),
        ("#boat. (#lake) \u201c#sail\u201d *#rope*", ["boat", "lake", "sail", "rope"]),
        ("# boat", []),
        ("## On #boat", ["boat"]),
        ("#boat #Boat #BOAT", ["boat"]),
        ("`#boat` %%#boat%% $#boat$ [a](x#boat) https://example.org/#boat \\#boat", []),
        ("```\n#boat\n```", []),
        ("##boat #", []),
        ("---\ntags: [boat, '#lake', the house, 2020]\ntag: x\n---\n#Boat #sail", ["boat", "lake", "the house", "sail"]),
        ('---\nTag: "boat, #lake"\n---\n', ["boat", "lake"]),
    ],
)
def test_tags(text: str, tags: list[str]) -> None:
    assert [name for name, _where in note(text).tags] == tags


def test_where_a_tag_was() -> None:
    assert note("---\ntags: boat\n---\n#boat #sail").tags == [("boat", "property"), ("sail", "text")]


def test_headings_and_marks() -> None:
    said = note(
        "# The *boat*\n\nOne ^a1\n\nCosts\n---\n\n- x ^x-1\n- y\n\n^list\n\n### [[Lake|2020]] #sail\n\n`# no`\n\n> q\n\n^quote\n"
    )
    assert said.headings == [(1, "The boat"), (2, "Costs"), (3, "2020 #sail")]
    assert sorted(said.marks) == ["a1", "list", "quote", "x-1"]
    assert "^" not in said.words


def test_the_words_of_a_note() -> None:
    said = note(
        "---\nplace: Porto\n---\n# Boat\n\n**Bold** ==lit== and ~~gone~~ [[Lake|big lake]] [site](https://example.org/secret)\nnext `code`\n\n"
        "%%hidden%%\n\n| a | b |\n|---|---|\n| c | d |\n\n- [x] done\n\n```py\nprint(1)\n```\n\n$x^2$ &amp; <b>fat</b><!-- not --> [^1]\n\n"
        "<div>In <i>a</i> box<script>evil()</script></div>\n\n![[Boat]] ![[boat.jpg]] #tag\n\n[^1]: The foot.\n"
    )
    assert said.words == (
        "Boat\nBold lit and gone big lake site\nnext code\na b\nc d\ndone\nprint(1)\nx^2 & fat\nIn a box\nboat.jpg #tag\nThe foot."
    )


def test_a_comment_over_several_lines_and_one_that_never_ends() -> None:
    assert note("a\n%%\nb\n\n```\nc\n%%\nd").words == "a\nd"
    assert note("a\n\n%% b\nc %% d").words == "a\nd"
    assert note("a %% b\n\nc").words == "a %% b\nc"
    assert note("%%\na").words == "%%\na"


def test_text_of_any_system_and_any_encoding() -> None:
    said = read(b"\xef\xbb\xbf---\r\ntags: boat\r\n---\r\none\r\ntwo\rthree \xe9", "A/B.md")
    assert said.properties == {"tags": "boat"} and said.words == "one\ntwo\nthree \ufffd" and said.title == "B"


def test_the_small_vault_is_read_as_its_list_says() -> None:
    places, found = Places(NOTES), []
    read_ones = {path: read(text if isinstance(text, bytes) else text.encode(), path) for path, text in NOTES.items()}
    for path, one in read_ones.items():
        for link in one.links:
            to: Optional[str] = places.find(link.target, path) or (FILE if is_file(link.target) else None)
            found.append((path, link.embed, link.target, to))
    wanted = []
    for path, written, to in LINKS:
        inner = written.split("](")[1].strip("<>)") if "](" in written else written.strip("![]").split("|")[0].rstrip("\\")
        wanted.append((path, written.startswith("!"), inner.split("#")[0].replace("%20", " "), to))
    assert sorted(found, key=str) == sorted(wanted, key=str)
    everything = read_ones["Everything.md"]
    assert [name for name, _ in everything.tags] == ["all", "\u00c1gua", "to_do", "y1984", "boat", "boat/repairs", "\U0001f6a4"]
    assert everything.aliases == ["All of it", "The lot"]
    assert everything.created is not None and everything.created.precision == "minute"
    assert read_ones["Broken.md"].broken.startswith("title:") and "Still here, with Three laws." in read_ones["Broken.md"].words
    drawing = read_ones["Drawing.excalidraw.md"]
    assert drawing.drawing and drawing.words == "A plan of it." and drawing.title == "Drawing.excalidraw"
    assert unicodedata.normalize("NFC", read_ones["Letter.md"].links[0].target) == "\u00c1gua"


def test_a_hostile_note_is_read_in_a_moment() -> None:
    for path, text in HOSTILE.items():
        began = time.perf_counter()
        said = note(text, path)
        assert time.perf_counter() - began < 2, path
        if path in ("Script.md", "Svg.md", "Style.md"):  # (what is in a script is not a word of the note)
            assert "window.ran" not in said.words, said.words


@pytest.mark.parametrize(
    "piece",
    [
        "[",
        "[[",
        "![[a|",
        "*",
        "==",
        "%%",
        "#",
        "$",
        "`",
        "<",
        "> ",
        "- ",
        "^[",
        "[^1]",
        "http://a",
        "|",
        "~~a",
        "==a",
        "\n%%a",
        "$a ",
    ],
)
def test_no_note_takes_long(piece: str) -> None:
    began = time.perf_counter()
    note(piece * 5000)
    assert time.perf_counter() - began < 5
