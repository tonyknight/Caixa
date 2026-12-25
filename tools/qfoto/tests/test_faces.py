"""Pictures of the faces the photos name, in the folders of their nested tags."""

from __future__ import annotations

import json
import shutil
from io import BytesIO
from pathlib import Path
from typing import Any, Iterator

import pytest
from photo_family import DARK, FACE, RED, SIZE, SKIN, Family

from PIL import Image

from qfoto import faces, intake, scan
from qfoto.exiftool import Exiftool
from qfoto.library import Library
from qfoto.regions import Region

ANA = "People/Family/Ana Silva"


@pytest.fixture
def library(tmp_path: Path) -> Iterator[Library]:
    with Library.create(tmp_path / "library", time_zone="UTC") as opened:
        yield opened


def listed(library: Library) -> dict[str, list[dict[str, Any]]]:
    said: dict[str, list[dict[str, Any]]] = json.loads(
        (library.faces / faces.LIST).read_text("utf-8")
    )
    return said


def there(library: Library) -> list[str]:
    """The pictures there are, by their path."""
    return sorted(p.relative_to(library.faces).as_posix() for p in library.faces.rglob("*.jpg"))


def marked(
    family: Family, to: Path, *people: str, tags: tuple[str, ...] = (), at: float = 0.3
) -> Path:
    """A photo with a face for each of these people, side by side, and these nested tags."""
    to.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(family["Tags/digikam.jpg"], to)
    regions = ",".join(
        f"{{Area={{X={at + 0.2 * n:.2f},Y=0.4,W=0.1,H=0.1,Unit=normalized}},Name={name},Type=Face}}"
        for n, name in enumerate(people)
    )
    say(
        to,
        f"-RegionInfo={{AppliedToDimensions={{W=640,H=480,Unit=pixel}},RegionList=[{regions}]}}",
        "-TagsList=",
        *(f"-HierarchicalSubject={tag}" for tag in tags),
        f"-Caption-Abstract={to.stem}",
    )
    return to


def say(path: Path, *what: str) -> None:
    with Exiftool() as tool:
        tool.write(["-overwrite_original", *what, str(path)])


def is_skin(pixel: object) -> bool:
    assert isinstance(pixel, tuple)
    return all(abs(a - b) < 30 for a, b in zip(pixel, SKIN))


