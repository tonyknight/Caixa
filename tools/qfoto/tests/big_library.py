"""A very large made-up library, for measuring speed: its database, thumbnails and originals.

    python tests/big_library.py <folder> [--photos 200000] [--pictures 40]

Every photo has a row, tags, people and a place of its own, and its own thumbnail files. The
pictures in them are drawn once for each shape and linked, so that 200,000 photos take little disk;
a browser still loads and draws each one by itself.
"""

from __future__ import annotations

import argparse
import colorsys
import hashlib
import io
import math
import os
import random
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from qfoto import index
from qfoto.library import Library
from qfoto.months import MONTHS
from qfoto.parallel import usual
from qfoto.thumbnails import LARGE, SMALL, VERSION

SHAPES = [
    (4032, 3024),
    (3024, 4032),
    (6000, 4000),
    (4000, 6000),
    (1920, 1080),
    (2048, 2048),
    (8000, 2400),
]
WEIGHTS = [45, 25, 12, 5, 6, 4, 3]
FIRST = "Ana Rosa Tomás Amélia Luís Marta Pedro Inês João Clara Hugo Sofia Rui Teresa Paulo Nina Otto Greta Emil Ida".split()
LAST = "Silva Costa Prado Marsh Holt Lindqvist Moreau Bianchi Keller Vance Okafor Tanaka Novak Brandt Reyes".split()
WORDS = (
    "the a of on in by with at beach river garden wedding birthday dinner snow lake boat morning evening"
    " grandmother school holiday picnic bridge tower church market train cat dog kitchen summer first last"
    " walk rain sunset hills reunion cousins cake lights museum harbour island old new house party"
).split()
COUNTRIES = {
    "Portugal": ("PT", 39.5, -8.0), "Spain": ("ES", 40.0, -3.7), "France": ("FR", 46.5, 2.5),
    "Italy": ("IT", 43.0, 12.0), "United States": ("US", 39.0, -98.0), "Brazil": ("BR", -15.0, -50.0),
    "Japan": ("JP", 36.0, 138.0), "Sweden": ("SE", 60.0, 15.0), "Australia": ("AU", -30.0, 145.0),
    "United Kingdom": ("GB", 53.0, -1.5),
}  # fmt: skip
CAMERAS = [
    ("Apple", [f"iPhone {n}" for n in (4, 5, 6, 7, 8, 11, 12, 13, 14, 15, 16)]),
    ("Canon", ["Canon EOS 5D", "Canon EOS R6", "Canon PowerShot G7 X", "Canon EOS 300D"]),
    ("NIKON CORPORATION", ["NIKON D750", "NIKON Z 6", "COOLPIX P900"]),
    ("SONY", ["ILCE-7M3", "DSC-RX100"]), ("FUJIFILM", ["X-T4", "X100V"]), ("Google", ["Pixel 6", "Pixel 8"]),
]  # fmt: skip


