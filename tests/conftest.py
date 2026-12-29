"""Shared setup for Caixa's tests.

Caixa's tests use the synthetic fixture family whose builders live with Chattr (see
`tests/fixtures/README.md`). This conftest makes it importable and builds a real `chattr.sqlite`
from it for the adapter tests. Treat what it returns as read-only; copy before changing it.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Iterator

import pytest

CHATTR_TESTS = Path(__file__).resolve().parents[1] / "tools" / "chattr" / "tests"
if str(CHATTR_TESTS) not in sys.path:
    sys.path.insert(0, str(CHATTR_TESTS))

from fixtures import FamilyExports, build_all, family  # noqa: E402  (needs the path above)

# Caixa's own fixtures (the PDF family) live in `tests/fixtures/`, a folder of modules on the path.
CAIXA_FIXTURES = Path(__file__).resolve().parent / "fixtures"
if str(CAIXA_FIXTURES) not in sys.path:
    sys.path.insert(0, str(CAIXA_FIXTURES))

# The made-up photos live with qfoto, whose own tests use them too.
QFOTO_TESTS = Path(__file__).resolve().parents[1] / "tools" / "qfoto" / "tests"
if str(QFOTO_TESTS) not in sys.path:
    sys.path.append(str(QFOTO_TESTS))  # (last: both tools have a `conftest`)

# So do the made-up songs and broadcasts, with qaudio.
QAUDIO_TESTS = Path(__file__).resolve().parents[1] / "tools" / "qaudio" / "tests"
if str(QAUDIO_TESTS) not in sys.path:
    sys.path.append(str(QAUDIO_TESTS))

# And the made-up videos, with qvideo.
QVIDEO_TESTS = Path(__file__).resolve().parents[1] / "tools" / "qvideo" / "tests"
if str(QVIDEO_TESTS) not in sys.path:
    sys.path.append(str(QVIDEO_TESTS))

os.environ["QFOTO_MAP_SERVER"] = "http://127.0.0.1:1"  # no test downloads real maps

import photos_and_videos as mixed_folder  # noqa: E402  (needs the path above)
from audio_family import Family as AudioFamily  # noqa: E402  (needs the path above)
from audio_family import build as build_audio_family  # noqa: E402  (needs the path above)
from pdf_family import PdfFamily, build_pdf_family  # noqa: E402  (needs the path above)
from photo_family import Family as PhotoFamily  # noqa: E402  (needs the path above)
from photo_family import build as build_photo_family  # noqa: E402  (needs the path above)
from social_family import SocialFamily, build_social_family  # noqa: E402  (needs the path above)
from video_family import Family as VideoFamily  # noqa: E402  (needs the path above)
from video_family import available as videos_can_be_made  # noqa: E402  (needs the path above)
from video_family import build as build_video_family  # noqa: E402  (needs the path above)


@pytest.fixture(autouse=True)
def _private_caixa_home(
    tmp_path_factory: pytest.TempPathFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No test reads or writes the real per-user Caixa folder (what Caixa remembers lives there),
    and a worker or `caixa` process a test starts inherits this one."""
    monkeypatch.setenv("CAIXA_HOME", str(tmp_path_factory.mktemp("caixa-home")))
    from caixa import apple_intelligence

    apple_intelligence.forget()  # (whether the Mac's model is ready is asked afresh in each test)


@pytest.fixture(scope="session")
def pdf_family(tmp_path_factory: pytest.TempPathFactory) -> PdfFamily:
    """The synthetic PDFs (see `tests/fixtures/pdf_family.py`). Read-only: copy before changing."""
    return build_pdf_family(tmp_path_factory.mktemp("pdf-family"))


@pytest.fixture(scope="session")
def social_family(tmp_path_factory: pytest.TempPathFactory) -> SocialFamily:
    """The synthetic Facebook and Instagram exports (see `tests/fixtures/social_family.py`).
    Read-only: copy before changing."""
    return build_social_family(tmp_path_factory.mktemp("social-family"))


@pytest.fixture(scope="session")
def photo_family(tmp_path_factory: pytest.TempPathFactory) -> PhotoFamily:
    """The made-up photos (`tools/qfoto/tests/photo_family.py`). Read-only: copy before changing."""
    if shutil.which("exiftool") is None:
        pytest.skip("exiftool is not installed")
    return build_photo_family(tmp_path_factory.mktemp("photo-family"))


@pytest.fixture(scope="session")
def audio_family(tmp_path_factory: pytest.TempPathFactory) -> AudioFamily:
    """The made-up songs and broadcasts (`tools/qaudio/tests/audio_family.py`). Read-only: copy before changing."""
    if shutil.which("ffmpeg") is None:
        pytest.skip("FFmpeg is not installed")
    return build_audio_family(tmp_path_factory.mktemp("audio-family"))


@pytest.fixture(scope="session")
def video_family(tmp_path_factory: pytest.TempPathFactory) -> VideoFamily:
    """The made-up music videos and home videos (`tools/qvideo/tests/video_family.py`). Read-only: copy before changing."""
    if not videos_can_be_made():
        pytest.skip("FFmpeg or exiftool is not installed")
    return build_video_family(tmp_path_factory.mktemp("video-family"))


