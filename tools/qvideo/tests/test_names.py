"""Which names are one, and who is a guest; what the owner says about artists is followed, and the file can be written by hand."""

from __future__ import annotations

from pathlib import Path

import pytest

from qvideo import answers, names
from qvideo.answers import Answers
from qvideo.errors import QvideoError
from qvideo.everyone import Everyone

SAID = """
same:
  The Paper Lanterns: [Paper Lantern, The Lanterns]
  "311": [three eleven]
different:
  - [Ana Reis, Ana Reís]
  - [Rui Prado, Rui Prada]
several:
  Rui Prado & Ana Reis: [Rui Prado, Ana Reis]
links:
  Rui Prado: ../People/Rui Prado.html
  Ana Reis: [https://musicbrainz.org/artist/1, "https://ana.example/#reis"]
leave: [Paper Lantern]
"""
NUMBER = "11111111-aaaa-4aaa-8aaa-000000000009"


@pytest.fixture
def said(tmp_path: Path) -> Answers:
    (tmp_path / "names.yaml").write_text(SAID, encoding="utf-8")
    return answers.read(tmp_path / "names.yaml")


def test_guests() -> None:
    for text, wanted in {
        "Salt (feat. Rui Prado & Ana Reis)": ("Salt", ["Rui Prado", "Ana Reis"]),
        "Salt [ft. Rui Prado] (Live)": ("Salt (Live)", ["Rui Prado"]),
        "Salt feat. Rui Prado, Ana Reis (Live)": ("Salt (Live)", ["Rui Prado", "Ana Reis"]),
        "Salt featuring Rui Prado": ("Salt", ["Rui Prado"]),
        "Salt (with Rui Prado)": ("Salt", ["Rui Prado"]),
        "Salt (With Strings)": ("Salt (With Strings)", []),
        "Dance (with Me)": ("Dance (with Me)", []),
        "Dance (with the choir)": ("Dance (with the choir)", []),
        "Six ft under": ("Six ft under", []),
        "A feat of strength": ("A feat of strength", []),
        "(feat. Rui Prado)": ("(feat. Rui Prado)", []),
    }.items():
        assert names.guests(text, title=True) == wanted, text
    assert names.guests("Ana Reis (With Olle Brandt)") == ("Ana Reis", ["Olle Brandt"])


def test_names_that_are_one() -> None:
    same = [
        "The Paper Lanterns",
        "paper lanterns",
        "Paper Lanterns, The",
        "PAPER-LANTERNS",
        "Päper Lanterns",
    ]
    assert {names.key(one) for one in same} == {"paperlanterns"}
    assert names.key("Salt & Rope") == names.key("Salt and Rope") == names.key("Salt + Rope")
    assert names.key("!!!") == "!!!" and names.key("The The") == names.key("the the")
    assert names.key("Ana Reis") != names.key("Ana Reys")
    assert [names.sort_name(one) for one in ("The Lanterns", "A Boat", "Theodora", "Ana Reis")] == [
        "Lanterns, The",
        "Boat, A",
        "Theodora",
        "Ana Reis",
    ]


def test_who_is_one_and_who_is_not(said: Answers) -> None:
    everyone = Everyone(None, said)
    one = everyone.of("the lanterns")
    assert (
        one is everyone.of("PAPER LANTERN") is everyone.of("Paper Lanterns, The")
        and one.shown == "The Paper Lanterns"
    )
    assert everyone.of("Three Eleven").shown == "311"
    ana, other = everyone.of("Ana Reis"), everyone.of("Ana Reís")
    assert ana is not other and other is everyone.of("ana reís") and ana is everyone.of("ANA REIS")
    assert everyone.of("Rui Prado").link == "../People/Rui Prado.html" and other.link is None
    assert ana.link == "https://musicbrainz.org/artist/1\nhttps://ana.example/#reis"
    assert said.leaves(one.key) and not said.leaves(ana.key)
    assert len(everyone.all) == 5


