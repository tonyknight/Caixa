"""What the owner says about names is followed; and the file can be written by hand."""

from __future__ import annotations

from pathlib import Path

import pytest

from qaudio import answers
from qaudio.answers import Answers
from qaudio.errors import QaudioError
from qaudio.everyone import Everyone
from test_rows import song
from qaudio import filing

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
back:
  name: Caixa
  link: ../../index.html
leave: [Paper Lantern]
"""
NUMBER = "11111111-aaaa-4aaa-8aaa-000000000009"


@pytest.fixture
def said(tmp_path: Path) -> Answers:
    (tmp_path / "names.yaml").write_text(SAID, encoding="utf-8")
    return answers.read(tmp_path / "names.yaml")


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
    assert said.back == answers.Back("Caixa", "../../index.html")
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
    everyone = Everyone(None, said)
    one = song(
        1,
        ARTIST="Rui Prado and Ana Reis",
        ALBUM="Rain",
        COMPOSER=["Ana Reis", "Rui Prado & Ana Reis"],
    )
    two = song(2, ARTIST="Rui Prado", ALBUM="Rain")
    filing.meet([one, two], everyone)
    filing.plan([one, two], filing.Albums(everyone))
    assert one.tags.of("artist") == ["Rui Prado", "Ana Reis"] and one.tags.of("composer") == [
        "Ana Reis",
        "Rui Prado",
    ]
    assert one.album is two.album is not None and one.album.owner == "Rui Prado"


def test_what_is_written_is_read_again(tmp_path: Path, said: Answers) -> None:
    answers.write(tmp_path / "again.yaml", said)
    assert answers.read(tmp_path / "again.yaml") == said
    said.leave, said.back = [], None  # (these say nothing of who is who)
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
     ("links: {a: [x.html, 'C:/a.html']}", "web address"), ("back: Caixa", "`name` and a `link`"), ("back: {name: Caixa, link: 'file:///a'}", "web address"), ("same: [", "cannot be read"), ("just words", "only `same`")],
)  # fmt: skip
def test_what_is_wrong_is_said(tmp_path: Path, text: str, why: str) -> None:
    (tmp_path / "names.yaml").write_text(text)
    with pytest.raises(QaudioError, match=why):
        answers.read(tmp_path / "names.yaml")
