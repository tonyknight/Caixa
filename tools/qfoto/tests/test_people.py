"""The people file: which names are one person, and the way back."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import big_library
import pytest

from qfoto import index, people
from qfoto.errors import QfotoError
from qfoto.library import Library
from qfoto.people import Back, People, Person
from qfoto.rebuild import rebuild
from qfoto.scan import scan


@pytest.fixture
def root(tmp_path: Path) -> Path:
    (tmp_path / ".qfoto").mkdir()
    return tmp_path


def write(root: Path, text: str) -> None:
    people.path(root).write_text(text, "utf-8")


def test_what_the_file_says(root: Path) -> None:
    assert people.read(root) == People()
    write(root, "")
    assert people.read(root) == People()
    write(
        root,
        """
people_version: 1
back: { name: Caixa, link: ../index.html }
people:
  - name: Ana  Silva
    names: [Ana, "A. Silva"]
    link: ../people/ana%20silva.html
  - name: Tomás
""",
    )
    ana = Person("Ana Silva", ("Ana", "A. Silva"), "../people/ana%20silva.html")
    assert people.read(root) == People((ana, Person("Tomás")), Back("Caixa", "../index.html"))
    assert ana.keys == ["ana silva", "ana", "a. silva"]


@pytest.mark.parametrize(
    "text, why",
    [
        ("people: [", "cannot be read"),
        ("- Ana", "should begin with: people_version: 1"),
        ("people: []", "Add a line: people_version: 1"),
        ("people_version: 2", "people_version is 2, and this qfoto reads 1"),
        ("people_version: 1\npeople: Ana", "people should be a list"),
        ("people_version: 1\npeople: [Ana]", "person 1: this should have link, name, names"),
        ("people_version: 1\npeople: [{names: [Ana]}]", "person 1: it needs a name"),
        ("people_version: 1\npeople: [{name: Ana, nmaes: [A]}]", "person 1, Ana: .*'nmaes'"),
        ("people_version: 1\npeople: [{name: Ana, names: A}]", "names should be a list"),
        ("people_version: 1\npeople: [{name: Ana, names: [1950]}]", "digits needs quotes"),
        (
            "people_version: 1\npeople: [{name: Ana Silva, names: [Ana]}, {name: ANA}]",
            "“ANA” is given to two people, Ana Silva and ANA",
        ),
        ("people_version: 1\nback: {name: Caixa}", "back: it needs a link"),
        ("people_version: 1\nback: ../index.html", "back: this should have link, name"),
    ],
)
def test_a_file_that_is_wrong_says_where(root: Path, text: str, why: str) -> None:
    write(root, text)
    with pytest.raises(QfotoError, match=f"people.yaml.*{why}"):
        people.read(root)


@pytest.mark.parametrize(
    "link, good",
    [
        ("../index.html", True),
        ("people/Ana Silva.html#top", True),
        ("https://example.org/ana?a=b:c", True),
        ("HTTP://example.org", True),
        ("javascript:alert(1)", False),
        (" javascript:alert(1)", False),
        ("java\tscript:alert(1)", False),
        ("data:text/html,x", False),
        ("file:///home/ana/x.html", False),
        ("/home/ana/x.html", False),
        ("//example.org/x", False),
        ("C:/people/ana.html", False),
        ("..\\people\\ana.html", False),
        ("https:ana", False),
        ("https://[", False),
    ],
)
def test_links_lead_to_the_web_or_from_the_master_folder(link: str, good: bool) -> None:
    if good:
        assert people.checked(link) == link
    else:
        with pytest.raises(QfotoError, match="should be a web address"):
            people.checked(link)


def test_what_another_program_writes_can_be_read(root: Path) -> None:
    several = [Person("Ana Silva", ("Ana", "1950", "yes"), "../people/ana.html"), Person("Zoë: M.")]
    back = Back("Caixa", "../index.html")
    assert people.write(root, several, back)
    assert people.read(root) == People(tuple(several), back)
    assert people.path(root).read_text("utf-8").startswith("# Which names in the photos")
    assert not people.write(root, several, back)
    with pytest.raises(QfotoError, match="given to two people"):
        people.write(root, [*several, Person("ana")])
    with pytest.raises(QfotoError, match="should be a web address"):
        people.write(root, [Person("Ana", (), "javascript:alert(1)")])
    assert people.read(root) == People(tuple(several), back)


# --- in the gallery's files ---


def handed(root: Path) -> tuple[Any, Any]:
    """What the page is given of the file, and the mark of it in the manifest."""
    data = root / ".qfoto/gallery/data"
    text = (data / "manifest.js").read_text("utf-8")
    mark = json.loads(text[len("qfoto.manifest(") : -3]).get("people")
    if not (data / "people.js").exists():
        return None, mark
    text = (data / "people.js").read_text("utf-8")
    assert text.startswith("qfoto.people(")
    return json.loads(text[len("qfoto.people(") : -3]), mark


def test_the_page_gets_who_is_in_the_photos(tmp_path: Path) -> None:
    big_library.build(tmp_path, photos=300, pictures=0)
    with Library.open(tmp_path) as library:
        index.write(library)
        assert handed(tmp_path) == (None, None)
        ask = "SELECT person_name FROM cx_person ORDER BY person_name LIMIT 2"
        first, second = (name for (name,) in library.database.execute(ask))
        known = Person("Someone Else", (first.upper(), "Nobody"), "../people/1.html")
        people.write(
            library.root, [known, Person("Not in any photo"), Person(second)], Back("Up", "..")
        )
        written = index.write(library, ())
        assert written == 2  # people.js and the manifest
        said, mark = handed(tmp_path)
        assert mark
        assert said == {
            "back": {"name": "Up", "link": ".."},
            "people": [
                {"name": "Someone Else", "names": [first.upper(), "Nobody"], "link": "../people/1.html"},
                {"name": second, "names": [], "link": None},
            ],
        }  # fmt: skip
        assert index.write(library, ()) == 0
        people.path(tmp_path).unlink()
        assert index.write(library, ()) == 1
        assert handed(tmp_path) == (None, None)


def test_work_does_not_begin_with_a_file_that_is_wrong(tmp_path: Path) -> None:
    big_library.build(tmp_path, photos=30, pictures=0)
    with Library.open(tmp_path) as library:
        index.write(library)
        people.write(library.root, [], Back("Up", ".."))
        index.write(library, ())
    before = handed(tmp_path)
    write(tmp_path, "people: [")
    with Library.open(tmp_path) as library:
        with pytest.raises(QfotoError, match="people.yaml"):
            scan(library)
        assert not (library.gallery / "unfinished").exists()
        # A change of an album does not wait for the file to be put right: people stay as they were.
        index.write(library, ())
        assert handed(tmp_path) == before
    with pytest.raises(QfotoError, match="people.yaml"):
        rebuild(tmp_path)
    assert not (tmp_path / ".qfoto/data/qfoto.new.db").exists()