def test_the_same_number_is_the_same_one(said: Answers) -> None:
    everyone = Everyone(None, said)
    one, other = everyone.of("Olle Brandt"), everyone.of("Olof Brandt", NUMBER)
    everyone.count(["Olle Brandt", "Olle Brandt", "Olof Brandt"])
    assert one is not other
    both = everyone.of("Olle Brandt", NUMBER)
    assert (
        both is other is everyone.of("Olle Brandt")
        and both.shown == "Olle Brandt"
        and both.spellings["Olle Brandt"] == 2
    )
    # but not when the owner says they are two, or MusicBrainz does
    rui = everyone.of("Rui Prado", NUMBER[:-1] + "1")
    assert everyone.of("Rui Prada", NUMBER[:-1] + "1") is not rui
    assert everyone.of("Tomás Vale", NUMBER[:-1] + "2") is not everyone.of(
        "Inês Lobo", NUMBER[:-1] + "3"
    )
    assert everyone.of("Tomás Vale", NUMBER[:-1] + "3") is everyone.of("Tomás Vale")


def test_a_name_that_stands_for_several(said: Answers) -> None:
    assert said.who("Rui Prado and Ana Reis") == ["Rui Prado", "Ana Reis"]
    assert said.who("Rui Prado") is None


def test_what_is_written_is_read_again(tmp_path: Path, said: Answers) -> None:
    answers.write(tmp_path / "again.yaml", said)
    assert answers.read(tmp_path / "again.yaml") == said
    said.leave = []  # (it says nothing of who is who)
    assert answers.of(said.text()) == said
    text = (tmp_path / "again.yaml").read_text("utf-8")
    assert (
        "The Paper Lanterns: [Paper Lantern, The Lanterns]" in text
        and "- [Rui Prado, Rui Prada]" in text
    )
    answers.write(tmp_path / "none.yaml", Answers())
    assert (
        answers.read(tmp_path / "none.yaml") == Answers() == answers.read(tmp_path / "missing.yaml")
    )


def test_answering() -> None:
    said = Answers(same={"Ana Reis": ["Ana R."]})
    said.say_same("Anna Reis", "Ana Reis")
    assert said.same == {"Anna Reis": ["Ana Reis", "Ana R."]} and said.key("ana r.") == said.key(
        "Anna Reis"
    )
    said.say_different("Rui Prado", "Rui Prada")
    assert said.apart(said.key("RUI PRADO"), said.key("Rui Prada"))
    said.say_same("Rui Prado", "Rui Prada")  # another answer takes the place of the first
    assert not said.different and said.key("Rui Prada") == said.key("Rui Prado")
    said.links = {"Ana Reis": ["../Ana.html", "https://www.wikidata.org/wiki/Q1"]}
    said.say_link("Anna Reis", "https://musicbrainz.org/artist/1")  # who is meant is one page
    assert said.links == {"Anna Reis": ["../Ana.html", "https://musicbrainz.org/artist/1"]}


@pytest.mark.parametrize(
    ("text", "why"),
    [("same: [a, b]", "Name:"), ("different: [a, b]", "lists of two"), ("other: 1", "only `same`"), ("same: {a: [{b: c}]}", "should be a name"),
     ("links: 3", "address"), ("links: {a: 'javascript:alert(1)'}", "web address"), ("links: {a: /home/ana.html}", "from the vault's folder"),
     ("links: {a: [x.html, 'C:/a.html']}", "web address"), ("back: {name: Caixa}", "only `same`"), ("same: [", "cannot be read"), ("just words", "only `same`")],
)  # fmt: skip
def test_what_is_wrong_is_said(tmp_path: Path, text: str, why: str) -> None:
    (tmp_path / "names.yaml").write_text(text)
    with pytest.raises(QvideoError, match=why):
        answers.read(tmp_path / "names.yaml")