@pytest.fixture(scope="session")
def photos_and_videos(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The made-up folder of photos and videos (`fixtures/photos_and_videos.py`). Read-only: copy before changing."""
    if not mixed_folder.available():
        pytest.skip("FFmpeg or exiftool is not installed")
    return mixed_folder.build(tmp_path_factory.mktemp("photos-and-videos") / "from the phone")


@pytest.fixture(scope="session")
def older_library(tmp_path_factory: pytest.TempPathFactory, photos_and_videos: Path) -> Path:
    """A photo library with these videos in it, and albums, from before there was a place for videos. Read-only: copy before changing."""
    return mixed_folder.library(tmp_path_factory.mktemp("older-library") / "Photos", photos_and_videos)


@pytest.fixture(autouse=True)
def _no_source_of_an_artist_is_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test asks MusicBrainz and the others about people who do not exist: for all of them they are gone."""
    import importlib
    from dataclasses import replace

    for tool in ("qaudio", "qvideo"):
        asking = importlib.import_module(f"{tool}.lookup.asking")
        gone = {name: replace(one, address="http://127.0.0.1:9/", pace=0) for name, one in asking.SOURCES.items()}
        monkeypatch.setattr(asking, "SOURCES", gone)
        monkeypatch.setattr(asking, "WAIT", 0.0)


@pytest.fixture(scope="session")
def fixture_family(tmp_path_factory: pytest.TempPathFactory) -> FamilyExports:
    return build_all(tmp_path_factory.mktemp("family"))


@dataclass
class ChattrArchive:
    root: Path  # the Chattr root
    database: Path  # chattr.sqlite
    owner: str


@pytest.fixture(scope="session")
def chattr_archive(
    tmp_path_factory: pytest.TempPathFactory, fixture_family: FamilyExports
) -> Iterator[ChattrArchive]:
    """A real Chattr archive of the fixture family (iMessage, WhatsApp, Messenger, mail, voice)."""
    from chattr import commands, preflight
    from chattr.config import Settings

    base = tmp_path_factory.mktemp("chattr-archive")
    (base / "home").mkdir()
    root = base / "Chattr"
    with pytest.MonkeyPatch.context() as patch:  # isolate HOME only while building
        patch.setenv("HOME", str(base / "home"))
        patch.delenv("CHATTR_ROOT", raising=False)
        assert preflight.run_preflight(str(root), interactive=False)
        config = root / "config.json"
        data = json.loads(config.read_text())
        owner = family.OWNER
        data["global"]["owner"] = {
            "name": owner.name,
            "identifiers": [*owner.phones, *owner.emails],
        }
        data["global"]["contacts"]["vcf_file_path"] = str(fixture_family.paths["contacts"])
        config.write_text(json.dumps(data))
        settings = Settings.load(root)
        paths = fixture_family.paths
        imessage = paths["imessage"]
        commands.convert_imessage(
            settings,
            db_path=imessage,
            attachment_root=imessage.parent / "Attachments",
            spam_mode="disabled",
            workers=1,
        )
        ios = paths["whatsapp"] / "WhatsApp Chat - Ana Costa" / "_chat.txt"
        commands.convert(settings, "whatsapp", ios)
        commands.convert(settings, "messenger", paths["messenger"])
        commands.convert(settings, "mail", paths["mbox"])
        commands.convert(settings, "googlevoice", paths["google_voice"])
    yield ChattrArchive(root, commands.central_database(settings), owner.name)


@pytest.fixture(scope="session")
def noisy_mail(tmp_path_factory: pytest.TempPathFactory) -> "NoisyMail":
    """The noisy mailbox fixture (two accounts, zips, the catalogue). Read-only: copy to change."""
    from fixtures.builders.noisy_mbox import build_noisy_mbox

    return build_noisy_mbox(tmp_path_factory.mktemp("noisy-mail"))


if TYPE_CHECKING:
    from fixtures.builders.noisy_mbox import NoisyMail


@pytest.fixture(scope="session")
def audio_vaults(audio_family: AudioFamily, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A folder with two qaudio vaults that a person has used: `Songs`, music, and `Old Time Radio`, spoken word.
    Read-only: copy before changing."""
    import json

    from qaudio import commands
    from qaudio.changes import Keeper

    folder = tmp_path_factory.mktemp("audio-vaults") / "My audio"
    commands.take_in(folder / "Songs", audio_family.music)
    commands.take_in(folder / "Old Time Radio", audio_family.radio, purpose="spoken")
    first = commands.recordings(folder / "Songs")[0].fingerprint[:16]
    when = "2026-12-01T10:00:00.000Z"
    done, _ = Keeper(folder / "Songs").do(
        json.dumps({"stars": {first: [when, 5]}, "plays": [[first, when]]}).encode()
    )
    assert done == 200
    (folder / "Songs" / "Playlists").mkdir(exist_ok=True)
    (folder / "Songs" / "Playlists" / "Evening.json").write_text(
        json.dumps({"playlist": {"title": "Evening", "track": []}}), encoding="utf-8"
    )
    commands.scan(folder / "Songs")
    return folder


@pytest.fixture(scope="session")
def video_vaults(video_family: VideoFamily, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A folder with two qvideo vaults that a person has used: `Music Videos`, entertainment, and `Home Videos`.
    Read-only: copy before changing."""
    import json

    from qvideo import commands
    from qvideo.changes import Keeper

    folder = tmp_path_factory.mktemp("video-vaults") / "My videos"
    commands.take_in(folder / "Music Videos", video_family.music, purpose="entertainment")
    commands.take_in(folder / "Home Videos", video_family.home, purpose="home")
    first = commands.videos(folder / "Home Videos")[0].fingerprint[:16]
    when = "2026-12-01T10:00:00.000Z"
    done, _ = Keeper(folder / "Home Videos").do(json.dumps({"stars": {first: [when, 5]}, "plays": [[first, when]]}).encode())
    assert done == 200
    for one in commands.vaults(folder):
        commands.prepare(one)
    return folder
