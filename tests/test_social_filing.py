"""Filing pictures and videos (Social, ticket 20261210-05, R3, D6–D8)."""

from __future__ import annotations

from datetime import timedelta, timezone
from pathlib import Path

import pytest

from caixa.social import facebook, filing, instagram
from caixa.social.model import Album, Export
from social_family import JOAO_ALBUM, SocialFamily

EAST = timezone(timedelta(hours=-5))  # the fixture family's home (US Eastern, standard time)


@pytest.fixture(scope="module")
def fb(social_family: SocialFamily) -> Export:
    return facebook.read(facebook.find_roots(social_family.facebook))


@pytest.fixture(scope="module")
def ig(social_family: SocialFamily) -> Export:
    return instagram.read(instagram.find_roots(social_family.instagram))


# --- T01: where each picture goes, and its name ------------------------------------------------------


def test_the_platforms_folders() -> None:
    assert filing.platform_folder("facebook") == "Social/Facebook"
    assert filing.platform_folder("instagram") == "Social/Instagram"


def test_albums_are_named_as_the_platform_shows_them(fb: Export, ig: Export) -> None:
    folders = filing.album_folders(fb)
    by_name = {a.name: folders[a.source_id] for a in fb.albums if a.name != "Summer"}
    assert by_name["Mobile uploads"] == "Social/Facebook/Photos/Mobile uploads"
    assert by_name[JOAO_ALBUM] == f"Social/Facebook/Photos/{JOAO_ALBUM}"
    assert by_name["Timeline"] == "Social/Facebook/Photos/Timeline"
    summers = sorted(folders[a.source_id] for a in fb.albums if a.name == "Summer")
    assert summers == ["Social/Facebook/Photos/Summer (2017)", "Social/Facebook/Photos/Summer (2019)"]
    assert sorted(filing.album_folders(ig).values()) == [
        "Social/Instagram/Photos/Archived", "Social/Instagram/Photos/Posts",
        "Social/Instagram/Photos/Profile pictures", "Social/Instagram/Photos/Stories"]  # fmt: skip


def test_a_folder_already_given_is_kept(fb: Export) -> None:
    mobile = next(a for a in fb.albums if a.name == "Mobile uploads")
    folders = filing.album_folders(fb, known={mobile.source_id: "Social/Facebook/Photos/Phone"})
    assert folders[mobile.source_id] == "Social/Facebook/Photos/Phone"


def test_an_unsafe_album_name_is_made_safe() -> None:
    export = Export(platform="facebook", roots=[Path("/x")])
    export.albums = [Album(platform="facebook", source_id="a_1", name='Trip: Lisboa/Porto?', kind="album"),
                     Album(platform="facebook", source_id="b_2", name="...", kind="album")]  # fmt: skip
    folders = filing.album_folders(export)
    assert folders["a_1"] == "Social/Facebook/Photos/Trip- Lisboa-Porto"
    assert folders["b_2"] == "Social/Facebook/Photos/Album"


def test_a_name_is_the_local_date_and_time() -> None:
    moment = filing.local(1467682200, EAST)  # 2016-07-05 01:30 UTC
    assert moment.strftime("%Y-%m-%d %H:%M") == "2016-07-04 20:30"
    assert filing.stem(moment) == "(2016-07-04) 20-30-00"
    assert filing.offset(moment) == "-05:00"


# --- T02: filing ---------------------------------------------------------------------------------------

import json  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402

NAME = re.compile(r"\(\d{4}-\d\d-\d\d\) \d\d-\d\d-\d\d(?: \d+)?\.(?:jpg|gif|avif|mp4)")
needs_exiftool = pytest.mark.skipif(not shutil.which("exiftool"), reason="exiftool is not installed")


@pytest.fixture(scope="module")
def filed(fb: Export, tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, filing.Filing]:
    root = tmp_path_factory.mktemp("box")
    return root, filing.file_export(root, fb, workers=3, zone=EAST)


def _tags(path: Path) -> dict[str, object]:
    out = subprocess.run(["exiftool", "-j", "-n", "-a", "-G1", str(path)], capture_output=True, text=True)
    return json.loads(out.stdout)[0]


