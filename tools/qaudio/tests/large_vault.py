"""A very large vault of made-up music, to measure with: `python tests/large_vault.py <folder>`.

100,000 recordings of 5,000 artists are written straight into the database. The files are a few tones,
linked under every name, so the vault can be opened, scanned and played, and takes little room.
"""

from __future__ import annotations

import hashlib
import os
import random
import sys
from pathlib import Path

from audio_family import picture, sound

from qaudio.database import now
from qaudio.vault import Vault
from qaudio.words import words

FIRST = (
    "Amber Ashen Bitter Blue Borrowed Broken Copper Crooked Distant Dusty Early Electric Fallen Feral Gilded Glass "
    "Golden Hidden Hollow Idle Ivory Jagged Keen Late Little Lonely Loud Lucky Marble Midnight Molten Mossy Narrow "
    "Northern Old Pale Paper Patient Plain Quiet Rolling Rusty Salt Scarlet Secret Silver Sleeping Slow Small Solar "
    "Southern Spare Stolen Stone Sudden Sunken Tall Tender Thin Tin Velvet Wandering Warm Western Wild Winter Wooden"
).split()
SECOND = (
    "Acorns Anchors Antlers Arcades Beacons Bells Bicycles Birches Bridges Candles Canyons Carousels Cedars Chimneys "
    "Cinders Clocks Comets Compasses Corridors Cranes Curtains Daggers Doves Drifters Echoes Embers Engines Falcons "
    "Ferns Ferries Foxes Furnaces Gardens Ghosts Gliders Hammers Harbours Herons Hinges Islands Kettles Keys Kites "
    "Ladders Lakes Lanterns Lemons Lighthouses Lockets Lynxes Magnets Maps Mirrors Moths Needles Oars Orchards Owls "
    "Parades Pebbles Pilots Pines Planets Ponies Postcards Quarries Radios Rafts Ravens Ribbons Rivers Rockets Sails "
    "Shadows Shutters Signals Sparrows Spindles Stairs Statues Tides Towers Trains Umbrellas Valleys Violets Wagons "
    "Wells Whales Willows Windows Wolves Wrens"
).split()
GIVEN = "Ada Bram Cleo Dario Edda Finn Greta Hugo Inês Jonas Kaya Lars Mira Nils Olga Petra Quim Rosa Stig Tilda Uwe Vera Wim Yara Zeno".split()
FAMILY = "Almqvist Barros Corvo Dahl Ekman Faria Grieb Holm Iversen Jansma Kestrel Lobo Marsh Nettle Okker Prado Quist Reis Storm Tavares Ulv Vale Weil Ybarra Zander".split()
SONG = "After Before Down Every Goodbye Hello In Leaving My No On One Over Sing So The This Under Until Waiting When Where You Your".split()
GENRES = "Ambient Blues Bossa Chamber Choral Country Dance Disco Drone Dub Electronic Fado Folk Funk Gospel House Indie Jazz Latin Metal Opera Pop Punk Reggae Rock Samba Ska Soul Swing Techno Waltz".split()


def build(root: Path, recordings: int = 100_000, artists: int = 5_000, long: int = 0) -> Path:
    """Make the vault in `root/Audio/Music`, and give its folder. Three of ten songs are `long` seconds long,
    without it as long as songs are if there are many; the others are only tones of four seconds."""
    chance = random.Random(1976)
    folder = root / "Audio" / "Music"
    tones = []
    long = long or (180 if recordings > 10_000 else 4)
    for number in range(8):
        path = root / "tones" / f"{number}.mp3"
        sound(path, "mp3", 220 + 20 * number, long if number > 5 else 4)
        tones.append(path)
    with Vault.create(folder) as vault:
        covers = _covers(vault.covers, 240 if recordings > 10_000 else 12)
        fill(vault, chance, tones, covers, recordings, artists, float(long))
    return folder


def _covers(folder: Path, many: int) -> list[str]:
    folder.mkdir(parents=True)
    names = []
    for number in range(many):
        colour = (40 + number * 37 % 180, 40 + number * 59 % 180, 40 + number * 83 % 180)
        large, small = picture(colour, 1000), picture(colour, 320)
        name = hashlib.sha256(large).hexdigest()[:16]
        (folder / f"{name}-l.jpg").write_bytes(large)
        (folder / f"{name}-s.jpg").write_bytes(small)
        names.append(name)
    return names


def named(chance: random.Random, taken: set[str]) -> str:
    while True:
        kind = chance.random()
        if kind < 0.45:
            name = f"The {chance.choice(FIRST)} {chance.choice(SECOND)}"
        elif kind < 0.6:
            name = f"{chance.choice(FIRST)} {chance.choice(SECOND)[:-1]}"
        else:
            name = f"{chance.choice(GIVEN)} {chance.choice(FAMILY)}"
            if kind > 0.7:
                name = f"{name.split()[0]} {chance.choice(FIRST)} {name.split()[1]}"
        if name not in taken:
            taken.add(name)
            return name


