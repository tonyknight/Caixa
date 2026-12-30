"""What the reader's page is given (Istanbul/Obsidian, D30; R5)."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from note_vaults import FILE as A_FILE
from note_vaults import LINKS, NOTES, OTHERS, folder, large

from caixa.obsidian import reader, reading
from caixa.obsidian.dates import read
from caixa.obsidian.reader import FILE, UNWRITTEN, Shown, Vault, order, write_page, write_vault
from caixa.obsidian.taking import take, take_all
from caixa.obsidian.vault import scan


def taken(path: Path, name: str) -> Any:
    """What a data file hands over."""
    said = (path / ".reader/data" / f"{name}.js").read_text("utf-8")
    found = re.fullmatch(r"take\((\"[^\"]+\"),(.*)\);\n", said, re.S)
    assert found and json.loads(found.group(1)) == name
    return json.loads(json.loads(found.group(2)))


def written(tmp_path: Path) -> tuple[Path, dict[str, Any], list[dict[str, Any]]]:
    vault = folder(tmp_path / "Vault")
    took = take_all(vault, scan(vault).notes)
    root = tmp_path / "Obsidian"
    write_vault(
        root,
        Vault("v1", "Vault", {"notes": len(took.notes)}),
        [Shown(one.note, one.html, one.note.created) for one in took.notes],
    )
    write_page(root, [Vault("v1", "Vault", {"notes": 3})], "My box")
    index = taken(root, "v1/index")
    return root, index, taken(root, "v1/0")["notes"]


def test_the_index_and_the_notes(tmp_path: Path) -> None:
    root, index, notes = written(tmp_path)
    assert sorted(index["notes"]) == sorted(path[:-3] for path in NOTES) and len(notes) == len(NOTES)
    at = {name: number for number, name in enumerate(index["notes"])}
    assert index["written"][at["Projects/Boat"]] == "2020-08-21" and index["written"][at["Version 2.0"]] == "2022-02"
    assert index["aliases"][str(at["Everything"])] == ["All of it", "The lot"]
    tags = {name: numbers for name, numbers in index["tags"]}
    assert set(tags["boat"]) == {at[one] for one in ("Projects/Boat", "Trips/Lake", "Everything", "Windows")}
    assert notes[at["Everything"]]["time"] == "10:30" and notes[at["Projects/Boat"]]["headings"][1] == [2, "Costs"]
    assert taken(root, "vaults") == {"box": "My box", "vaults": [{"key": "v1", "name": "Vault", "notes": 3}]}


def test_every_link_leads_where_the_list_says(tmp_path: Path) -> None:
    _root, index, notes = written(tmp_path)
    found, back = [], []
    for at, note in enumerate(notes):
        for to, _place in note["links"] + [one[1] for _name, said in note["properties"] for one in said if isinstance(one, list)]:
            found.append((index["notes"][at], index["notes"][to] if to >= 0 else to))
        back += [(index["notes"][other], index["notes"][at]) for other, _around, _shown, *_property in note["back"]]
    wanted = [(path[:-3], UNWRITTEN if to is None else FILE if to == A_FILE else to[:-3]) for path, _written, to in LINKS]
    assert sorted(found, key=str) == sorted(wanted, key=str)
    assert sorted(back) == sorted((one, to) for one, to in wanted if isinstance(to, str) and to != one)


def test_the_place_a_link_leads_to_and_the_line_it_stands_in(tmp_path: Path) -> None:
    _root, index, notes = written(tmp_path)
    at = {name: number for number, name in enumerate(index["notes"])}
    boat = at["Projects/Boat"]
    places = [place for to, place in notes[at["Everything"]]["links"] if to == boat]
    assert places == ["", "", "h1", "h2", "b-a1b2"]
    assert [at["Trips/Lake"], "We took Projects/Boat out, with Mum and Rui Prado.", "Projects/Boat"] in notes[boat]["back"]


def test_the_numbers_in_the_text_are_those_of_its_links(tmp_path: Path) -> None:
    _root, index, notes = written(tmp_path)
    boat = notes[index["notes"].index("Projects/Boat")]
    said = re.findall(r'<a data-link="(\d+)"[^>]*>([^<]*)</a>', boat["html"])
    leads = [(words, boat["links"][int(number)]) for number, words in said]
    lake, itself = index["notes"].index("Trips/Lake"), index["notes"].index("Projects/Boat")
    assert leads == [("the lake", [lake, ""]), ("boat.jpg", [FILE, ""]), ("the lake", [lake, ""]), ("Costs", [itself, "h1"])]
    ana = index["notes"].index("People/Ana Cruz")
    assert boat["properties"] == [
        ["aliases", ["The boat"]],
        ["created", ["2020-08-21"]],
        ["owner", [["Ana Cruz", [ana, ""]]]],
        ["link", [["the lake", [lake, ""]]]],
    ]
    for note in notes:
        numbers = [int(one) for one in re.findall(r'data-link="(\d+)"', note["html"])]
        assert sorted(numbers) == list(range(len(note["links"])))


def test_paths_are_in_the_order_people_read() -> None:
    paths = ["b/Note 10.md", "b/Note 9.md", "B/Note 09b.md", "a.md", "c.md", "a/z.md", "10.md", "2.md"]
    assert sorted(paths, key=order) == ["2.md", "10.md", "a/z.md", "a.md", "b/Note 9.md", "B/Note 09b.md", "b/Note 10.md", "c.md"]


def test_only_what_changed_is_written_and_what_is_left_over_goes(tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.setattr(reader, "PIECE", 1000)
    vault = large(tmp_path / "Vault", 40)
    root, about = tmp_path / "Obsidian", Vault("v1", "Vault", {})
    shown = [
        Shown(one.note, one.html, changed=datetime(2020, 1, 2, tzinfo=timezone.utc))
        for one in take(str(vault), scan(vault).notes, False).notes
    ]
    assert write_vault(root, about, shown) == 41
    assert write_vault(root, about, shown) == 0
    marks = {taken(root, f"v1/{name}")["mark"] for name in ("index", 0, 7)}
    assert len(marks) == 1
    write_vault(root, about, shown[:6])
    assert sorted(one.name for one in (root / ".reader/data/v1").iterdir()) == [
        "0.js",
        "1.js",
        "2.js",
        "3.js",
        "4.js",
        "5.js",
        "drawn.txt",
        "index.js",
    ]
    assert taken(root, "v1/0")["mark"] not in marks
    assert reader.whole(root, "v1") and not reader.whole(root, "v2")
    (root / ".reader/data/v1/3.js").unlink()
    assert not reader.whole(root, "v1")
    write_page(root, [Vault("v2", "Other", {})])
    assert sorted(one.name for one in (root / ".reader/data").iterdir()) == ["people.js", "vaults.js"]


def test_several_processes_take_notes_as_one_does(tmp_path: Path) -> None:
    vault = large(tmp_path / "Vault", 1100)
    paths, heard = scan(vault).notes, []
    many = take_all(vault, [*paths, "Gone.md"], workers=2, progress=heard.append)
    one = take(str(vault), paths, False)
    assert many.notes == one.notes and many.unreadable == [("Gone.md", "No such file or directory")]
    assert heard[-1] == 1101 and heard == sorted(heard)


def test_nothing_in_the_data_can_end_the_script(tmp_path: Path) -> None:
    text = '---\n__proto__: {"a": 1}\nx: </script>\n---\n\u2028 \\ " </script> \ud7ff'
    (tmp_path / "Vault").mkdir()
    (tmp_path / "Vault" / "A.md").write_text(text, "utf-8")
    [one] = take(str(tmp_path / "Vault"), ["A.md"], False).notes
    write_vault(tmp_path, Vault("v1", "V", {}), [Shown(one.note, one.html, read("2020"))])
    [note] = taken(tmp_path, "v1/0")["notes"]
    assert note["properties"] == [["__proto__", ['{"a":1}']], ["x", ["</script>"]]]
    assert "\\" in note["html"] and set(OTHERS) and taken(tmp_path, "v1/index")["written"] == ["2020"]


def test_formulas_and_diagrams_are_drawn_by_what_is_shipped_with_its_licence(tmp_path: Path) -> None:
    write_page(tmp_path / "Obsidian", [])
    app = tmp_path / "Obsidian/.reader/app"
    for name in (
        "katex/katex.min.js",
        "katex/katex.min.css",
        "katex/LICENSE",
        "mermaid/mermaid.min.js",
        "mermaid/LICENSE",
        "mermaid/THIRD_PARTY_NOTICES",
    ):
        assert (app / name).stat().st_size > 500, name
    fonts = {name.split("/")[-1] for name in re.findall(r"url\(([^)]+)\)", (app / "katex/katex.min.css").read_text())}
    assert fonts == {one.name for one in (app / "katex/fonts").iterdir()} and len(fonts) == 20
    (app / "old").mkdir()
    (app / "old/left.js").write_text("x")
    assert write_page(tmp_path / "Obsidian", []) == 0 and not (app / "old/left.js").exists()
    said = (Path(__file__).parents[1] / "NOTICE").read_text()
    for name, version, file in (("KaTeX", "0.19.5", "katex/katex.min.js"), ("Mermaid", "13.0.0", "mermaid/mermaid.min.js")):
        assert f"{name} {version}" in said and f'"{version}"' in (app / file).read_text("utf-8")


def test_the_days_of_the_daily_notes_by_what_the_vault_calls_them(tmp_path: Path) -> None:
    names = ("Journal/2020-08-21.md", "Journal/2020-08-23 Dinner.md", "Log/Fri 5 Feb 2021.md", "Log/2021/02/06.md", "Boat.md")
    notes = [Shown(reading.read(b"x", name), "<p>x</p>") for name in names]
    write_vault(tmp_path, Vault("v1", "One", {}), notes)
    index = taken(tmp_path, "v1/index")
    assert [(index["notes"][at], day) for at, day in index["daily"]] == [("Journal/2020-08-21", "2020-08-21")]
    write_vault(tmp_path, Vault("v1", "One", {}, "YYYY/MM/DD"), notes)
    index = taken(tmp_path, "v1/index")
    assert [(index["notes"][at], day) for at, day in index["daily"]] == [
        ("Journal/2020-08-21", "2020-08-21"),
        ("Log/2021/02/06", "2021-02-06"),
    ]