def _value(tags: dict[str, object], name: str) -> object:
    return next((v for k, v in tags.items() if k.split(":")[-1] == name), None)


def _files(root: Path, under: str = "Social") -> set[str]:
    return {p.relative_to(root).as_posix() for p in (root / under).rglob("*") if p.is_file()}


def test_each_picture_and_video_is_filed_once(filed: tuple[Path, filing.Filing], fb: Export,
                                              social_family: SocialFamily) -> None:  # fmt: skip
    root, result = filed
    held = social_family.expected["facebook"]
    assert set(result.filed) == set(fb.media)
    paths = {f.path for f in result.filed.values()}
    assert len(paths) == held.pictures + held.videos == len(_files(root))
    for item in result.filed.values():
        assert (root / item.path).is_file() and NAME.fullmatch(Path(item.path).name), item.path
        if item.kind == "video":
            assert item.path.startswith("Social/Facebook/Videos/")
        else:
            assert item.path.startswith("Social/Facebook/Photos/")


def test_names_folders_and_conversions(filed: tuple[Path, filing.Filing]) -> None:
    root, result = filed
    july = result.filed["10154220749953083"]
    assert july.path == "Social/Facebook/Photos/Mobile uploads/(2016-07-04) 21-30-00.jpg"
    party = {result.filed[k].path for k in ("10166147566838083", "10166147566838084", "10166147566838085")}
    assert party == {f"Social/Facebook/Photos/{JOAO_ALBUM}/(2018-03-12) 19-05-00{n}.jpg" for n in ("", " 2", " 3")}
    assert result.filed["10166147566838083"].path.endswith("19-05-00.jpg")  # the post's order, every time
    from PIL import Image

    for key in ("10166147566838084", "10166147566838085", "10167000000000001"):  # HEIC, PNG, WebP
        with Image.open(root / result.filed[key].path) as picture:
            assert picture.format == "JPEG"
    assert result.filed["10167000000000001"].path.startswith("Social/Facebook/Photos/Timeline/")
    assert result.filed["10168000000000001"].path.endswith(".avif")  # kept as it is
    assert result.filed["10169000000000001"].path.endswith(".gif")
    assert result.filed["10154001112099"].path.startswith("Social/Facebook/Photos/Summer (2017)/")
    alone = result.filed["10154220749953999"]  # in its album, in no post: its own creation time
    assert alone.path == "Social/Facebook/Photos/Mobile uploads/(2017-01-15) 11-00-00.jpg"
    assert july.width == 64 and july.height == 48 and july.offset_minutes == -300


@needs_exiftool
def test_the_post_date_and_place_are_inside(filed: tuple[Path, filing.Filing]) -> None:
    root, result = filed
    july = _tags(root / result.filed["10154220749953083"].path)
    assert _value(july, "DateTimeOriginal") == "2016:07:04 21:30:00"  # the post's, not the taken time
    assert _value(july, "OffsetTimeOriginal") == "-05:00"
    assert july["Composite:GPSLatitude"] == pytest.approx(44.2795, abs=1e-4)  # (signed: N and W)
    assert july["Composite:GPSLongitude"] == pytest.approx(-73.9799, abs=1e-4)
    cafe = _tags(root / result.filed["10167000000000001"].path)  # no position of its own: its post's place
    assert cafe["Composite:GPSLatitude"] == pytest.approx(38.7139, abs=1e-4)
    assert cafe["Composite:GPSLongitude"] == pytest.approx(-9.1394, abs=1e-4)
    for key in ("10168000000000001", "10169000000000001", "10166147566838084"):  # AVIF, GIF, HEIC
        assert _value(_tags(root / result.filed[key].path), "DateTimeOriginal"), key
    video = subprocess.run(["exiftool", "-s3", "-api", "QuickTimeUTC", "-CreateDate",
                            str(root / result.filed["10175000000000001"].path)],
                           capture_output=True, text=True, env={"TZ": "UTC", "PATH": "/usr/bin:/bin"}).stdout  # fmt: skip
    if result.filed["10175000000000001"].width:  # (a real MP4: ffmpeg made it)
        assert video.startswith("2021:12:25 03:00:00")  # 22:00 on Christmas Eve in the East, as UTC


