"""Contacts are set once for a box (this Mac's Contacts, a vCard file, or both) and every import
uses them without asking again."""

from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

import pytest
from chattr.people import Contacts
from fixtures import family

from caixa import contacts, settings
from caixa.box import Box
from caixa.collectors.options import OptionsError, validate
from caixa.collectors.registry import discover
from caixa.service import Service
from caixa.state import State

ADDRESS_BOOK = """
CREATE TABLE Z_PRIMARYKEY (Z_ENT INTEGER PRIMARY KEY, Z_NAME TEXT);
INSERT INTO Z_PRIMARYKEY VALUES (22, 'ABCDContact');
CREATE TABLE ZABCDRECORD (Z_PK INTEGER PRIMARY KEY, Z_ENT INTEGER, ZFIRSTNAME TEXT, ZLASTNAME TEXT,
    ZORGANIZATION TEXT, ZCONTAINERWHERECONTACTISME INTEGER, ZLINKID TEXT);
CREATE TABLE ZABCDPHONENUMBER (Z_PK INTEGER PRIMARY KEY, ZOWNER INTEGER, ZFULLNUMBER TEXT);
CREATE TABLE ZABCDEMAILADDRESS (Z_PK INTEGER PRIMARY KEY, ZOWNER INTEGER, ZADDRESS TEXT,
    ZADDRESSNORMALIZED TEXT);
"""


