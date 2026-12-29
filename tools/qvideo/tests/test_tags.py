"""People and subjects: what the owner and another program say of tags, and what comes of it (Rules, section 7)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from inside_vaults import read as piece
from video_family import film

from qvideo import cli, tags
from qvideo.errors import QvideoError
from qvideo.scan import scan
from qvideo.tags import Answers, Back, People, Person, Said
from qvideo.undo import imports, take_back
from qvideo.vault import Vault

YAML = """
people:
  Ana Cruz: [Ana C, Aninhas]
  Rui Prado:
subjects:
  Lake House: The lake
none: [copy, final]
"""


def said(folder: Path, answers: str = "", people: Any = None) -> Said:
    (folder / tags.FILE).write_text(answers, "utf-8")
    if people is not None:
        (folder / tags.PEOPLE).write_text(json.dumps(people), "utf-8")
    return tags.read(folder)


def what(of: Said, *names: str) -> list[tuple[str, str, str, str | None] | None]:
    found = [of.of(of.key(name)) for name in names]
    return [one and (one.name, one.kind, one.said_by, one.link) for one in found]


def test_the_answers_may_be_written_by_hand(tmp_path: Path) -> None:
    all = said(tmp_path, YAML)
    ana = ("Ana Cruz", "person", "owner", None)
    assert what(all, "ana cruz", "ANINHAS", "Ana-C", "Rui Prado") == [ana, ana, ana, ("Rui Prado", "person", "owner", None)]  # fmt: skip
    assert what(all, "the lake", "Copy", "Tilda") == [("Lake House", "subject", "owner", None), ("copy", "none", "owner", None), None]  # fmt: skip
    assert all.key("Aninhas") == all.key("Ana Cruz") == "anacruz" and all.key("Tilda") == "tilda"
    path = tmp_path / tags.FILE
    tags.write(path, all.answers)
    assert tags.read(tmp_path).text() == all.text() and "Ana Cruz: [Ana C, Aninhas]" in path.read_text()  # fmt: skip
    assert tags.of(all.text()).text() == all.text() and tags.of("").text() == Said().text()
    assert said(tmp_path, "people: [Ana Cruz, Rui Prado]").answers.people == {"Ana Cruz": [], "Rui Prado": []}  # fmt: skip


@pytest.mark.parametrize(
    "text, why",
    [
        ("people: {Ana: [], Rui: [ana]}", "“ana” stands there twice: for Ana, and for Rui"),
        ("people: [Paris]\nsubjects: [Paris]", "stands there twice"),
        ("persons: [Ana]", "only `people`, `subjects`, `none` are known"),
        ("people: {yes: []}", "written in quotes"),
        ("none: {a: b}", "a list"),
        ("people: Ana", "stands each name"),
        ("people: [", "cannot be read"),
    ],
)
def test_what_is_wrong_is_said(tmp_path: Path, text: str, why: str) -> None:
    with pytest.raises(QvideoError, match="tags.yaml") as error:
        said(tmp_path, text)
    assert why in str(error.value)


def test_the_people_file(tmp_path: Path) -> None:
    ana = {"name": "Ana Cruz Prado", "names": ["Ana Cruz"], "link": "../../people/ana.html"}
    paris = {"name": "Paris", "names": ["Paris Hill"], "link": "https://example.com/paris"}
    all = said(tmp_path, YAML + "\n", {"people_version": 1, "people": [ana, paris, {"name": "Tilda"}], "back": {"name": "Box", "link": "../../index.html"}})  # fmt: skip
    # Hers is the name of the program, with the other names of both.
    hers = ("Ana Cruz Prado", "person", "owner", "../../people/ana.html")
    assert what(all, "Ana Cruz Prado", "Aninhas", "Ana Cruz") == [hers] * 3
    assert len({all.key(one) for one in ("Ana Cruz Prado", "Ana C", "Ana Cruz")}) == 1
    assert what(all, "Tilda") == [("Tilda", "person", "program", None)] and all.back == Back("Box", "../../index.html")  # fmt: skip
    # What the owner says is a subject stays one, and two whom the program knows as one are one.
    all = Said(Answers({"Ana": [], "Ana C.": []}, {"Paris": []}), People((Person("Ana Cruz", ("Ana", "Ana C")), Person("Paris", ("Paris Hill",)))))  # fmt: skip
    assert what(all, "Paris", "Paris Hill", "Ana", "Ana C") == [("Paris", "subject", "owner", None), ("Paris", "person", "program", None), *[("Ana Cruz", "person", "owner", None)] * 2]  # fmt: skip
    assert len({all.key(one) for one in ("Paris", "Paris Hill", "Ana", "Ana C", "Ana Cruz")}) == 3
    path = tmp_path / tags.PEOPLE
    assert tags.write_people(path, [Person("Ana", ("A",), "x.html")], Back("Box", "../index.html"))
    assert not tags.write_people(path, [Person("Ana", ("A",), "x.html")], Back("Box", "../index.html"))  # fmt: skip
    assert tags.read_people(path) == People((Person("Ana", ("A",), "x.html"),), Back("Box", "../index.html"))  # fmt: skip


@pytest.mark.parametrize(
    "people, why",
    [
        ({"people": []}, "people_version should be 1"),
        ({"people_version": 1, "people": [{"names": ["A"]}]}, "person 1 needs a `name`"),
        ({"people_version": 1, "people": [{"name": "A"}, {"name": "B", "names": ["a"]}]}, "“a” is given to two people"),
        ({"people_version": 1, "people": [{"name": "A", "link": "javascript:alert(1)"}]}, "should be a web address"),
        ({"people_version": 1, "back": {"name": "Box", "link": "/etc/passwd"}}, "back: `link`"),
        ({"people_version": 1, "people": [{"name": "A", "age": 3}]}, "and nothing else"),
        ([], "the file should have"),
    ],
)  # fmt: skip
def test_what_is_wrong_in_the_people_file_is_said(tmp_path: Path, people: Any, why: str) -> None:
    with pytest.raises(QvideoError, match="people.json") as error:
        said(tmp_path, "", people)
    assert why in str(error.value)


def test_answers_are_added() -> None:
    all = Answers({"Ana Cruz": ["Ana C"]}, {"Harbour": []}, ["copy"])
    all.say("Rui", "people")
    all.say_same("Aninhas", "ana cruz")
    all.say_same("Ana C", "Ana Cruz")  # (known already)
    all.say("COPY", "subjects")
    all.say("Harbour", "none")
    assert all == Answers({"Ana Cruz": ["Ana C", "Aninhas"], "Rui": []}, {"COPY": []}, ["Harbour"])
    all.say("Aninhas", "subjects")  # she was no person after all, by whatever name
    all.say_same("Rui", "Rui Prado")
    assert all.people == {"Rui Prado": ["Rui"]} and all.subjects["Ana Cruz"] == ["Ana C", "Aninhas"]


# --- In a vault ------------------------------------------------------------------------------------------


@pytest.fixture
def source(tmp_path: Path) -> Path:
    for look, name in enumerate(
        ("(2004-07-04) 18-30-05 [Ana Cruz] [copy]", "(2004-07-05) [Aninhas]", "(2006-01-01) [Lake House] [Aninhas] [ana cruz]", "(2006-01-02) [ANINHAS]")
    ):  # fmt: skip
        film(tmp_path / "from" / f"{name}.mp4", "avc", look, 1)
    return tmp_path / "from"


@pytest.fixture
def root(tmp_path: Path, source: Path) -> Path:
    assert run("import", source, "--to", tmp_path / "v", "--purpose", "home") == 0
    return tmp_path / "v"


def run(*given: str | Path) -> int:
    return cli.main([str(one) for one in given])


def shown(root: Path) -> dict[str, tuple[int, int, list[str]]]:
    """The tags as the page has them: what each is, its videos, and its other names."""
    with Vault.open(root) as vault:
        there, videos = piece(vault, "tags"), piece(vault, "videos/0")
    ids = [first + k for first, many in zip(*[iter(there["ids"])] * 2) for k in range(many)]
    names = there["tag"].split("\n") if ids else []
    assert len(videos["tagged"]) == sum(there["videos"])
    return {name: (int(there["kind"][k]), there["videos"][k], there["others"].get(str(ids[k]), [])) for k, name in enumerate(names)}  # fmt: skip


def test_until_it_is_answered_it_is_a_tag(capsys: pytest.CaptureFixture[str], root: Path) -> None:
    said = capsys.readouterr().out
    assert (
        "4 tags could be a person or something else: Aninhas, Ana Cruz, copy, Lake House." in said
    )
    assert f"To say which each is: qvideo tags {root}" in said
    assert shown(root) == {"Ana Cruz": (0, 2, []), "copy": (0, 1, []), "Aninhas": (0, 3, []), "Lake House": (0, 1, [])}  # fmt: skip


def test_answers_are_followed_without_reading_a_file(root: Path, capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    (root / ".qvideo" / tags.FILE).write_text(YAML, "utf-8")
    with Vault.open(root) as vault:
        report = scan(vault)
    assert report.answered and not (report.again or report.changed)
    now = {"Ana Cruz": (1, 4, ["Aninhas", "Ana C"]), "Lake House": (2, 1, ["The lake"])}
    assert shown(root) == now
    assert run("scan", root) == 0 and "Nothing has changed." in capsys.readouterr().out
    assert run("rebuild", root) == 0 and shown(root) == now
    with Vault.open(root) as vault:
        rows = vault.database.execute("SELECT people, other_tags FROM cx_video_overview ORDER BY cx_date").fetchall()  # fmt: skip
        assert rows[0] == ("Ana Cruz", None) and rows[2][1] == "Lake House"
    # The other way: what was one is two again, and a remark is a tag.
    (root / ".qvideo" / tags.FILE).write_text("people: [Aninhas]\n")
    assert run("scan", root) == 0
    assert "and was followed" in capsys.readouterr().out
    assert shown(root) == {"Aninhas": (1, 3, []), "Ana Cruz": (0, 2, []), "copy": (0, 1, []), "Lake House": (0, 1, [])}  # fmt: skip


def test_the_people_file_is_followed(root: Path) -> None:
    path = root / ".qvideo" / tags.PEOPLE
    ana = Person("Ana Cruz Prado", ("Ana Cruz", "Aninhas"), "../../people/ana.html")
    tags.write_people(path, [ana, Person("Nobody Here")], Back("Box", "../../index.html"))
    assert run("scan", root) == 0
    assert shown(root)["Ana Cruz Prado"] == (1, 4, ["Aninhas", "Ana Cruz"])
    with Vault.open(root) as vault:
        assert list(piece(vault, "tags")["links"].values()) == [["../../people/ana.html"]]
        assert piece(vault, "manifest")["back"] == {"name": "Box", "link": "../../index.html"}
        rows = vault.database.execute("SELECT kind, said_by FROM cx_tag ORDER BY tag").fetchall()
    assert rows == [("person", "program"), (None, None), (None, None)]
    path.unlink()
    assert run("scan", root) == 0 and "Ana Cruz Prado" not in shown(root)


def test_a_file_that_is_wrong_stops_an_import_before_anything(root: Path, source: Path, capsys: pytest.CaptureFixture[str]) -> None:  # fmt: skip
    film(source / "(2010-01-01).mp4", "avc", 9, 1)
    (root / ".qvideo" / tags.FILE).write_text("people: [Ana, ana]\nsubjects: [Ana]\n")
    assert run("import", source, "--to", root) == 2
    assert "tags.yaml" in capsys.readouterr().err and not (root / "2010").exists()


def test_a_new_video_with_another_name_of_hers(root: Path, source: Path, tmp_path: Path) -> None:  # fmt: skip
    (root / ".qvideo" / tags.FILE).write_text(YAML, "utf-8")
    film(source / "(2011-01-01) [Ana C] [final].mp4", "avc", 9, 1)
    assert run("import", source, "--to", root) == 0
    assert shown(root)["Ana Cruz"] == (1, 5, ["Aninhas", "Ana C"]) and "final" not in shown(root)
    with Vault.open(root) as vault:
        take_back(vault, imports(vault)[-1].number, tmp_path / "back")
    assert shown(root)["Ana Cruz"] == (1, 4, ["Aninhas", "Ana C"])


def test_each_is_asked_about_once(root: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:  # fmt: skip
    capsys.readouterr()
    assert run("tags", root) == 0  # not on a screen: only the list
    listed = capsys.readouterr().out
    assert listed.startswith("Aninhas  (3 videos: 2004/(2004-07-05) [Aninhas].mp4, …)\n") and len(listed.splitlines()) == 4  # fmt: skip
    asked: list[str] = []
    answers = iter(["Nobody", "ana CRUZ", "p", "", "n", "s"])

    def answer(prompt: str) -> str:
        asked.append(prompt)
        return next(answers)

    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", answer)
    assert run("tags", root) == 0
    said = capsys.readouterr().out
    assert "Nobody and nothing here is called Nobody." in said and "And Ana Cruz? [p/s] " in asked
    assert "1 of 4:  Aninhas" in said and "4 of 4:  Lake House" in said
    assert (root / ".qvideo" / tags.FILE).read_text().count("Ana Cruz: [Aninhas]") == 1
    # (Ana Cruz was asked about too, but is one with Aninhas by then: Enter said nothing.)
    assert shown(root) == {"Ana Cruz": (1, 4, ["Aninhas"]), "Lake House": (2, 1, [])}
    assert run("tags", root) == 0 and "Every tag here has its answer." in capsys.readouterr().out


def test_entertainment_has_no_tags(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    Vault.create(tmp_path / "v", "entertainment").close()
    assert run("tags", tmp_path / "v") == 2 and "have no tags" in capsys.readouterr().err
