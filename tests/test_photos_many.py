"""What photos add to drawing the pages, at 50,000 photos and 500 people (Phase1-QfotoIntegration, R8):

    python -m pytest -q -s -m slow tests/test_photos_many.py

The box can be kept, to look at in a browser: `CAIXA_KEEP=<an empty folder>`.
"""

from __future__ import annotations

import json
import os
import re
import time
from collections import defaultdict
from pathlib import Path

import pytest
from PIL import Image

from caixa.service import Service

pytest.importorskip("qfoto")
import big_library  # noqa: E402

PHOTOS, PEOPLE = 50_000, 500
MORE = "Aalto Berg Castro Dietz Evans Ferrari Gupta Haas Iversen Jansen".split()


def _library(root: Path) -> None:
    """The library: everyone in photos, each marked face cut as qfoto would have."""
    from qfoto.library import Library

    big_library.build(root, PHOTOS, pictures=1)
    folder = root / ".qfoto" / "faces"
    folder.mkdir(exist_ok=True)
    Image.new("RGB", (240, 240), "#a07060").save(folder / "one.jpg")
    with Library.open(root) as library:
        run = library.database
        known = [int(r[0]) for r in run.execute("SELECT person_id FROM cx_person ORDER BY 1")]
        assert len(known) == PEOPLE
        run.executemany(  # (chance leaves the last of them out: give everyone some)
            "INSERT OR IGNORE INTO cx_photo_person VALUES (?, ?, 'face_region')",
            [(1 + (n * 97 + who * 13) % PHOTOS, person) for who, person in enumerate(known) for n in range(8)],
        )
        run.commit()
        cut: dict[str, list[dict[str, object]]] = defaultdict(list)
        for number, (name, mark) in enumerate(
            run.execute(
                "SELECT person_name, original_sha256 FROM cx_photo_person JOIN cx_person USING (person_id)"
                " JOIN cx_photo USING (photo_id) ORDER BY photo_id"
            )
        ):
            file = f"People/{name}/{number}.jpg"
            if name not in cut:
                (folder / "People" / name).mkdir(parents=True)
            os.link(folder / "one.jpg", folder / file)
            cut[name].append({"file": file, "photo": mark[:16], "pixels": 1000 - number % 900})
    (folder / "faces.json").write_text(json.dumps(cut), encoding="utf-8")


@pytest.mark.slow
def test_fifty_thousand_photos_of_five_hundred_people(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from caixa.dashboard import overview

    home = Path(os.environ.get("CAIXA_KEEP") or tmp_path)
    monkeypatch.setattr(big_library, "LAST", big_library.LAST + MORE)
    service = Service(roots=[home])
    try:
        service.box_create(str(home / "Box"), name="Our box", owner="Maria Costa")
        _library(home / "Box" / "Photos")
        took = {}

        def timed(what: str, work: object) -> None:
            started = time.monotonic()
            work()  # type: ignore[operator]
            took[what] = round(time.monotonic() - started, 1)
            print(f"{what}: {took[what]} s")

        timed("The first drawing", lambda: service._index_follows_photos(service.box, lambda step: None))
        timed("Drawing again", lambda: service._index_follows_photos(service.box, lambda step: None))
        timed("What the photos say", lambda: overview(service.box))
        index = (home / "Box" / "index.html").read_text(encoding="utf-8")
        print(f"The index: {len(index) / 1e6:.1f} MB")
        # Its first screen carries its tiles, and the rest are beside it: each with its face, which is not
        # asked for before it is seen.
        rest = "".join(p.read_text(encoding="utf-8") for p in (home / "Box" / ".data").glob("identities*"))
        faces = re.findall(r'<img src="Photos/[^>]*>', index + rest.replace('\\"', '"'))
        assert len(faces) == PEOPLE and all('loading="lazy"' in face for face in faces)
        assert len(list((home / "Box" / "People").glob("*/*.html"))) >= PEOPLE
        assert took["The first drawing"] < 30 and took["Drawing again"] < 20 and took["What the photos say"] < 6
    finally:
        service.close()