def test_a_face_at_every_orientation_and_from_a_converted_photo(
    library: Library, family: Family
) -> None:
    names = [f"Faces/face {n}.jpg" for n in range(1, 9)] + ["Faces/turned.tif"]
    for name in names:
        assert intake.take_in(library, family[name]).of("transferred"), name
    assert faces.refresh(library) == 0  # each import has cut its own
    pictures = listed(library)["Ana Silva"]
    assert len(pictures) == 9 and list(listed(library)) == ["Ana Silva"]
    size = [1.2 * FACE[2] * SIZE[0], 1.2 * FACE[3] * SIZE[1]]
    for one in pictures:
        with Image.open(library.faces / one["file"]) as image:
            assert list(image.size) == pytest.approx(size, abs=2)
            assert is_skin(image.getpixel((image.width // 2, image.height // 2))), one
            assert not is_skin(image.getpixel((3, 3))), one
            for x, y, colour in ((0.367, 0.389, DARK), (0.633, 0.389, DARK), (0.5, 0.639, RED)):
                pixel = image.getpixel((round(x * image.width), round(y * image.height)))
                assert isinstance(pixel, tuple)  # both eyes, and the mouth below them
                assert all(abs(a - b) < 60 for a, b in zip(pixel, colour)), (one, x, y, pixel)
        with Exiftool() as tool:
            said = tool.read([library.faces / one["file"]])[0]
            assert {tag.split(":")[0] for tag in said} <= {"File", "Composite"}
    # Each is in the folders of the tag, and named as its photo is in the library.
    photos = dict(library.database.execute("SELECT substr(original_sha256, 1, 16), file_name FROM cx_photo"))  # fmt: skip
    assert {one["photo"]: one["file"] for one in pictures} == {
        mark: f"{ANA}/{Path(name).stem}.jpg" for mark, name in photos.items()
    }
    assert there(library) == sorted(one["file"] for one in pictures)


def test_only_a_nested_tag_that_ends_in_the_name_says_where(
    library: Library, family: Family, tmp_path: Path
) -> None:
    source = tmp_path / "in"
    marked(family, source / "a.jpg", "Rosa", "Tomás", tags=("People|Friends|Rosa", "Rosa", "Places|Tomás|Home"))  # fmt: skip
    marked(family, source / "b.jpg", "Rosa")  # as named elsewhere, but not in this photo
    marked(family, source / "c.jpg", "ROSA", "Rosa", tags=("People|Friends|Rosa",))
    intake.take_in(library, source)
    names = dict(library.database.execute("SELECT cx_caption, file_name FROM cx_photo"))
    a, c = Path(names["a"]).stem, Path(names["c"]).stem
    folder = "People/Friends/Rosa"
    assert there(library) == sorted(f"{folder}/{one}.jpg" for one in (a, c, f"{c} 2"))
    assert {name: len(some) for name, some in listed(library).items()} == {"Rosa": 2, "ROSA": 1}


def test_every_face_is_there_the_largest_first(
    library: Library, family: Family, tmp_path: Path
) -> None:
    source = tmp_path / "in"
    for n in range(14):
        path = marked(family, source / f"{n:02}.jpg", tags=("People|Rosa",))
        size = 0.05 + 0.01 * n
        say(path, f"-RegionInfo={{RegionList=[{{Area={{X=0.3,Y=0.4,W={size:.2f},H={size:.2f},Unit=normalized}},Name=Rosa,Type=Face}},{{Area={{X=0.5,Y=0.5,W=0.1,H=0.1,Unit=normalized}},Type=Face}}]}}")  # fmt: skip
    intake.take_in(library, source)
    assert list(listed(library)) == ["Rosa"]  # nobody is guessed for the other faces
    sizes = [one["pixels"] for one in listed(library)["Rosa"]]
    assert sizes == sorted(sizes, reverse=True) and len(sizes) == len(there(library)) == 14


def test_the_pictures_follow_the_photos(library: Library, family: Family, tmp_path: Path) -> None:
    source = tmp_path / "in"
    marked(family, source / "a.jpg", "Rosa", tags=("People|Friends|Rosa",))
    intake.take_in(library, source)
    [path] = library.root.glob("2*/*/*.jpg")
    [first] = there(library)
    say(path, "-HierarchicalSubject=People|Family|Rosa")  # another tag
    scan.scan(library)
    [second] = there(library)
    assert second == first.replace("Friends", "Family")
    assert not (library.faces / "People/Friends").exists()  # nor is an empty folder left
    path = path.rename(path.with_name("Rosa at the sea.jpg"))  # another name
    scan.scan(library)
    assert there(library) == ["People/Family/Rosa/Rosa at the sea.jpg"]
    before = (library.faces / there(library)[0]).read_bytes()
    say(path, "-RegionInfo={RegionList=[{Area={X=0.6,Y=0.6,W=0.2,H=0.2,Unit=normalized},Name=Rosa,Type=Face}]}")  # fmt: skip
    scan.scan(library)  # another place in the photo
    assert (library.faces / there(library)[0]).read_bytes() != before
    say(path, "-RegionInfo=")
    scan.scan(library)
    assert there(library) == [] and listed(library) == {}


def test_what_is_gone_is_cut_again_and_what_is_not_listed_goes(
    library: Library, family: Family
) -> None:
    intake.take_in(library, family["Faces/face 6.jpg"])
    assert faces.refresh(library) == 0
    [picture] = library.faces.rglob("*.jpg")
    before = picture.read_bytes()
    shutil.rmtree(library.faces)
    assert faces.refresh(library) == 1 and picture.read_bytes() == before
    (library.faces / "0123456789abcdef-1-2-3-4.jpg").write_bytes(b"x")  # as they were called once
    (library.faces / "People/Nobody").mkdir()
    faces.refresh(library)
    assert list(library.faces.rglob("*.jpg")) == [picture]
    assert not (library.faces / "People/Nobody").exists()
    (library.faces / faces.LIST).write_text('{"Ana Silva": [{"file": "0-1.jpg"}]}')  # an older list
    assert faces.refresh(library) == 1
    with library.database:
        library.database.execute("UPDATE cx_photo SET trashed_at = '2026-01-01T00:00:00Z'")
    faces.refresh(library)
    assert listed(library) == {} and there(library) == []
    assert [one.name for one in library.faces.iterdir()] == [faces.LIST]


def test_one_place_for_a_tag_written_in_two_ways(
    library: Library, family: Family, tmp_path: Path
) -> None:
    """Where the disk does not tell capitals apart, two spellings are one folder: here they are too."""
    source = tmp_path / "in"
    marked(family, source / "a.jpg", "Rosa", tags=("People|Rosa",))
    marked(family, source / "b.jpg", "Rosa", tags=("people|rosa",))
    intake.take_in(library, source)
    assert {one.rsplit("/", 1)[0] for one in there(library)} == {"People/Rosa"}
    assert len(there(library)) == 2


def test_a_tag_never_leads_out_of_the_folder(
    library: Library, family: Family, tmp_path: Path
) -> None:
    marked(family, tmp_path / "in/a.jpg", "Rosa", tags=("..|..|a/b:c|.hidden|Rosa",))
    intake.take_in(library, tmp_path / "in")
    [one] = there(library)
    assert one.startswith("_/_/a-b-c/_hidden/Rosa/")


def test_a_photo_that_is_gone_or_broken_stops_nothing(library: Library, family: Family) -> None:
    for name in ("Faces/face 1.jpg", "Faces/face 2.jpg"):
        intake.take_in(library, family[name])
    (first,) = library.database.execute(
        "SELECT file_path FROM cx_photo ORDER BY photo_id"
    ).fetchone()
    (library.root / first).write_bytes(b"\xff\xd8\xffnothing")
    shutil.rmtree(library.faces)
    assert faces.refresh(library) == 1 and len(listed(library)["Ana Silva"]) == 1


def test_it_says_how_far_it_is_and_can_be_stopped(library: Library, family: Family) -> None:
    intake.take_in(library, family.folder / "Faces")
    shutil.rmtree(library.faces)
    said: list[tuple[int, int]] = []
    assert faces.refresh(library, progress=lambda done, total, name: said.append((done, total))) == 9  # fmt: skip
    assert said == [(n, 9) for n in range(1, 10)]
    shutil.rmtree(library.faces)
    faces.refresh(library, cancelled=lambda: True)
    assert len(there(library)) == len(listed(library).get("Ana Silva", [])) < 9
    faces.refresh(library)
    assert len(there(library)) == 9


def test_a_library_without_faces_has_no_folder_of_them(library: Library, family: Family) -> None:
    intake.take_in(library, family["Saved/drawing.webp"])
    assert faces.refresh(library) == 0 and not library.faces.exists()


def test_a_fifth_larger_as_far_as_the_photo_goes() -> None:
    image = Image.new("RGB", (400, 300), "white")
    image.paste((255, 0, 0), (100, 100, 200, 150))

    def size(*place: float) -> tuple[int, int]:
        with Image.open(BytesIO(faces.cut(image, None, Region(*place)))) as face:
            return face.size

    assert size(0.25, 1 / 3, 0.25, 1 / 6) == (120, 60)  # a tenth on every side
    assert size(0, 0, 0.25, 1 / 6) == (110, 55)
    assert size(0, 0, 1, 1) == (400, 300)
    large = Image.new("RGB", (4000, 3000))
    with Image.open(BytesIO(faces.cut(large, None, Region(0.1, 0.1, 0.5, 0.5)))) as face:
        assert face.size == (512, 384)
