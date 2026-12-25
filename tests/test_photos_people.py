"""People in the photos are identities of the box (Phase1-QfotoIntegration, D9 to D12)."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Iterator

import pytest

from caixa import owner as owner_file
from caixa.box import Box
from caixa.master import Master
from caixa.schema import MIGRATIONS, apply_migrations
from caixa.service import Service
from fixtures import family
from tagged_photos import tagged

pytest.importorskip("qfoto")


@pytest.fixture
def box(tmp_path: Path) -> Box:
    made = Box.create(tmp_path / "Box", name="Our box")
    with made.master() as master:
        master.add_person("Maria Costa", is_owner=True)
        master.commit()
    return made


def _photos(box: Box, *photos: Any) -> None:
    from qfoto import commands

    folder = box.root.parent / f"camera {len(list(box.root.parent.iterdir()))}"
    assert not commands.take_in(box.root / "Photos", tagged(folder, *photos)).of("failed")


def _take(box: Box) -> None:
    from caixa.photos import people

    people.take(box)
    people.write(box)


def _identities(box: Box) -> dict[str, Any]:
    with box.master(read_only=True) as master:
        return {p.name: p.category for p in master.people()}


def _whose(box: Box) -> dict[str, Any]:
    """Whose each name in the photos is."""
    with box.master(read_only=True) as master:
        return {
            str(r[0]): r[1]
            for r in master.connection.execute(
                "SELECT f.name, p.name FROM found_names f LEFT JOIN people p ON p.id = f.person_id "
                "WHERE f.source = 'photo_person'"
            )
        }


def _file(box: Box) -> dict[str, tuple[set[str], Any]]:
    from qfoto import commands

    people, back = commands.read_people(box.root / "Photos")
    assert back == commands.Back("Our box", "../index.html")
    return {one.name: (set(one.names), one.link) for one in people}


def test_each_name_is_an_identity(box: Box) -> None:
    with box.master() as master:
        joao = master.add_person("João Silva")
        master.add_alias(joao, "Joãozinho", "name", service="facebook")
        master.add_alias(joao, "Joka", "name", service="instagram")
        master.set_category([joao], "business")
        master.commit()
    _photos(
        box,
        ("a.jpg", ["Ana Silva", "Joaozinho"], ["People|Family|Ana Silva", "People|Friends|Joaozinho"]),
        ("b.jpg", ["Ana Silva", "maria  costa"], ["Trips|Lisbon", "People|Friends|Ana Silva"]),
        ("c.jpg", ["Ana Silva", "Rui"], ["People|Family|Ana Silva", "People|Colleagues|Rui"]),
        ("d.jpg", ["JOÃO SILVA"], []),
    )
    _take(box)
    # The owner and João are known: by their name, or by one of their other names. Others are new. Ana
    # is in Family, as most of her photos say; nobody touches the category João was given.
    assert _identities(box) == {
        "Maria Costa": None, "João Silva": "business", "Ana Silva": "family", "Rui": None,
    }  # fmt: skip
    assert _whose(box) == {
        "Ana Silva": "Ana Silva", "Joaozinho": "João Silva", "JOÃO SILVA": "João Silva",
        "maria costa": "Maria Costa", "Rui": "Rui",
    }  # fmt: skip
    told = _file(box)
    assert set(told) == {"Ana Silva", "João Silva", "Maria Costa", "Rui"}
    assert told["João Silva"][0] == {"Joaozinho", "Joka"}  # (Joãozinho is the same, but for the accent)
    before = _identities(box), _whose(box), told
    _take(box)
    assert (_identities(box), _whose(box), _file(box)) == before


def test_a_name_two_identities_share_is_neithers(box: Box) -> None:
    with box.master() as master:
        for name, service in (("Ana Silva", "facebook"), ("Ana Rocha", "instagram")):
            master.add_alias(master.add_person(name), "Aninhas", "name", service=service)
        master.commit()
    _photos(box, ("a.jpg", ["Aninhas"], []))
    _take(box)
    assert _whose(box) == {"Aninhas": "Aninhas"}


def test_what_was_decided_holds(box: Box) -> None:
    _photos(box, ("a.jpg", ["Ana", "Ana Silva", "Rui", "Tó", "Zé"], ["People|Family|Rui"]))
    _take(box)
    with box.master() as master:
        ids = {p.name: p.id for p in master.people()}
        master.merge_people(ids["Ana"], ids["Ana Silva"])
        master.rename_person(ids["Tó"], "António Reis")
        master.set_category([ids["Rui"]], "friends")
        master.delete_person(ids["Zé"])
        for person in ("Ana Silva", "Tó"):
            master.mark_by_hand(ids[person])
        master.commit()
        owner_file.add_removed(box, [{"person": "Zé"}])
        owner_file.save(box, master)
    _photos(box, ("b.jpg", ["Ana", "Tó", "Zé", "Rui"], ["People|Family|Rui"]))
    _take(box)
    now = {"Maria Costa": None, "Ana Silva": None, "Rui": "friends", "António Reis": None}
    whose = {"Ana": "Ana Silva", "Ana Silva": "Ana Silva", "Rui": "Rui", "Tó": "António Reis", "Zé": None}
    assert (_identities(box), _whose(box)) == (now, whose)
    told = _file(box)
    assert set(told) == {"Ana Silva", "Rui", "António Reis"}
    assert told["Ana Silva"][0] == {"Ana"} and told["António Reis"][0] == {"Tó"}
    # And after a reset, when the box knows only what the owner decided.
    from caixa.reset import reset_box

    reset_box(box)
    _take(box)
    assert (_identities(box), _whose(box)) == (now, whose)


def test_a_removed_person_who_may_come_back_does(box: Box) -> None:
    owner_file.add_removed(box, [{"person": "Ana Silva"}])
    _photos(box, ("a.jpg", ["Ana Silva"], []))
    _take(box)
    assert _whose(box) == {"Ana Silva": None} and "Ana Silva" not in _identities(box)
    data = owner_file.load(box)
    owner_file._write(box, {**data, "removed": []})
    _take(box)
    assert _whose(box) == {"Ana Silva": "Ana Silva"}


def test_a_library_of_its_own_brings_what_it_knows(box: Box) -> None:
    from qfoto import commands
    from qfoto.commands import Back, Person

    _photos(box, ("a.jpg", ["Aninhas", "Ana S."], []), ("b.jpg", ["Rui"], []))
    commands.write_people(
        box.root / "Photos",
        [Person("Ana Silva", ("Aninhas", "Ana S.", "Nita"), "../ana.html"), Person("Rui")],
        Back("Another box", "../../another.html"),
    )
    _take(box)
    assert _whose(box) == {"Aninhas": "Ana Silva", "Ana S.": "Ana Silva", "Rui": "Rui"}
    assert _file(box) == {"Ana Silva": ({"Aninhas", "Ana S.", "Nita"}, None), "Rui": (set(), None)}


def test_a_name_corrected_in_the_photos_leaves_nobody_behind(box: Box) -> None:
    import subprocess

    from qfoto import commands

    _photos(box, ("a.jpg", ["Ana Slva"], []), ("b.jpg", ["Rui"], []))
    _take(box)
    (photo,) = (box.root / commands.photos_of(box.root / "Photos", "Ana Slva")[0].path for _ in "1")
    subprocess.run(
        ["exiftool", "-q", "-overwrite_original", "-XMP-iptcExt:PersonInImage=Ana Silva",
         str(box.root / "Photos" / photo.relative_to(box.root))],
        check=True,
    )  # fmt: skip
    commands.scan(box.root / "Photos")
    _take(box)
    assert set(_identities(box)) == {"Maria Costa", "Ana Silva", "Rui"}


def test_the_link_leads_to_a_page_that_is_there(box: Box) -> None:
    _photos(box, ("a.jpg", ["Ana Silva", "Rui"], []))
    page = box.root / "People/Ana Silva/Ana Silva.html"
    page.parent.mkdir(parents=True)
    page.write_text("<p>Ana</p>", encoding="utf-8")
    _take(box)
    assert {name: link for name, (_, link) in _file(box).items()} == {
        "Ana Silva": "../People/Ana%20Silva/Ana%20Silva.html", "Rui": None,
    }  # fmt: skip


def test_without_photos_nothing_happens(box: Box) -> None:
    _take(box)
    assert not (box.root / "Photos").exists() and set(_identities(box)) == {"Maria Costa"}


@pytest.fixture
def older(tmp_path: Path) -> Iterator[Path]:
    """A master as version 11 made it, with a decided name, its item and a connection."""
    file = tmp_path / "caixa.sqlite"
    db = sqlite3.connect(file)
    db.execute("CREATE TABLE schema_version (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
    for version, sql in MIGRATIONS[:11]:
        db.executescript(sql)
        db.execute("INSERT INTO schema_version VALUES (?, 'then')", (version,))
    db.executescript(
        "INSERT INTO people (name, created_at) VALUES ('Ana', 'then');"
        "INSERT INTO items (id, type, collector, timestamp_utc, content_hash) VALUES ('i', 'post', 'facebook', 'then', 'h');"
        "INSERT INTO found_names (id, name, normalized, source, status, person_id, created_at, decided_at)"
        " VALUES (7, 'Ana', 'ana', 'friend', 'matched', 1, 'then', 'later');"
        "INSERT INTO found_name_items VALUES (7, 'i', 'depicted');"
        "INSERT INTO social_connections (platform, name, relation, found_name_id) VALUES ('facebook', 'Ana', 'friend', 7);"
    )
    db.commit()
    db.close()
    yield file


def test_an_older_box_keeps_every_name_and_what_hangs_on_it(older: Path) -> None:
    with Master(older) as master:
        db = master.connection
        assert tuple(db.execute("SELECT * FROM found_names").fetchone()) == (
            7, "Ana", "ana", "friend", "matched", 1, "then", "later",
        )  # fmt: skip
        assert db.execute("SELECT found_name_id FROM found_name_items").fetchone()[0] == 7
        assert db.execute("SELECT found_name_id FROM social_connections").fetchone()[0] == 7
        db.execute(
            "INSERT INTO found_names (name, normalized, source, created_at) VALUES ('B', 'b', 'photo_person', 'now')"
        )
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        db.execute("DELETE FROM found_names WHERE id = 7")  # what hangs on it still follows it
        assert db.execute("SELECT COUNT(*) FROM found_name_items").fetchone()[0] == 0
        assert db.execute("SELECT found_name_id FROM social_connections").fetchone()[0] is None
        apply_migrations(db)


# --- as the box is used ----------------------------------------------------------------------


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
    yield made
    made.close()


def _import(service: Service, collector: str, source: Path) -> None:
    done = service.wait(service.import_start(collector, str(source))["id"], 120)
    assert done["status"] == "done", done["error"]


def test_imports_and_changes_to_people_reach_the_gallery(
    service: Service, tmp_path: Path, fixture_family: Any
) -> None:
    box = Box.open(tmp_path / "Box")
    camera = tagged(tmp_path / "camera", ("a.jpg", ["Ana Costa", "Rui", "Zé"], []), ("b.jpg", ["Ana"], []))
    _import(service, "photos", camera)
    assert set(_identities(box)) == {family.OWNER.name, "Ana Costa", "Ana", "Rui", "Zé"}
    assert _file(box)["Ana Costa"] == (set(), None)
    # Another import draws the page of someone who is in the photos too: the gallery leads there.
    _import(service, "whatsapp", fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt")
    assert _file(box)["Ana Costa"][1] == "../People/Ana%20Costa/Ana%20Costa.html"
    # What the owner says of people, one way or another.
    ids = {p["name"]: p["id"] for p in service.people_list()["people"]}
    service.people_merge(ids["Ana"], ids["Ana Costa"])
    assert _file(box)["Ana Costa"][0] >= {"Ana"}
    service.people_rename(ids["Rui"], "Rui Alves")
    assert _file(box)["Rui Alves"][0] == {"Rui"}
    service.people_delete(people=["Zé"])
    assert set(_file(box)) == {"Ana Costa", "Rui Alves"}
    done = service.people_rename(ids["Ana Costa"], "Ana Costa Reis")
    service.wait(done["job"]["id"], 120)
    assert _file(box)["Ana Costa Reis"][1] == "../People/Ana%20Costa%20Reis/Ana%20Costa%20Reis.html"


def test_a_change_to_people_stands_while_the_photos_are_busy(service: Service, tmp_path: Path) -> None:
    from qfoto.library import Library

    box = Box.open(tmp_path / "Box")
    _import(service, "photos", tagged(tmp_path / "camera", ("a.jpg", ["Rui"], [])))
    (rui,) = (p["id"] for p in service.people_list()["people"] if p["name"] == "Rui")
    with Library.open(box.root / "Photos"):
        assert service.people_rename(rui, "Rui Alves")["person"]["name"] == "Rui Alves"
    assert set(_file(box)) == {"Rui"}
    service.people_rename(rui, "Rui Alves Pinto")
    assert _file(box) == {"Rui Alves Pinto": ({"Rui"}, None)}


def test_undoing_the_import_takes_its_people_away(service: Service, tmp_path: Path) -> None:
    box = Box.open(tmp_path / "Box")
    _import(service, "photos", tagged(tmp_path / "one", ("a.jpg", ["Rui"], ["People|Family|Rui"])))
    _import(service, "photos", tagged(tmp_path / "two", ("b.jpg", ["Rui", "Zé"], ["People|Friends|Zé"])))
    assert _identities(box) == {family.OWNER.name: None, "Rui": "family", "Zé": "friends"}
    assert service.wait(service.import_undo()["id"], 120)["status"] == "done"
    assert _identities(box) == {family.OWNER.name: None, "Rui": "family"}
    assert set(_file(box)) == {"Rui"}


@pytest.mark.parametrize("forget", [False, True])
def test_a_reset_leaves_the_photos_and_who_is_in_them(service: Service, tmp_path: Path, forget: bool) -> None:
    box = Box.open(tmp_path / "Box")
    _import(service, "photos", tagged(tmp_path / "camera", ("a.jpg", ["Ana", "Rui"], [])))
    ids = {p["name"]: p["id"] for p in service.people_list()["people"]}
    service.wait(service.people_merge(ids["Ana"], ids["Rui"])["job"]["id"], 120)
    before = sorted(p.name for p in (box.root / "Photos").rglob("*.jpg"))
    done = service.box_reset(forget_names=forget)
    assert done["left"] == [] and sorted(p.name for p in (box.root / "Photos").rglob("*.jpg")) == before
    assert _whose(box) == {"Ana": "Ana" if forget else "Rui", "Rui": "Rui"}
    assert set(_file(box)) == ({"Ana", "Rui"} if forget else {"Rui"})
    assert 'href="Photos/index.html"' in (box.root / "index.html").read_text(encoding="utf-8")
