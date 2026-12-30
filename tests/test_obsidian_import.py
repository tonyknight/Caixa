"""A vault that is a folder, brought into a box and up to date (Istanbul/Obsidian, D5 to D12, D36, R6; Rules, section 11)."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

import pytest
from note_vaults import LINKS, NOTES, OTHERS, folder, write

from caixa.box import Box
from caixa.collectors.base import Asks, Cancelled, Collector, Progress
from caixa.collectors.inputs import InputError
from caixa.collectors.obsidian import Obsidian
from caixa.obsidian import files as files_
from caixa.obsidian import importing, store
from caixa.obsidian.files import sha256
from caixa.obsidian.importing import compare
from caixa.obsidian.store import Known
from caixa.service import Service, ServiceError


@pytest.fixture
def box(tmp_path: Path) -> Box:
    return Box.create(tmp_path / "box", "Maria's box")


@pytest.fixture
def vault(tmp_path: Path) -> Path:
    return folder(tmp_path / "from" / "My Vault")


def quiet(_step: Progress) -> None:
    pass


def bring(box: Box, vault: Path, **options: Any) -> Any:
    return Obsidian().run(box, vault, {"workers": 2, **options}, quiet)


def files(at: Path) -> dict[str, bytes]:
    return {p.relative_to(at).as_posix(): p.read_bytes() for p in at.rglob("*") if p.is_file() and not p.is_symlink()}


def inside(box: Box, name: str = "My Vault") -> dict[str, bytes]:
    return files(box.root / "Obsidian" / name)


def rows(box: Box, sql: str) -> list[tuple[Any, ...]]:
    with box.master(read_only=True) as master:
        return [tuple(row) for row in master.connection.execute(sql)]


def notes(box: Box) -> dict[str, Any]:
    said = "SELECT n.path, i.id, i.timestamp_utc, i.time_precision, n.written_by, n.changed_at, n.gone_at, i.text FROM notes n JOIN items i ON i.id = n.item_id"
    return {row[0]: dict(zip(("id", "when", "precision", "by", "changed", "gone", "text"), row[1:])) for row in rows(box, said)}


def log(box: Box, since: int = 0) -> dict[str, list[str]]:
    said: dict[str, list[str]] = {}
    for operation, path in rows(
        box,
        f"SELECT c.operation, n.path FROM change_log c LEFT JOIN notes n ON n.item_id = c.item_id WHERE c.change > {since} ORDER BY n.path",
    ):
        said.setdefault(operation, []).append(path)
    return said


def last(box: Box) -> int:
    return int(rows(box, "SELECT COALESCE(MAX(change), 0) FROM change_log")[0][0])


def index(box: Box, key: str = "v1") -> dict[str, Any]:
    said = re.fullmatch(
        r"take\(\"[^\"]+\",(.*)\);\n", (box.root / f"Obsidian/.reader/data/{key}/index.js").read_text("utf-8"), re.S
    )
    assert said
    found: dict[str, Any] = json.loads(json.loads(said.group(1)))
    return found


# --- a first import ---


def test_it_is_an_importer_like_the_others() -> None:
    importer = Obsidian()
    assert isinstance(importer, Collector) and isinstance(importer, Asks)
    assert (importer.info.id, importer.info.name, importer.info.inputs) == ("obsidian", "Obsidian", ("folder",))


def test_all_notes_come_byte_for_byte_and_nothing_else(box: Box, vault: Path) -> None:
    before = files(vault)
    said = bring(box, vault)
    assert (said.inserted, said.updated, said.unchanged, said.warnings) == (len(NOTES), 0, 0, [])
    assert inside(box) == {path: data for path, data in before.items() if path in NOTES}
    assert files(vault) == before
    for path in NOTES:
        assert (box.root / "Obsidian" / "My Vault" / path).stat().st_mtime == (vault / path).stat().st_mtime
    assert sorted(p.name for p in (box.root / "Obsidian").iterdir()) == [".reader", "My Vault", "index.html"]
    assert log(box) == {"insert": sorted(NOTES)}
    assert rows(box, "SELECT collector, inserted, status FROM imports") == [("obsidian", len(NOTES), "done")]
    assert not (box.work_dir("obsidian") / "coming.json").exists() and not (box.root / "Obsidian/.reader/part").exists()


def test_dates_come_from_the_note_its_name_and_its_file(box: Box, vault: Path) -> None:
    bring(box, vault)
    said = notes(box)
    assert (said["Version 2.0.md"]["when"], said["Version 2.0.md"]["precision"], said["Version 2.0.md"]["by"]) == (
        "2022-02-01T00:00:00+00:00", "month", "property",
    )  # fmt: skip
    assert (said["Journal/2020-08-22.md"]["when"], said["Journal/2020-08-22.md"]["by"]) == ("2020-08-22T00:00:00+00:00", "name")
    assert said["Journal/2020-08-23 Dinner.md"]["by"] == "file" == said["Three laws.md"]["by"]
    moment = (vault / "Three laws.md").stat().st_mtime
    assert importing.datetime.fromisoformat(said["Three laws.md"]["when"]).timestamp() == moment
    shown = index(box)
    assert shown["name"] == "My Vault" and len(shown["notes"]) == len(NOTES)
    assert (
        shown["written"][shown["notes"].index("Version 2.0")] == "2022-02" and shown["notes"].index("Three laws") in shown["weak"]
    )


def test_links_lead_where_the_rules_say(box: Box, vault: Path) -> None:
    bring(box, vault)
    said = "SELECT n.path, t.path, l.file FROM note_links l JOIN notes n USING (item_id) LEFT JOIN notes t ON t.item_id = l.to_item_id"
    found = [(path, to or ("a file" if file else None)) for path, to, file in rows(box, said)]
    assert sorted(found, key=str) == sorted(((path, to) for path, _link, to in LINKS), key=str)


def test_a_vaults_settings_are_read(box: Box, vault: Path) -> None:
    write(
        vault,
        {
            ".obsidian/daily-notes.json": '{"format": "DD.MM.YYYY"}',
            ".obsidian/app.json": '{"strictLineBreaks": true}',
            "21.08.2020.md": "x",
        },
    )
    bring(box, vault)
    said = notes(box)
    assert said["21.08.2020.md"]["by"] == "name" == said["Journal/2020-08-22.md"]["by"]
    assert rows(box, "SELECT strict, daily, kind, source FROM note_vaults") == [(1, "DD.MM.YYYY", "folder", str(vault.resolve()))]


# --- again ---


def test_the_same_vault_again_changes_nothing(box: Box, vault: Path) -> None:
    bring(box, vault)
    before, since, was = inside(box), last(box), notes(box)
    for path in NOTES:  # (copied to another computer and back: the text is the same, the dates are not)
        os.utime(vault / path, (1_700_000_000, 1_700_000_000))
    said = bring(box, vault)
    assert (said.inserted, said.updated, said.unchanged) == (0, 0, len(NOTES))
    assert inside(box) == before and log(box, since) == {} and notes(box) == was


def test_what_is_new_changed_moved_and_gone(box: Box, vault: Path) -> None:
    write(vault, {"Empty one.md": "", "Empty two.md": ""})
    bring(box, vault)
    was, since = notes(box), last(box)
    write(vault, {"New.md": "x", "Three laws.md": "1. Only one\n", "Empty three.md": ""})
    (vault / "Water").mkdir()
    (vault / "\u00c1gua.md").rename(vault / "Water" / "All about it.md")
    (vault / "Trips").rename(vault / "Travels")
    (vault / "Letter.md").unlink()
    (vault / "Empty two.md").unlink()
    said = bring(box, vault)
    now = notes(box)
    assert (said.inserted, said.updated) == (2, 5)
    assert now["Water/All about it.md"]["id"] == was["\u00c1gua.md"]["id"] and "\u00c1gua.md" not in now
    assert now["Travels/Lake.md"]["id"] == was["Trips/Lake.md"]["id"]
    assert now["Three laws.md"]["id"] == was["Three laws.md"]["id"] and now["Three laws.md"]["text"].endswith("Only one")
    assert {path for path, one in now.items() if one["gone"]} == {"Empty two.md", "Letter.md"}
    assert "2 notes are no longer in the vault: Empty two.md, Letter.md. They stay in the box, marked so." in said.warnings
    there = inside(box)
    assert "Letter.md" in there and "Trips/Lake.md" not in there and not (box.root / "Obsidian/My Vault/Trips").exists()
    logged = log(box, since)
    assert logged["insert"] == ["Empty three.md", "New.md"] and "delete" not in logged
    assert sorted(logged["update"]) == sorted(
        ["Three laws.md", "Water/All about it.md", "Travels/Lake.md", "Letter.md", "Empty two.md"]
    )
    assert len(sum(logged.values(), [])) == len(set(sum(logged.values(), [])))
    shown = index(box)
    assert [shown["notes"][number] for number in shown["gone"]] == ["Empty two", "Letter"]


def test_a_note_that_was_gone_is_there_again(box: Box, vault: Path) -> None:
    bring(box, vault)
    text = (vault / "Letter.md").read_bytes()
    (vault / "Letter.md").unlink()
    bring(box, vault)
    gone, since = notes(box)["Letter.md"], last(box)
    assert gone["gone"] and bring(box, vault).updated == 0 and notes(box)["Letter.md"]["gone"] == gone["gone"]
    (vault / "Letter.md").write_bytes(text)
    assert (
        bring(box, vault).warnings == [] and not notes(box)["Letter.md"]["gone"] and log(box, since) == {"update": ["Letter.md"]}
    )


def test_a_note_that_cannot_be_read_this_time_stays_and_is_named(box: Box, vault: Path) -> None:
    bring(box, vault)
    since = last(box)
    (vault / "Letter.md").rename(vault / ".Letter.md.icloud")
    said = bring(box, vault)
    assert said.warnings == ["1 note or folder could not be read. Letter.md: it is in iCloud, and not on this computer yet."]
    assert not notes(box)["Letter.md"]["gone"] and log(box, since) == {} and "Letter.md" in inside(box)


def test_what_somebody_changed_in_the_box_is_kept_beside(box: Box, vault: Path) -> None:
    bring(box, vault)
    here = box.root / "Obsidian" / "My Vault"
    write(
        here, {"Three laws.md": "Mine.\n", "Letter.md": "Mine too.\n", "New.md": "My own.\n", "Notes of mine.md": "Only here.\n"}
    )
    write(vault, {"Three laws.md": "A new law.\n", "New.md": "Theirs.\n"})
    said = bring(box, vault)
    there = inside(box)
    assert there["Three laws (changed in the box).md"] == b"Mine.\n" and there["Three laws.md"] == b"A new law.\n"
    assert there["Letter (changed in the box).md"] == b"Mine too.\n" and there["Letter.md"] == (vault / "Letter.md").read_bytes()
    assert there["New (changed in the box).md"] == b"My own.\n" and there["New.md"] == b"Theirs.\n"
    assert there["Notes of mine.md"] == b"Only here.\n"
    [warning] = said.warnings
    assert warning.startswith("3 notes were changed in the box. The vault's are there now, and the changed ones beside them: ")
    assert set(notes(box)) == set(NOTES) | {"New.md"}
    assert bring(box, vault).warnings == [] and inside(box) == there


def test_a_file_that_somebody_took_out_of_the_box_comes_again(box: Box, vault: Path) -> None:
    bring(box, vault)
    (box.root / "Obsidian/My Vault/Letter.md").unlink()
    since = last(box)
    bring(box, vault)
    assert "Letter.md" in inside(box) and log(box, since) == {}


def test_a_note_neither_in_the_vault_nor_in_the_box_goes(box: Box, vault: Path) -> None:
    bring(box, vault)
    since = last(box)
    (box.root / "Obsidian/My Vault/Letter.md").unlink()
    (vault / "Letter.md").unlink()
    bring(box, vault)
    assert "Letter.md" not in notes(box) and [one for one in log(box, since)] == ["delete"]


def test_a_note_that_cannot_be_written_is_named_and_the_others_come(
    box: Box, vault: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bring(box, vault)
    write(vault, {"Letter.md": "Another.\n", "New.md": "x"})
    real = importing.Path.read_bytes

    def changing(path: Path) -> bytes:
        data = real(path)
        return data + b"more" if path.name == "Letter.md" and "from" in path.parts else data

    monkeypatch.setattr(importing.Path, "read_bytes", changing)
    said = bring(box, vault)
    assert said.warnings == [
        "1 note could not come in: Letter.md: It was changed while it was being read. Import again to bring it in."
    ]
    assert "New.md" in notes(box) and notes(box)["Letter.md"]["text"].startswith("Letter\nTo")
    monkeypatch.undo()
    assert bring(box, vault).updated == 1 and notes(box)["Letter.md"]["text"].endswith("Another.")


# --- comparing, by itself ---


def test_of_several_with_the_same_text_the_one_with_the_same_name_moved() -> None:
    def known(path: str, text: str, gone: Optional[str] = None) -> Known:
        when = importing.When(importing.datetime(2020, 1, 1, tzinfo=importing.timezone.utc), "day")
        return Known(f"id {path}", path, sha256(text.encode()), when, "file", None, 0, gone)

    box = {
        one.path: one
        for one in (known("a/One.md", "x"), known("a/Two.md", "x"), known("a/None.md", ""), known("Was.md", "y", gone="2020"))
    }
    there = {
        path: sha256(text.encode())
        for path, text in {"b/Two.md": "x", "b/Three.md": "x", "b/none.md": "", "c.md": "", "Is.md": "y"}.items()
    }
    found = compare(box, there)
    assert found.moved == {"b/Two.md": "a/Two.md", "b/none.md": "a/None.md", "b/Three.md": "a/One.md", "Is.md": "Was.md"}
    assert found.new == ["c.md"] and not found.gone and not found.stay


# --- stopped, and run again ---


def everything(box: Box) -> Any:
    """What a box has of its vaults, but for numbers and moments that each import makes anew."""
    said = notes(box)
    links = rows(
        box,
        "SELECT n.path, l.position, t.path, l.target FROM note_links l JOIN notes n USING (item_id) LEFT JOIN notes t ON t.item_id = l.to_item_id ORDER BY 1, 2",
    )
    tags = rows(box, "SELECT n.path, t.tag FROM note_tags t JOIN notes n USING (item_id) ORDER BY 1, t.position")
    shown = {path: data for path, data in files(box.root / "Obsidian").items() if not path.endswith((".js", ".html"))}
    found = index(box)
    changes = sorted((op, item, version) for op, item, version in rows(box, "SELECT operation, item_id, version FROM change_log"))
    for one in said.values():
        one["gone"] = bool(one["gone"])
    return said, links, tags, shown, [found[key] for key in ("notes", "written", "gone", "tags", "pieces")], changes


def change(vault: Path) -> None:
    write(vault, {"New.md": "[[Rui Prado]]", "Three laws.md": "Other laws.\n", "Rui Prado.md": "A friend."})
    (vault / "Trips").rename(vault / "Travels")
    (vault / "Letter.md").unlink()


class Stop(BaseException):
    """The computer was switched off."""


def test_stopped_at_any_step_and_run_again_it_ends_the_same(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Killed after each file, before and after the database is written, and while the reader is drawn; at the first import and at
    a later one."""
    monkeypatch.setattr(files_, "TOGETHER", 1)
    vault = folder(tmp_path / "from" / "My Vault")
    whole = Box.create(tmp_path / "whole", "Maria's box")
    bring(whole, vault)
    first = everything(whole)
    later = folder(tmp_path / "later" / "My Vault")
    change(later)
    bring(whole, later, into="in:My Vault")
    second = everything(whole)

    def run(box: Box, source: Path, at: Optional[int]) -> bool:
        """An import that is killed at the step of this number; whether it was."""
        count = 0

        def step(*_said: Any) -> None:
            nonlocal count
            count += 1
            if at is not None and count > at:
                raise Stop

        real = importing.draw, importing.draw_page, store.save
        with monkeypatch.context() as patch:
            patch.setattr(importing, "draw", lambda *said: (step(), real[0](*said))[1])
            patch.setattr(importing, "draw_page", lambda *said: (step(), real[1](*said))[1])
            patch.setattr(store, "save", lambda *said: (real[2](*said), step())[0])
            try:
                Obsidian().run(box, source, {"workers": 1, **({"into": "in:My Vault"} if store.vaults_of(box) else {})}, step)
            except Stop:
                return True
        return False

    at = 0
    while True:
        box = Box.create(tmp_path / f"box {at}", "Maria's box")
        stopped = run(box, vault, at)
        write(box.root / "Obsidian/.reader/part", {".caixa-left": "half of a no"})
        run(box, vault, None)
        assert everything(box) == first, at
        stopped = run(box, later, at) or stopped
        run(box, later, None)
        assert everything(box) == second, at
        if not stopped:
            break
        at += 1
    assert at > 20


