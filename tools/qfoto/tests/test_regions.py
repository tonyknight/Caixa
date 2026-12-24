"""Regions, and how they turn with their picture."""

from __future__ import annotations

import pytest
from photo_family import FACE, SIZE, region, stored_place

from qfoto import regions
from qfoto.regions import Region, upright

UPRIGHT = (FACE[0] - FACE[2] / 2, FACE[1] - FACE[3] / 2, FACE[2], FACE[3])


def place(one: Region) -> list[float]:
    return [round(v, 3) for v in (one.left, one.top, one.width, one.height)]


@pytest.mark.parametrize("orientation", range(1, 9))
def test_a_face_is_in_its_place_at_every_orientation(orientation: int) -> None:
    stored = (SIZE[1], SIZE[0]) if orientation >= 5 else SIZE
    info = region(orientation, stored)
    [read], wrong = regions.read_mwg(info)
    assert not wrong and read.name == "Ana Silva" and read.applied == stored
    turned = upright(read, orientation, stored)
    assert place(turned) == pytest.approx(UPRIGHT, abs=0.002)
    assert turned.applied == SIZE
    # The same through what the file says, everything else kept.
    said = regions.turned_mwg(info, orientation, stored)
    [again], _ = regions.read_mwg(said)
    assert place(again) == pytest.approx(UPRIGHT, abs=0.002)
    assert said["RegionList"][0]["Type"] == "Face"
    x, y, w, h = stored_place(orientation)
    microsoft = {
        "Regions": [
            {"Rectangle": f"{x - w / 2}, {y - h / 2}, {w}, {h}", "PersonDisplayName": "Ana"}
        ]
    }
    [other], _ = regions.read_microsoft(regions.turned_microsoft(microsoft, orientation, stored))
    assert place(other) == pytest.approx(UPRIGHT, abs=0.002) and other.name == "Ana"


def test_a_region_written_for_the_upright_picture_is_left_as_it_is() -> None:
    one = Region(0.1, 0.2, 0.3, 0.2, applied=(3024, 4032))
    assert upright(one, 6, stored=(4032, 3024)) is one
    assert upright(one, 6, stored=(3024, 4032)) != one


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