def _photo_like(shape: tuple[int, int], seed: int) -> Image.Image:
    """A landscape with a photo's mix of smooth areas, edges and fine texture."""
    chance = random.Random(f"{shape}{seed}")
    w, h = 1080, round(1080 * shape[1] / shape[0])
    if h > w:
        w, h = round(1080 * shape[0] / shape[1]), 1080

    def colour(hue: float, strength: float, light: float) -> tuple[int, int, int]:
        r, g, b = colorsys.hsv_to_rgb(hue % 1, strength, light)
        return round(r * 255), round(g * 255), round(b * 255)

    warm = chance.random()  # the time of day: blue at noon, orange in the evening
    high = colour(0.6 - 0.1 * warm, 0.55, 0.85 - 0.35 * warm)
    low = colour(0.55 if warm < 0.5 else 0.08, 0.15 + 0.4 * warm, 0.95)
    image = Image.composite(
        Image.new("RGB", (w, h), low),
        Image.new("RGB", (w, h), high),
        Image.linear_gradient("L").resize((w, h)),
    )
    pen = ImageDraw.Draw(image)
    x, y, r = chance.randrange(w), chance.randrange(h // 8, h // 2), min(w, h) // 14
    pen.ellipse([x - r, y - r, x + r, y + r], fill=colour(0.12, 0.25, 1))
    ground = chance.choice((0.28, 0.33, 0.09, 0.58, 0.95))
    for layer in range(4):
        base, waves = h * (0.45 + 0.15 * layer), [
            (chance.uniform(0.5, 6), chance.uniform(0, 6.3), chance.random()) for _ in range(5)
        ]
        edge = [
            (
                x,
                base
                + h
                * 0.05
                * sum(size * math.sin(x / w * 6.3 * often + shift) for often, shift, size in waves),
            )
            for x in range(0, w + 8, 8)
        ]
        pen.polygon(
            [(0, h), *edge, (w, h)],
            fill=colour(ground + 0.02 * layer, 0.3 + 0.12 * layer, 0.75 - 0.15 * layer),
        )
        for _ in range(chance.randrange(0, 14)):  # trees, or people
            x = chance.randrange(0, len(edge) - 1)
            tall = h * chance.uniform(0.02, 0.05) * (layer + 1)
            px, py = edge[x]
            pen.ellipse(
                [px - tall / 3, py - tall, px + tall / 3, py + 2],
                fill=colour(ground + chance.uniform(-0.06, 0.06), 0.6, 0.3),
            )
    grain = Image.frombytes("L", (w, h), chance.randbytes(w * h)).filter(
        ImageFilter.GaussianBlur(0.8)
    )
    grain = grain.point([min(255, max(0, 128 + (v - 128) // 2)) for v in range(256)])
    return ImageChops.overlay(image, Image.merge("RGB", (grain, grain, grain)))


def _draw(job: tuple[Path, int, int, tuple[tuple[int, int], ...]]) -> None:
    """One picture as an original and as each size of thumbnail."""
    folder, shape, number, sizes = job
    image = _photo_like(SHAPES[shape], number)
    for longest, quality in sizes:
        small = image.copy()
        small.thumbnail((longest, longest), Image.Resampling.LANCZOS)
        small.save(folder / f"{shape}-{number}-{longest}.jpg", quality=quality)
    if number < 2:
        out = io.BytesIO()
        image.resize(SHAPES[shape], Image.Resampling.BICUBIC).save(out, "JPEG", quality=88)
        (folder / f"{shape}-{number}-original.jpg").write_bytes(out.getvalue())


def build(
    root: Path, photos: int = 200_000, pictures: int = 40, workers: int = usual(),
    large: tuple[int, int] = LARGE[1:], small: tuple[int, int] = SMALL[1:],
) -> None:  # fmt: skip
    """Make the library. `pictures`: how many are drawn for each shape; 0 makes no files."""
    chance = random.Random(4)
    with Library.create(root, time_zone="UTC") as library:
        rows = _rows(library, chance, photos)
        index.write(library)
        if not pictures:
            return
        pool = library.folder / "drawn"
        pool.mkdir()
        jobs = [(pool, s, n, (large, small)) for s in range(len(SHAPES)) for n in range(pictures)]
        with ProcessPoolExecutor(max_workers=workers) as drawing:
            list(drawing.map(_draw, jobs))
        for folder in {os.path.dirname(path) for path, _, _ in rows}:
            for base in (library.root, library.thumbnails / "large", library.thumbnails / "small"):
                (base / folder).mkdir(parents=True, exist_ok=True)

        def link(row: tuple[str, int, int]) -> None:
            path, shape, number = row
            for base, longest in (
                (library.thumbnails / "large", large[0]),
                (library.thumbnails / "small", small[0]),
            ):
                os.link(pool / f"{shape}-{number % pictures}-{longest}.jpg", f"{base}/{path}.jpg")
            os.link(
                pool / f"{shape}-{number % min(2, pictures)}-original.jpg", f"{library.root}/{path}"
            )

        with ThreadPoolExecutor(max_workers=workers) as linking:
            list(linking.map(link, rows, chunksize=500))


def _rows(library: Library, chance: random.Random, count: int) -> list[tuple[str, int, int]]:
    """Fill the database; what comes back is each photo's path, shape and picture."""
    run = library.database
    stamp = "2026-12-24T00:00:00.000Z"
    people = [f"{a} {b}" for b in LAST for a in FIRST]
    chance.shuffle(people)
    keywords = sorted({f"{a} {b}" for a in WORDS[8:] for b in WORDS[8:20]})[:500]
    tags = [("Places", None)]
    for country in COUNTRIES:
        tags.append((f"Places|{country}", 1))
        parent = len(tags)
        tags += [(f"Places|{country}|Town {n}", parent) for n in range(20)]
    tags.append(("Family", None))
    top = len(tags)
    tags += [(f"Family|{name}", top) for name in LAST]
    places = [
        (country, code, f"State {n % 5}", f"Town {n}", lat + chance.uniform(-4, 4), lon + chance.uniform(-4, 4))
        for country, (code, lat, lon) in COUNTRIES.items() for n in range(40)
    ]  # fmt: skip
    events = [
        f"{chance.choice(WORDS[8:]).title()} {year}" for year in range(1970, 2027) for _ in range(6)
    ]
    cameras = [(make, model) for make, models in CAMERAS for model in models]
    run.execute("PRAGMA synchronous = OFF")
    run.execute(
        "INSERT INTO cx_import (import_uuid, started_at, finished_at, how, photos_added) VALUES ('big', ?, ?, 'import', ?)",
        (stamp, stamp, count),
    )
    run.executemany("INSERT INTO cx_person (person_name) VALUES (?)", [(p,) for p in people])
    run.executemany("INSERT INTO cx_keyword (keyword) VALUES (?)", [(k,) for k in keywords])
    run.executemany(
        "INSERT INTO cx_tag (tag_path, tag_name, parent_tag_id) VALUES (?, ?, ?)",
        [(p, p.rsplit("|")[-1], up) for p, up in tags],
    )
    photos, status, named, faces, worded, tagged, found = [], [], [], [], [], [], []
    years = list(range(1970, 2027))
    weights = [1 + max(0, y - 1995) ** 1.5 for y in years]
    taken_names: set[str] = set()
    for number in range(1, count + 1):
        shape = chance.choices(range(len(SHAPES)), WEIGHTS)[0]
        width, height = SHAPES[shape]
        mark = hashlib.sha256(str(number).encode()).hexdigest()
        kind = "video" if chance.random() < 0.02 else "photo"
        suffix = "MP4" if kind == "video" else "JPG"
        year = chance.choices(years, weights)[0]
        when = datetime(year, 1, 1) + timedelta(seconds=chance.randrange(365 * 86400))
        dated = chance.random() > 0.03
        if dated:
            name = f"({when:%Y-%m-%d}) {when:%H-%M-%S} [{int(mark[:8], 16) % 1000:03}].{suffix}"
            path = f"{year}/{when.month} - {MONTHS['en'][when.month - 1]}/{name}"
        else:
            path = f"Undated/scan {number}.{suffix}"
        while path in taken_names:
            path = path.replace(f".{suffix}", f" 2.{suffix}")
        taken_names.add(path)
        place = (
            places[min(int(chance.expovariate(0.02)), len(places) - 1)]
            if chance.random() < 0.7
            else None
        )
        make, model = cameras[(year + int(chance.random() * 6)) % len(cameras)]
        caption = (
            " ".join(chance.choice(WORDS) for _ in range(chance.randrange(3, 14))).capitalize()
            if chance.random() < 0.4
            else None
        )
        photos.append((
            path, path.rsplit("/")[-1], suffix.lower(), kind, 3_000_000, stamp, mark, mark, 1, stamp, stamp, width, height,
            when.isoformat() if dated else None, "second" if dated else None, caption, chance.choice(events) if chance.random() < 0.5 else None,
            make, model, "50mm f/1.8", 2.8, 0.01, 200,
            *((place[3], place[2], place[0], place[1]) if place else (None,) * 4),
            *((round(place[4] + chance.gauss(0, 0.05), 5), round(place[5] + chance.gauss(0, 0.05), 5)) if place and chance.random() < 0.8 else (None, None)),
        ))  # fmt: skip
        status.append((number,))
        for _ in range(chance.choices((0, 1, 2, 4), (45, 30, 15, 10))[0]):
            who = min(int(chance.expovariate(0.04)), len(people) - 1) + 1
            named.append((number, who))
            faces.append(
                (
                    number,
                    who,
                    people[who - 1],
                    round(chance.uniform(0.1, 0.7), 3),
                    round(chance.uniform(0.1, 0.6), 3),
                )
            )
        for _ in range(chance.choices((0, 1, 2, 3), (40, 25, 20, 15))[0]):
            worded.append((number, min(int(chance.expovariate(0.02)), len(keywords) - 1) + 1))
        if chance.random() < 0.5:
            which = chance.randrange(1, len(tags) + 1)
            tagged.append((number, which, tags[which - 1][0]))
        found.append((path, shape, number))
    run.executemany(
        "INSERT INTO cx_photo (file_path, file_name, file_type, media_kind, file_size_bytes, file_modified_at, file_sha256,"
        " original_sha256, import_id, added_at, last_seen_at, cx_width, cx_height, cx_date_taken, cx_date_taken_precision,"
        " cx_caption, cx_event, cx_camera_make, cx_camera_model, cx_lens_model, cx_aperture, cx_exposure_seconds, cx_iso,"
        " cx_city, cx_state_province, cx_country, cx_country_code, cx_latitude, cx_longitude)"
        f" VALUES ({', '.join('?' * 29)})", photos,
    )  # fmt: skip
    run.executemany(
        "INSERT INTO cx_photo_status (photo_id, metadata_status, metadata_reader_version, thumbnail_status,"
        f" thumbnail_spec_version) VALUES (?, 'ok', 1, 'ok', {VERSION})", status,
    )  # fmt: skip
    run.executemany("INSERT OR IGNORE INTO cx_photo_person VALUES (?, ?, 'face_region')", named)
    run.executemany(
        "INSERT INTO cx_face_region (photo_id, person_id, name_as_written, left_edge, top_edge, width, height, region_scheme)"
        " VALUES (?, ?, ?, ?, ?, 0.1, 0.15, 'mwg')", faces,
    )  # fmt: skip
    run.executemany("INSERT OR IGNORE INTO cx_photo_keyword VALUES (?, ?)", worded)
    run.executemany("INSERT OR IGNORE INTO cx_photo_tag VALUES (?, ?, 'lightroom', ?)", tagged)
    run.executemany(
        "INSERT INTO cx_album (album_kind, album_name, sort_order, created_at) VALUES ('album', ?, ?, ?)",
        [(f"Album {n}", n, stamp) for n in range(40)],
    )
    run.executemany(
        "INSERT OR IGNORE INTO cx_album_photo (album_id, photo_id, sort_order, added_at) VALUES (?, ?, ?, ?)",
        [(n % 40 + 1, chance.randrange(count) + 1, n, stamp) for n in range(count // 10)],
    )
    smart = [f'person:"{people[n]}" date:{1990 + n}..' for n in range(10)] + [
        f'tag:"{k}"' for k in keywords[:10]
    ]
    smart += [f"{w} missing:place" for w in WORDS[8:13]] + [
        f"place:{c}" for c in list(COUNTRIES)[:5]
    ]
    run.executemany(
        "INSERT INTO cx_smart_album (album_name, query, sort_order, created_at) VALUES (?, ?, ?, ?)",
        [(f"Smart {n}", q, n, stamp) for n, q in enumerate(smart)],
    )
    run.commit()
    return found


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("folder", type=Path)
    parser.add_argument("--photos", type=int, default=200_000)
    parser.add_argument("--pictures", type=int, default=40)
    asked = parser.parse_args()
    began = time.monotonic()
    build(asked.folder, asked.photos, asked.pictures)
    print(f"{asked.photos} photos in {time.monotonic() - began:.0f} s")