def test_a_person_can_stop_it(box: Box, vault: Path) -> None:
    def stop(step: Progress) -> None:
        if step.stage == "importing":
            raise Cancelled

    with pytest.raises(Cancelled):
        Obsidian().run(box, vault, {}, stop)
    assert notes(box) == {} and bring(box, vault).inserted == len(NOTES)


# --- which vault it is ---


def test_what_can_be_no_vault_is_refused(box: Box, tmp_path: Path) -> None:
    write(
        tmp_path, {"two/One/.obsidian/app.json": "{}", "two/One/a.md": "x", "two/Two/.obsidian/app.json": "{}", "none/a.txt": "x"}
    )
    for source, said in (
        (tmp_path / "nowhere", "There is no folder"),
        (tmp_path / "two", "There are several vaults in two: One, Two."),
        (tmp_path / "none", "There is no Markdown file in none."),
        (box.root / "Inbox", "That is in this box already."),
        (tmp_path, "The box itself is in that folder."),
    ):
        for act in (lambda: Obsidian().ask(source, box), lambda: Obsidian().preview(source, {}, box), lambda: bring(box, source)):
            with pytest.raises(InputError, match=re.escape(said)):
                act()
    assert not (box.root / "Obsidian").exists()


def test_a_vault_in_a_folder_is_pointed_out(tmp_path: Path) -> None:
    write(tmp_path / "notes", {"One/.obsidian/app.json": "{}", "One/a.md": "x"})
    said = Obsidian().preview(tmp_path / "notes", {})
    assert said.about[0] == "notes: a folder of Markdown files with 1 note."
    assert said.about[-1] == "There is a vault in it, One. To bring in that one alone, choose its own folder."


