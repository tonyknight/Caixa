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