def fill(
    vault: Vault,
    chance: random.Random,
    tones: list[Path],
    covers: list[str],
    recordings: int,
    artists: int,
    long: float,
) -> None:
    database, stamp = vault.database, now()
    taken: set[str] = set()
    people = [named(chance, taken) for _ in range(artists + artists // 2)]
    sizes = [path.stat().st_size for path in tones]
    rows: dict[str, list[tuple[object, ...]]] = {
        "cx_name": [], "cx_spelling": [], "cx_release": [], "cx_recording": [], "cx_credit": [], "cx_recording_genre": [],
        "cx_listening": [], "cx_lyrics": [],
    }  # fmt: skip
    for number, name in enumerate(people, 1):
        sort = f"{name[4:]}, The" if name.startswith("The ") else name
        rows["cx_name"].append(
            (number, name, words(name.removeprefix("The ")).replace(" ", ""), sort, None, None)
        )
        rows["cx_spelling"].append((name, number, 20))
    rows["cx_genre"] = [(number, genre, words(genre)) for number, genre in enumerate(GENRES, 1)]
    count = release = 0
    # A few artists have very much, and most have little, as in any collection.
    weights = [1 / (1 + rank / 40) for rank in range(artists)]
    scale = recordings / sum(weights)
    wanted = [max(1, round(weight * scale)) for weight in weights]
    wanted[0] += max(0, recordings - sum(wanted))
    for artist, songs in enumerate(wanted, 1):
        name, left, year = people[artist - 1], songs, chance.randint(1955, 2015)
        home = vault.root / name
        while left > 0 and count < recordings:
            release += 1
            tracks = min(left, chance.randint(8, 14))
            left -= tracks
            year = min(2024, year + chance.randint(0, 3))
            album = f"{chance.choice(FIRST)} {chance.choice(SECOND)} {release}"
            bought = 2003 + release * 7 % 22
            place = f"{name}/{year} {album}"
            cover, genre = chance.choice(covers), chance.randint(1, len(GENRES))
            (home / f"{year} {album}").mkdir(parents=True)
            rows["cx_release"].append(
                (
                    release,
                    album,
                    words(album),
                    artist,
                    0,
                    str(release),
                    year,
                    None,
                    "album",
                    1,
                    place,
                    cover,
                    "2026-01-01T00:00:00.000Z",
                    -12.0,
                    None,
                    None,
                )
            )
            for track in range(1, tracks + 1):
                count += 1
                title = f"{chance.choice(SONG)} {chance.choice(FIRST)} {chance.choice(SECOND)}"
                file = f"{track:02} {title}.mp3"
                tone = 6 + count % 2 if count % 10 < 3 else count % 6
                os.link(tones[tone], home / f"{year} {album}" / file)
                fingerprint = hashlib.sha256(str(count).encode()).hexdigest()
                rows["cx_recording"].append(
                    (count, f"{place}/{file}", file, "mp3", sizes[tone], stamp, fingerprint, fingerprint, stamp, stamp, 1, "mp3",
                     long if tone > 5 else 4.0, 64000, 44100, 2, stamp, -14.0 + count % 7, -1.0, title, release, 1, track, tracks,
                     str(year), str(year), cover)
                )  # fmt: skip
                rows["cx_credit"].append((count, "artist", 1, artist, name, None))
                rows["cx_recording_genre"].append((count, genre))
                if count % 20 == 0:
                    guest = chance.randint(1, len(people))
                    rows["cx_credit"].append((count, "guest", 1, guest, people[guest - 1], None))
                if count % 3 == 0:
                    writer = chance.randint(artists + 1, len(people))
                    rows["cx_credit"].append(
                        (count, "composer", 1, writer, people[writer - 1], None)
                    )
                played = int(chance.paretovariate(0.9)) - 1 if track % 4 else 0
                last = f"{max(bought, 2026 - int(chance.expovariate(0.4)))}-{chance.randint(1, 12):02}-{chance.randint(1, 28):02}T{chance.randint(0, 23):02}:15:00Z"
                rows["cx_listening"].append(
                    (fingerprint, f"{bought}-{1 + release % 12:02}-{1 + release % 28:02}T10:00:00Z", min(played, 400),
                     last if played else None, count % 6 or None if count % 7 == 0 else None, None, None, None)
                )  # fmt: skip
                if count % 10 == 0:
                    rows["cx_lyrics"].append((count, f"{title}\nover and over\n" * 12))
    columns = (
        " (recording_id, file_path, file_name, file_type, file_size_bytes, file_modified_at, file_sha256, sound_sha256, added_at,"
        " last_seen_at, reader_version, sound_kind, length_seconds, bit_rate, sample_rate, channels, loudness_measured_at,"
        " loudness_lufs, loudest_peak_dbfs, cx_title, release_id, cx_disc_number, cx_track_number, cx_track_count,"
        " cx_date_released, cx_date, cover, sound_bytes, plays_as_it_is)"
    )
    with database:
        for table in (
            "cx_name",
            "cx_spelling",
            "cx_genre",
            "cx_release",
            "cx_recording",
            "cx_credit",
            "cx_recording_genre",
            "cx_listening",
            "cx_lyrics",
        ):
            many = rows[table]
            into = table + (columns if table == "cx_recording" else "")
            if table == "cx_recording":
                many = [(*row, row[4], 1) for row in many]  # (the sound is as large as the file)
            database.executemany(
                f"INSERT INTO {into} VALUES ({', '.join('?' * len(many[0]))})", many
            )


if __name__ == "__main__":
    print(build(Path(sys.argv[1]), *(int(one) for one in sys.argv[2:])))
