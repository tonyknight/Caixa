"""The notes of vaults on the box's own pages: the left bar, the dashboard and its years, the find box, the search for words and
the README (Istanbul/Obsidian, D35, R12)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Iterator

import pytest
from fixtures import family
from index_page import bar, cards, piece, under
from note_box import bring as bring_alone
from note_box import notes
from note_vaults import NOTES, folder, large, repository, write

from caixa.box import Box
from caixa.documents.view import chattrs_index
from caixa.obsidian import README, pages
from caixa.obsidian.links import address
from caixa.service import Service

MANY = len(NOTES)


@pytest.fixture
def service(tmp_path: Path) -> Iterator[Service]:
    made = Service(roots=[tmp_path])
    made.box_create(str(tmp_path / "Box"), name="Our box", owner=family.OWNER.name)
    yield made
    made.close()


@pytest.fixture
def box(service: Service) -> Box:
    return service._require_box()


@pytest.fixture
def vault(tmp_path: Path) -> Path:
    return folder(tmp_path / "from" / "My Vault")


def bring(service: Service, source: Path, collector: str = "obsidian") -> None:
    done = service.wait(service.import_start(collector, str(source))["id"], 120)
    assert done["status"] == "done", done["error"]
    assert not [said for said in done["result"]["warnings"] if "index" in said]


def index(box: Box) -> str:
    return (box.root / "index.html").read_text(encoding="utf-8")


def files(box: Box) -> dict[str, bytes]:
    return {
        one.relative_to(box.root).as_posix(): one.read_bytes()
        for one in box.root.rglob("*")
        if one.is_file() and ".caixa" not in one.relative_to(box.root).parts
    }


def leads(vault: str, path: str) -> str:
    """The reader's address for a note, as a person would write it down."""
    from urllib.parse import quote

    return f"Obsidian/index.html#vault={quote(vault)}&note={quote(address(path))}"


def test_notes_alone_have_the_whole_first_page_and_nothing_is_left_of_them(service: Service, box: Box, vault: Path) -> None:
    before = files(box)
    bring(service, vault)
    page = index(box)
    assert chattrs_index(box) and 'class="find-input"' in page and (box.root / ".data" / "find-1.js").is_file()
    assert (
        f'href="Obsidian/index.html#vault=My%20Vault"><span class="dot c-out"></span>My Vault <span class="n">{MANY}</span>'
        in bar(page)
    )
    assert 'data-section="group-obsidian"' in bar(page) and list(cards(page)) == ["Obsidian"]
    assert "empty" not in page.split('<div class="brand">', 1)[1].split("</div>", 1)[0]
    service.wait(service.import_undo()["id"], 120)
    assert files(box) == before


def test_the_card_and_the_years_know_only_days_that_were_said(service: Service, box: Box, vault: Path) -> None:
    write(vault, {f"Journal/2019-02-{day:02}.md": "A day.\n" for day in range(1, 13)})
    bring(service, vault)
    link, count, line = cards(index(box))["Obsidian"]
    assert (link, count) == ("Obsidian/index.html#vault=My%20Vault", str(MANY + 12))
    assert line == "in My Vault · 2019–2022"  # (and not 2023, which only the dates of the files say)
    [source] = pages.sources(box)
    said = [one for one in notes(box).values() if one["by"] != "file"]
    assert sum(source["months"].values()) == len(said) < MANY + 12
    assert source["months"]["2019-02"] == 12 and source["months"]["2020-08"] == 3 and "2023-05" not in source["months"]
    assert (source["first"], source["last"]) == ("2019-02-01", "2022-02-01")
    assert re.search(r'<div class="ov-obsidian" style="height:[\d.]+%"></div>', index(box))
    assert '<i class="ov-obsidian"></i>Obsidian' in index(box) and ".ov-obsidian { background:#" in index(box)


def test_two_vaults_have_one_card(service: Service, box: Box, vault: Path, tmp_path: Path) -> None:
    bring(service, vault)
    bring(service, repository(tmp_path / "from" / "Work").at)
    page = index(box)
    assert re.findall(r'href="(Obsidian/[^"]*)"', bar(page)) == [
        "Obsidian/index.html#vault=My%20Vault",
        "Obsidian/index.html#vault=Work",
    ]
    link, count, line = cards(page)["Obsidian"]
    assert (link, count) == ("Obsidian/index.html", str(2 * MANY)) and line.startswith("in 2 vaults · ")


def test_an_import_again_is_seen_on_the_page(service: Service, box: Box, tmp_path: Path) -> None:
    made = repository(tmp_path / "from" / "My Vault")
    bring(service, made.at)
    made.commit("2021-01-01", "Less", {"Broken.md": None, "Latin.md": None, "New.md": "New.\n"})
    bring(service, made.at)
    assert cards(index(box))["Obsidian"][1] == str(MANY - 1)
    found = {row["n"] for row in under(box.root, "b") + under(box.root, "n") if row["k"] == "note"}
    assert "New" in found and "Broken" not in found