def test_its_name_and_one_that_was_moved(box: Box, vault: Path, tmp_path: Path) -> None:
    asked = Obsidian().ask(vault, box)
    assert asked.about == ["My Vault: an Obsidian vault with 17 notes."]
    assert (
        set(asked.options_schema["properties"]) == {"name", "workers"}
        and asked.options_schema["properties"]["name"]["default"] == "My Vault"
    )
    bring(box, vault, name="Maria's notes")
    assert list(store.vaults_of(box)) == ["Maria's notes"] and len(inside(box, "Maria's notes")) == len(NOTES)
    assert set(Obsidian().ask(vault, box).options_schema["properties"]) == {"workers"}
    assert bring(box, vault).inserted == 0  # (it is known by its folder)
    with pytest.raises(InputError, match="has this vault already, as Maria's notes"):
        bring(box, vault, name="Another")

    other = vault.rename(tmp_path / "Maria's Notes")
    asked = Obsidian().ask(other, box)
    assert asked.options_schema["required"] == ["name"] and "default" not in asked.options_schema["properties"]["name"]
    assert asked.options_schema["properties"]["into"]["enum"] == ["new", "in:Maria's notes"]
    with pytest.raises(InputError, match="The box has a vault that is called Maria's notes, from another folder"):
        bring(box, other)
    since = last(box)
    assert bring(box, other, into="in:Maria's notes").unchanged == len(NOTES) and log(box, since) == {}
    assert rows(box, "SELECT source FROM note_vaults") == [(str(other.resolve()),)]


