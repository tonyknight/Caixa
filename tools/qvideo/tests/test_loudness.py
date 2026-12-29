"""How loud each video is: measured once, in entertainment only."""

from __future__ import annotations

from pathlib import Path

from inside_vaults import read
from video_family import Family

from qvideo import importer, loudness
from qvideo.vault import Vault


def test_entertainment_is_measured_once(tmp_path: Path, family: Family) -> None:
    with Vault.create(tmp_path / "v", "entertainment") as vault:
        importer.take_in(vault, family.music)
        report = loudness.keep(vault, workers=2)
        assert report.done == 14 and not report.stopped and not loudness.waiting(vault)
        for loud, peak in vault.database.execute("SELECT loudness_lufs, loudest_peak_dbfs FROM cx_video"):  # fmt: skip
            assert -35 < loud < -10 and -30 < peak <= 0.5
        assert loudness.keep(vault).done == 0
        videos = read(vault, "videos/0")
        assert all(-350 < loud < -100 for loud in videos["loud"])  # tenths


def test_home_videos_are_played_as_they_are(tmp_path: Path, family: Family) -> None:
    with Vault.create(tmp_path / "v") as vault:
        importer.take_in(vault, family.home / "2004")
        assert not loudness.waiting(vault) and loudness.keep(vault).done == 0
        assert vault.database.execute("SELECT count(loudness_lufs) FROM cx_video").fetchone() == (0,)  # fmt: skip


def test_silence_and_what_has_no_sound(tmp_path: Path, family: Family) -> None:
    assert loudness.listen(family.home / "phone/IMG_2001.MOV") == (None, None)
    assert loudness.listen(tmp_path / "nothing.mp4") == (None, None)
