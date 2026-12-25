"""The settings file: every key read and written back, and readable by a person."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from qfoto import config
from qfoto.config import Config
from qfoto.errors import QfotoError


def test_a_new_file_holds_every_key_and_explains_them(tmp_path: Path) -> None:
    path = tmp_path / "library.yaml"
    settings = config.new(time_zone="Europe/Lisbon")
    config.write(path, settings)
    text = path.read_text("utf-8")
    raw = yaml.safe_load(text)
    assert set(raw) >= {
        "config_version", "library_id", "app", "photo_folder", "video_folder", "naming", "tree_style",
        "month_language", "photo_types", "convert_types", "video_types", "handling", "duplicates",
        "time_zone_policy", "time_zone", "file_undated", "street_maps",
    }  # fmt: skip
    assert (
        raw["time_zone"] == "Europe/Lisbon"
        and raw["handling"] == "copy"
        and raw["config_version"] == 3
    )
    assert text.count("#") > 10
    assert config.read(path) == settings


def test_changed_and_unknown_keys_come_back(tmp_path: Path) -> None:
    path = tmp_path / "library.yaml"
    settings = config.new(
        time_zone="UTC", naming="original", month_language="pt", file_undated=False
    )
    settings.overrides = {"video": {"naming": "date", "handling": "copy"}}
    settings.other = {"from_another_program": {"a": [1, 2]}, "note": 'São João: "quoted"'}
    config.write(path, settings)
    again = config.read(path)
    assert again == settings
    config.write(path, again)
    assert config.read(path) == settings


def test_missing_keys_take_the_defaults(tmp_path: Path) -> None:
    path = tmp_path / "library.yaml"
    path.write_text("library_id: x\nnaming: original\n", "utf-8")
    settings = config.read(path)
    assert (settings.library_id, settings.naming, settings.handling) == ("x", "original", "copy")


@pytest.mark.parametrize(
    "text, says",
    [
        ("naming: sideways", "naming"),
        ("photo_types: jpg", "photo_types"),
        ("time_zone: Mars/Base", "time_zone"),
        ("month_language: xx", "month_language"),
        ("file_undated: perhaps", "file_undated"),
        ("street_maps: perhaps", "street_maps"),
        ("photo_folder: ../elsewhere", "photo_folder"),
        ("- a list", "library.yaml"),
        ("naming: [", "library.yaml"),
    ],
)
def test_a_wrong_setting_is_named(tmp_path: Path, text: str, says: str) -> None:
    path = tmp_path / "library.yaml"
    path.write_text(text + "\n", "utf-8")
    with pytest.raises(QfotoError, match=says):
        config.read(path)


def test_the_computers_zone_is_a_name(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TZ", "America/New_York")
    assert config.computer_time_zone() == "America/New_York"
    monkeypatch.setenv("TZ", "nonsense")
    assert isinstance(config.computer_time_zone(), str)


def test_videos_can_have_their_own_rules() -> None:
    settings = config.new(time_zone="UTC")
    assert settings.for_kind("video") == ("date", "copy")
    settings.overrides = {"video": {"naming": "original"}}
    assert settings.for_kind("video") == ("original", "copy")
    assert settings.for_kind("photo") == ("date", "copy")
    assert isinstance(settings, Config)