@pytest.fixture
def mac(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A stand-in for this Mac's Contacts that knows the family's daughter by her number."""
    folder = tmp_path / "AddressBook"
    folder.mkdir()
    with sqlite3.connect(folder / "AddressBook-v22.abcddb") as db:
        db.executescript(ADDRESS_BOOK)
        db.execute("INSERT INTO ZABCDRECORD VALUES (1, 22, 'Ana', 'Costa', NULL, NULL, NULL)")
        db.execute("INSERT INTO ZABCDPHONENUMBER VALUES (1, 1, ?)", (family.ANA.phones[0],))
    monkeypatch.setattr("chattr.people.mac_contacts_folder", lambda: folder)
    monkeypatch.setattr("caixa.service.mac_contacts_folder", lambda: folder)
    return folder


@pytest.fixture
def box(tmp_path: Path) -> Box:
    return Box.create(tmp_path / "Box", "Test box")


def _voicemail(box: Box, fixture_family, options: dict | None = None):
    collector = discover().get("voicemail")
    chosen = validate(collector.info.options_schema, options or {})
    return collector.run(box, fixture_family.paths["iphone_voicemail"], chosen, lambda step: None)


def test_every_source_offers_the_contacts_file_from_settings(box: Box, fixture_family) -> None:
    registry = discover()
    message_sources = {d["id"] for d in registry.describe() if d["source"] == "chattr"}
    for collector in registry.all():
        if collector.info.id not in message_sources:  # documents have no contacts to read
            continue
        assert (
            collector.info.options_schema["properties"]["contacts"]["x-setting"] == "contacts.file"
        )
    service = Service(roots=[box.root.parent])
    service.box_open(str(box.root))
    service.settings_set({"contacts.file": str(fixture_family.paths["contacts"])})
    for described in service.collectors_list():
        if described["id"] not in message_sources:
            continue
        # the wizard starts with the saved file already filled in: nothing to ask
        saved = described["options_schema"]["properties"]["contacts"]["default"]
        assert saved == str(fixture_family.paths["contacts"])


def test_a_saved_contacts_file_names_people_without_being_asked_for(
    box: Box, fixture_family
) -> None:
    before = _voicemail(box, fixture_family)
    assert any(family.ANA.phones[0] in handle for handle in before.unresolved)
    settings.save(
        box, {"contacts.file": str(fixture_family.paths["contacts"]), "contacts.mac": False}
    )
    after = _voicemail(box, fixture_family)  # no contacts option given
    assert not any(family.ANA.phones[0] in handle for handle in after.unresolved)
    assert (box.root / "People" / family.ANA.name / "Voicemail").is_dir()


def test_this_macs_contacts_name_people_in_any_import(box: Box, fixture_family, mac: Path) -> None:
    assert settings.load(box)["contacts.mac"] is True  # on unless turned off
    result = _voicemail(box, fixture_family)
    assert not any(family.ANA.phones[0] in handle for handle in result.unresolved)
    assert (box.root / "People" / family.ANA.name / "Voicemail").is_dir()


def test_turning_the_macs_contacts_off_is_respected(box: Box, fixture_family, mac: Path) -> None:
    settings.save(box, {"contacts.mac": False})
    result = _voicemail(box, fixture_family)
    assert any(family.ANA.phones[0] in handle for handle in result.unresolved)


def test_a_contacts_file_that_is_not_there_is_refused_when_saved(box: Box, tmp_path: Path) -> None:
    with pytest.raises(OptionsError, match="there is no file"):
        settings.save(box, {"contacts.file": str(tmp_path / "missing.vcf")})


@pytest.fixture
def file(fixture_family, tmp_path: Path) -> Path:
    """A contacts file of the person's own, somewhere outside the box."""
    made = tmp_path / "Somewhere" / "contacts.vcf"
    made.parent.mkdir()
    made.write_bytes(fixture_family.paths["contacts"].read_bytes())
    return made


def _named_before(box: Box, file: Path) -> None:
    """A contacts file chosen in a Caixa that kept no more of it than where it is."""
    box.update_state(lambda document: document.update(settings={"contacts.file": str(file)}, settings_version=2))


def _opened(box: Box) -> Service:
    service = Service(roots=[box.root.parent])
    service.box_open(str(box.root))
    return service


def test_the_file_is_read_once_and_never_needed_again(box: Box, fixture_family, file: Path) -> None:
    settings.save(box, {"contacts.file": str(file), "contacts.mac": False})
    shutil.rmtree(file.parent)
    result = _voicemail(box, fixture_family)
    assert not any(family.ANA.phones[0] in handle for handle in result.unresolved)
    assert result.warnings == []
    service = _opened(box)
    ana = next(p["id"] for p in service.people_list()["people"] if p["name"] == family.ANA.name)
    drawn = service.wait(service.people_rename(ana, "Ana (daughter)")["job"]["id"], 60)
    assert drawn["status"] == "done", drawn["error"]
    assert (box.root / "People" / "Ana (daughter)" / "Voicemail").is_dir()
    assert service.settings_set({"speech.language": "pt"})["values"]["speech.language"] == "pt"
    service.close()


def test_a_file_that_was_gone_before_the_box_kept_it_stops_nothing(
    box: Box, fixture_family, file: Path
) -> None:
    settings.save(box, {"contacts.file": str(file), "contacts.mac": False})
    _voicemail(box, fixture_family)
    contacts.forget(box)  # as in a box of an earlier Caixa: it named people, and was not kept
    file.unlink()
    service = _opened(box)
    people = {person["name"]: person["id"] for person in service.people_list()["people"]}
    drawn = service.wait(service.people_rename(people[family.JOAO.name], "Dad")["job"]["id"], 60)
    assert drawn["status"] == "done", drawn["error"]
    assert (box.root / "People" / "Dad").is_dir()
    assert (box.root / "People" / family.ANA.name / "Voicemail").is_dir()  # she keeps her name
    assert service.settings_set({"speech.language": "pt"})["values"]["speech.language"] == "pt"
    checked = service.call("contacts.check")["file"]
    assert checked["on"] and checked["people"] == 0 and "Choose it again" in checked["problem"]
    service.close()
    said = _voicemail(box, fixture_family).warnings
    assert len(said) == 1 and str(file) in said[0] and "Choose it again" in said[0]


def test_a_box_of_an_earlier_caixa_keeps_its_file_once_it_is_opened(
    box: Box, fixture_family, file: Path
) -> None:
    _named_before(box, file)
    assert contacts.count(box) == 0
    _opened(box).close()
    file.unlink()
    assert contacts.count(box) >= 3
    result = _voicemail(box, fixture_family)
    assert not any(family.ANA.phones[0] in handle for handle in result.unresolved)


def test_a_newer_version_of_the_file_is_read_by_the_next_import(
    box: Box, fixture_family, file: Path
) -> None:
    settings.save(box, {"contacts.file": str(file), "contacts.mac": False})
    before = contacts.count(box)
    file.write_text(
        file.read_text(encoding="utf-8")
        + "BEGIN:VCARD\nVERSION:3.0\nFN:Someone New\nTEL:+15550199\nEND:VCARD\n",
        encoding="utf-8",
    )
    _voicemail(box, fixture_family)
    assert contacts.count(box) == before + 1
    file.write_text("not a vCard any more", encoding="utf-8")
    assert _voicemail(box, fixture_family).warnings == []  # (what was read stays)
    assert contacts.count(box) == before + 1


def test_only_names_numbers_and_addresses_are_kept(box: Box, tmp_path: Path) -> None:
    card = tmp_path / "one.vcf"
    card.write_text(
        "BEGIN:VCARD\nVERSION:3.0\nN:Costa;Ana;;;\nFN:Costa\\, Ana \\; \\\\ Ça va 🙂\n"
        "TEL;TYPE=CELL:(555) 010-0001\nEMAIL:ana@example.com\nBDAY:1990-01-01\nNOTE:a secret\n"
        "END:VCARD\n",
        encoding="utf-8",
    )
    settings.save(box, {"contacts.file": str(card)})
    kept = (box.caixa_dir / "contacts.sqlite").read_bytes()
    assert b"ana@example.com" in kept and b"secret" not in kept and b"1990" not in kept
    given = contacts.write(box, tmp_path / "given.vcf")
    assert given is not None
    known = Contacts.from_vcf(given)  # as Chattr reads it: the same as from the file itself
    assert known._people == Contacts.from_vcf(card)._people
    assert known.lookup("+15550100001") == "Costa, Ana ; \\ Ça va 🙂"


def test_an_undo_and_a_reset_leave_the_contacts_as_they_leave_the_settings(
    box: Box, fixture_family, file: Path
) -> None:
    service = _opened(box)
    voicemail = str(fixture_family.paths["iphone_voicemail"])
    assert service.wait(service.import_start("voicemail", voicemail, {})["id"], 120)["status"] == "done"
    service.settings_set({"contacts.file": str(file)})
    file.unlink()
    many = contacts.count(box)
    assert service.wait(service.import_undo()["id"], 120)["status"] == "done"
    assert contacts.count(box) == many >= 3
    service.box_reset()
    assert contacts.count(box) == many
    service.settings_set({"contacts.file": ""})  # taken out of Settings, and so out of the box
    assert contacts.count(box) == 0
    service.close()


def test_a_file_without_contacts_is_refused_when_chosen(box: Box, file: Path, tmp_path: Path) -> None:
    settings.save(box, {"contacts.file": str(file)})
    many, other = contacts.count(box), tmp_path / "notes.txt"
    other.write_text("not a vCard", encoding="utf-8")
    with pytest.raises(OptionsError, match="holds no vCards"):
        settings.save(box, {"contacts.file": str(other)})
    assert contacts.count(box) == many and settings.load(box)["contacts.file"] == str(file)


def test_settings_can_show_that_contacts_work(
    tmp_path: Path, box: Box, fixture_family, mac: Path
) -> None:
    service = Service(roots=[tmp_path], state=State(tmp_path / "home"))
    service.box_open(str(box.root))
    service.settings_set({"contacts.file": str(fixture_family.paths["contacts"])})
    checked = service.call("contacts.check")
    assert checked["mac"] == {"on": True, "people": 1, "problem": ""}
    assert (
        checked["file"]["on"] and checked["file"]["people"] >= 3 and not checked["file"]["problem"]
    )


def test_settings_say_when_this_macs_contacts_cannot_be_read(
    tmp_path: Path, box: Box, monkeypatch: pytest.MonkeyPatch
) -> None:
    empty = tmp_path / "Empty"
    empty.mkdir()
    monkeypatch.setattr("caixa.service.mac_contacts_folder", lambda: empty)
    service = Service(roots=[tmp_path], state=State(tmp_path / "home"))
    service.box_open(str(box.root))
    assert service.call("contacts.check")["mac"] == {"on": True, "people": 0, "problem": "empty"}
    monkeypatch.setattr("caixa.service.mac_contacts_folder", lambda: tmp_path / "nowhere")
    monkeypatch.setattr("caixa.service.sys.platform", "darwin")
    assert service.call("contacts.check")["mac"]["problem"] == "no_access"
    monkeypatch.setattr("caixa.service.sys.platform", "linux")
    assert service.call("contacts.check")["mac"]["problem"] == "not_a_mac"