def test_no_ip_address_in_any_file(filed: tuple[Path, filing.Filing]) -> None:
    root, _ = filed
    for path in (root / "Social").rglob("*"):
        if path.is_file():
            assert b"192.0.2." not in path.read_bytes(), path


def test_thumbnails_are_kept_out_of_sight(filed: tuple[Path, filing.Filing]) -> None:
    root, result = filed
    from PIL import Image

    pictures = [f for f in result.filed.values() if f.kind == "photo"]
    for item in pictures:
        assert item.thumbnail and item.thumbnail.startswith(".data/social/facebook/")
        with Image.open(root / item.thumbnail) as thumb:
            assert thumb.format == "JPEG" and max(thumb.size) <= 480
    if shutil.which("ffmpeg"):
        assert all(f.thumbnail for f in result.filed.values() if f.kind == "video")


def test_the_export_is_not_changed(social_family: SocialFamily, fb: Export, tmp_path: Path) -> None:
    before = {p: p.stat().st_mtime_ns for p in social_family.facebook.rglob("*") if p.is_file()}
    filing.file_export(tmp_path, fb, zone=EAST)
    assert {p: p.stat().st_mtime_ns for p in social_family.facebook.rglob("*") if p.is_file()} == before


def test_filing_again_changes_nothing(fb: Export, tmp_path: Path) -> None:
    first = filing.file_export(tmp_path, fb, workers=2, zone=EAST)
    files = {p: p.stat().st_mtime_ns for p in tmp_path.rglob("*") if p.is_file() and ".caixa" not in p.parts}
    known = {f.sha256: f.path for f in first.filed.values()}
    again = filing.file_export(tmp_path, fb, workers=2, zone=EAST, known=known, folders=first.folders)
    assert {k: f.path for k, f in again.filed.items()} == {k: f.path for k, f in first.filed.items()}
    assert all(f.reused for f in again.filed.values())
    after = {p: p.stat().st_mtime_ns for p in tmp_path.rglob("*") if p.is_file() and ".caixa" not in p.parts}
    assert after == files
    assert not list((tmp_path / ".caixa" / "work" / "social").rglob("*.*"))  # nothing left staged


def test_one_or_several_workers_file_the_same(fb: Export, tmp_path: Path) -> None:
    one = filing.file_export(tmp_path / "one", fb, workers=1, zone=EAST)
    four = filing.file_export(tmp_path / "four", fb, workers=4, zone=EAST)
    assert {k: f.path for k, f in one.filed.items()} == {k: f.path for k, f in four.filed.items()}


def test_without_exiftool_the_pictures_are_filed_and_the_gap_said(
    fb: Export, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(filing, "_exiftool", lambda: None)
    result = filing.file_export(tmp_path, fb, zone=EAST)
    assert set(result.filed) == set(fb.media)
    assert result.gaps["metadata"] >= 3  # the AVIF, the GIF and the videos need exiftool
    from PIL import Image

    with Image.open(tmp_path / result.filed["10154220749953083"].path) as july:  # a JPEG: Pillow did it
        assert july.getexif().get_ifd(0x8769).get(0x9003) == "2016:07:04 21:30:00"


def test_instagram_is_filed_in_its_own_albums(ig: Export, tmp_path: Path, social_family: SocialFamily) -> None:
    result = filing.file_export(tmp_path, ig, zone=EAST)
    held = social_family.expected["instagram"]
    folders = {str(Path(f.path).parent) for f in result.filed.values()}
    assert folders == {"Social/Instagram/Photos/Posts", "Social/Instagram/Photos/Stories",
                       "Social/Instagram/Photos/Archived", "Social/Instagram/Photos/Profile pictures",
                       "Social/Instagram/Videos"}  # fmt: skip
    assert len({f.path for f in result.filed.values()}) == held.pictures + held.videos
