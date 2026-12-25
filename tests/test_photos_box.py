"""`Photos/` in a box: where it is, and what the box's README says of it (Phase1-QfotoIntegration, D1, R1)."""

from __future__ import annotations

from pathlib import Path

from caixa import photos
from caixa.box import README, Box

THE_FOLDER = "- `Photos/`"


def test_a_new_box_says_what_the_photos_folder_is(tmp_path: Path) -> None:
    box = Box.create(tmp_path / "box", "Our Family")
    said = (box.root / "README.md").read_text(encoding="utf-8")
    assert said.count(THE_FOLDER) == 1 and "Photos/index.html" in said
    assert photos.root(box) == box.root / "Photos"
    assert not photos.there(box) and not photos.root(box).exists()  # made by the first import


def test_a_box_from_before_is_told_of_it_once(tmp_path: Path) -> None:
    box = Box.create(tmp_path / "box", "Our Family")
    readme = box.root / "README.md"
    now = readme.read_text(encoding="utf-8")
    before = now.replace(photos.README, "")
    assert before != now
    readme.write_text(before, encoding="utf-8")
    photos.tell_readme(box)
    photos.tell_readme(box)
    assert readme.read_text(encoding="utf-8") == now


def test_a_readme_someone_wrote_is_left_alone(tmp_path: Path) -> None:
    box = Box.create(tmp_path / "box", "Our Family")
    readme = box.root / "README.md"
    for mine in ("My own words.\n", README.format(name="Our Family").replace("- `index.html` is where", "- the index")
                 .replace(photos.README, "")):  # fmt: skip
        readme.write_text(mine, encoding="utf-8")
        photos.tell_readme(box)
        assert readme.read_text(encoding="utf-8") == mine
    readme.unlink()
    photos.tell_readme(box)
    assert not readme.exists()