def test_names_that_a_folder_cannot_have(box: Box, vault: Path) -> None:
    for name in ("a/b", ".reader", "index.html", "x" * 200, "What?"):
        with pytest.raises(InputError):
            bring(box, vault, name=name)
    with pytest.raises(InputError, match="no vault that is called Nobody"):
        bring(box, vault, into="in:Nobody")
    assert not (box.root / "Obsidian").exists()


def test_two_vaults_in_one_reader(box: Box, vault: Path, tmp_path: Path) -> None:
    bring(box, vault)
    bring(box, write(tmp_path / "Second", {"a.md": "[[b]]", "b.md": "x"}))
    listed = (box.root / "Obsidian/.reader/data/vaults.js").read_text("utf-8")
    assert "My Vault" in listed and "Second" in listed and "Maria's box" in listed
    assert index(box, "v2")["notes"] == ["a", "b"] and index(box)["name"] == "My Vault"


# --- before saying yes ---


def test_the_preview_says_what_would_come_and_writes_nothing(box: Box, vault: Path) -> None:
    def there() -> dict[str, bytes]:
        return {path: data for path, data in files(box.root).items() if not path.endswith(("-shm", "-wal"))}

    before = there()
    said = Obsidian().preview(vault, {}, box)
    assert (said.items, said.first, said.last, said.blocked) == (17, "2020-08-21", "2022-02-01", "")
    assert said.about == [
        "My Vault: an Obsidian vault with 17 notes.",
        "Written from 2020 to 2022, as far as the notes say.",
        "It becomes the vault My Vault of the box.",
        "6 links lead to notes that were never written.",
        "4 other files stay out: 1 base, 1 canvas, 1 jpg, 1 pdf.",
        "1 link to another place stays out: Elsewhere.md.",
    ]
    assert there() == before and len(OTHERS) > 4
    bring(box, vault)
    assert "The box has it already, as My Vault. Nothing in it is new." in Obsidian().preview(vault, {}, box).about
    change(vault)
    since, before = last(box), files(box.root / "Obsidian")
    about = Obsidian().preview(vault, {}, box).about
    assert "The box has it already, as My Vault. 2 new, 1 changed, 1 moved." in about
    assert "1 note is no longer in the vault: Letter.md. It stays in the box, marked so." in about
    assert last(box) == since and files(box.root / "Obsidian") == before


