"""Regions, as two programs write them."""

from __future__ import annotations

import pytest
from photo_family import FACE, SIZE, region

from qfoto import regions
from qfoto.regions import Region


def place(one: Region) -> list[float]:
    return [round(v, 3) for v in (one.left, one.top, one.width, one.height)]


def test_the_same_face_from_both_programs() -> None:
    x, y, w, h = FACE
    corner = [x - w / 2, y - h / 2, w, h]
    [one], wrong = regions.read_mwg(region())
    assert not wrong and one.name == "Ana Silva" and one.applied == SIZE
    assert place(one) == pytest.approx(corner, abs=0.002)
    said = {"Rectangle": ", ".join(map(str, corner)), "PersonDisplayName": "Ana"}
    [other], _ = regions.read_microsoft({"Regions": [said]})
    assert place(other) == pytest.approx(corner, abs=0.002) and other.name == "Ana"


def test_regions_that_make_no_sense_are_left_out_and_said() -> None:
    def area(**said: object) -> dict[str, object]:
        return {
            "Type": "Pet",
            "Area": {"X": 0.5, "Y": 0.5, "W": 0.2, "H": 0.2, "Unit": "normalized", **said},
        }

    info = {
        "RegionList": [
            area(),
            area(W=0),
            area(Unit="pixel"),
            area(X=None),
            {"Name": "nobody"},
            area(X=0.0),
        ]
    }
    found, wrong = regions.read_mwg(info)
    assert [place(one) for one in found] == [[0.4, 0.4, 0.2, 0.2], [0.0, 0.4, 0.1, 0.2]]
    assert found[0].kind == "pet" and len(wrong) == 3
    assert regions.read_mwg("nonsense") == ([], [])
    assert regions.read_microsoft(
        {"Regions": [{"PersonDisplayName": "Ana"}, {"Rectangle": "0, 0"}]}
    ) == ([], ["an empty region"])