def test_titles_and_other_names_are_found(service: Service, box: Box, vault: Path) -> None:
    bring(service, vault)

    def rows(letter: str, name: str) -> list[dict[str, Any]]:
        return [one for one in under(box.root, letter) if one["k"] == "note" and one["n"] == name]

    boats = rows("b", "Boat")  # (two of one name: each says where it is)
    assert {one["h"]: one["s"] for one in boats} == {
        leads("My Vault", "Projects/Boat.md"): "My Vault · Projects · 2020-08-21",
        leads("My Vault", "Old/Projects/Boat.md"): "My Vault · Old/Projects",
    }
    assert [one["a"] for one in boats if one["a"]] == [["The boat"]] and not rows("t", "Boat")  # (nobody looks for "the")
    assert rows("m", "Ana Cruz")[0]["a"] == ["Mum"] and rows("a", "Ana Cruz") == rows("m", "Ana Cruz")
    assert rows("a", "\u00c1gua")[0]["h"] == leads("My Vault", "\u00c1gua.md")
    assert rows("v", "Version 2.0")[0]["s"] == "My Vault · 2022-02"  # (as much of the day as is known)
    assert rows("0", "2020-08-22")[0]["s"] == "My Vault · Journal · 2020-08-22"


def test_a_note_deleted_in_a_plain_vault_says_so(service: Service, box: Box, vault: Path) -> None:
    bring(service, vault)
    (vault / "Broken.md").unlink()
    bring(service, vault)
    [row] = [one for one in under(box.root, "b") if one["n"] == "Broken"]
    assert row["s"] == "My Vault · deleted in the vault"
    assert cards(index(box))["Obsidian"][1] == str(MANY)


def test_words_are_found_in_notes_and_apart_from_messages(
    service: Service, box: Box, vault: Path, fixture_family: Any, tmp_path: Path
) -> None:
    write(vault, {"Trips/Party.md": "The birthday cake for the party.\n"})
    bring(service, vault)
    [hit] = service.search_text("birthday cake")["hits"]
    assert (hit["service"], hit["conversation"], hit["title"]) == ("Obsidian", "My Vault", "Party")
    assert hit["file_path"] + hit["anchor"] == leads("My Vault", "Trips/Party.md") and "[birthday]" in hit["snippet"]
    bring(service, fixture_family.paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt", "whatsapp")
    word = "the"
    both = service.search_text(word, limit=500)["hits"]
    only = service.search_text(word, notes=True, limit=500)["hits"]
    without = service.search_text(word, notes=False, limit=500)["hits"]
    assert only and without and len(both) == len(only) + len(without)
    assert {one["service"] for one in only} == {"Obsidian"} and "Obsidian" not in {one["service"] for one in without}
    assert all(one["title"] is None for one in without)


def test_the_readme_speaks_of_them(service: Service, box: Box, vault: Path) -> None:
    readme = box.root / "README.md"
    new = readme.read_text(encoding="utf-8")
    assert new.count(README) == 1
    old = new.replace(README, "")  # a box made before there were any
    readme.write_text(old, encoding="utf-8")
    bring(service, vault)
    assert readme.read_text(encoding="utf-8") == new
    service.wait(service.import_undo()["id"], 120)
    assert readme.read_text(encoding="utf-8") == old
    # One that somebody wrote is left alone.
    readme.write_text("Mine.\n", encoding="utf-8")
    bring(service, vault)
    assert readme.read_text(encoding="utf-8") == "Mine.\n"


def test_the_readme_keeps_its_order_whatever_came_first(tmp_path: Path) -> None:
    from caixa import photos
    from caixa.audio import AUDIO
    from caixa.video import VIDEO

    box = Box.create(tmp_path / "Box", "Our box")
    readme = box.root / "README.md"
    new = readme.read_text(encoding="utf-8")
    for paragraph in (README, photos.README, AUDIO.readme, VIDEO.readme):
        readme.write_text(readme.read_text(encoding="utf-8").replace(paragraph, ""), encoding="utf-8")
    bring_alone(box, folder(tmp_path / "from" / "My Vault"))
    VIDEO.tell_readme(box)
    photos.tell_readme(box)
    AUDIO.tell_readme(box)
    assert readme.read_text(encoding="utf-8") == new


def test_a_box_without_notes_says_nothing_of_them(tmp_path: Path) -> None:
    box = Box.create(tmp_path / "Box", "Our box")
    assert pages.links(box) == [] and pages.sources(box) == [] and pages.found(box) == []


@pytest.mark.slow
def test_ten_thousand_notes_are_on_the_page_soon(tmp_path: Path) -> None:
    import time

    box = Box.create(tmp_path / "Box", "Our box")
    bring_alone(box, large(tmp_path / "from" / "Large"), workers=3)
    begun = time.monotonic()
    [group], [source], rows = pages.links(box), pages.sources(box), pages.found(box)
    took = time.monotonic() - begun
    assert group["links"][0]["count"] == source["items"] == len(rows) == 10_000
    assert took < 2, f"{took:.1f} s"