def test_too_little_room_is_said_before(box: Box, vault: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(importing, "free", lambda _box: 100)
    assert "not enough room" in Obsidian().preview(vault, {}, box).blocked
    with pytest.raises(InputError, match="not enough room"):
        bring(box, vault)


def test_two_names_that_the_boxs_disk_cannot_tell_apart(box: Box, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    vault = write(tmp_path / "V", {"Boat.md": "a", "boat.md": "b", "c.md": "c"})
    if len(list(vault.iterdir())) < 3:
        pytest.skip("neither can this one")
    assert bring(box, vault).inserted == 3
    monkeypatch.setattr(importing, "tells_capitals_apart", lambda _folder: False)
    other = Box.create(tmp_path / "other", "x")
    said = bring(other, vault)
    assert said.inserted == 2 and said.warnings == [
        "1 note or folder could not be read. boat.md: the box's disk cannot tell its name from Boat.md."
    ]


# --- with all of Caixa ---


def test_from_the_command_line_and_again(box: Box, vault: Path) -> None:
    def caixa(*said: str) -> str:
        done = subprocess.run([sys.executable, "-m", "caixa", *said, "--box", str(box.root)], capture_output=True, text=True)
        assert done.returncode == 0, done.stderr
        return done.stdout

    assert "It becomes the vault Notes of the box." in caixa(
        "import", "obsidian", str(vault), "--preview", "--option", "name=Notes"
    )
    assert caixa("import", "obsidian", str(vault), "--option", "name=Notes").startswith("17 new, 0 changed, 0 unchanged")
    write(vault, {"New.md": "x"})
    assert "1 new, 0 changed, 17 unchanged" in caixa("again", "1")


def test_the_service_asks_and_refuses_in_words(box: Box, vault: Path, tmp_path: Path) -> None:
    service = Service(box.root)
    try:
        assert service.import_ask("obsidian", str(vault))["about"] == ["My Vault: an Obsidian vault with 17 notes."]
        with pytest.raises(ServiceError, match="There is no Markdown file"):
            (tmp_path / "empty").mkdir()
            service.import_preview("obsidian", str(tmp_path / "empty"))
        done = service.wait(service.import_start("obsidian", str(vault))["id"])
        assert done["status"] == "done" and done["result"]["inserted"] == 17
    finally:
        service.close()


def test_without_the_packages_for_notes_the_rest_works_and_it_says_what_to_install() -> None:
    code = """
import sys
class No:
    def find_spec(self, name, *_):
        if name.split(".")[0] in ("markdown_it", "mdit_py_plugins", "nh3", "yaml"):
            raise ModuleNotFoundError(f"No module named {name!r}", name=name)
sys.meta_path.insert(0, No())
import caixa.obsidian.importing, caixa.obsidian.reader
from caixa.collectors.obsidian import Obsidian
try:
    Obsidian().preview("/", {})
except Exception as error:
    print(type(error).__name__, error)
"""
    said = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert said.stdout.startswith("InputError Caixa cannot import notes: ") and "nh3" in said.stdout, said.stderr
