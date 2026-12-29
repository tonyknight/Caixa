"""A very large library of made-up videos, as plain facts: what they are called, who is in them, and when.

`music(50_000)` and `home(50_000)` give the same on every run. Every name is put together from lists.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta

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
    "Parades Pebbles Pilots Pines Planets Ponies Postcards Quarries Radios Rafts Ravens Ribbons Rivers Rockets Sails"
).split()
GIVEN = "Ada Bram Cleo Dario Edda Finn Greta Hugo Inês Jonas Kaya Lars Mira Nils Olga Petra Quim Rosa Stig Tilda Uwe Vera Wim Yara Zeno".split()
FAMILY = "Almqvist Barros Corvo Dahl Ekman Faria Grieb Holm Iversen Jansma Kestrel Lobo Marsh Nettle Okker Prado Quist Reis Storm Tavares Ulv Vale Weil Ybarra Zander".split()
SONG = "After Before Down Every Goodbye Hello In Leaving My No On One Over Sing So The This Under Until Waiting When Where You Your".split()
GENRES = "Ambient Blues Bossa Country Disco Dub Electronic Fado Folk Funk Gospel House Indie Jazz Latin Metal Pop Punk Reggae Rock Samba Ska Soul Techno".split()
EVENT = "Birthday Christmas Regatta Wedding Picnic Garden School Holidays Snow Beach Lake House Concert Parade Harvest Move".split()


@dataclass(frozen=True)
class Song:
    path: str
    artist: str
    title: str
    year: int | None
    genre: str | None
    guest: str | None
    seconds: float


@dataclass(frozen=True)
class Moment:
    path: str
    day: str | None  # '2004-07-04'
    time: str | None  # '18:30:05'
    people: tuple[str, ...] = field(default=())
    subjects: tuple[str, ...] = field(default=())
    seconds: float = 0


def _artist(chance: random.Random) -> str:
    kind = chance.random()
    if kind < 0.45:
        return f"The {chance.choice(FIRST)} {chance.choice(SECOND)}"
    if kind < 0.6:
        return f"{chance.choice(FIRST)} {chance.choice(SECOND)[:-1]}"
    return f"{chance.choice(GIVEN)} {chance.choice(FIRST)} {chance.choice(FAMILY)}"


def _names(chance: random.Random, many: int, one: object) -> list[str]:
    assert callable(one)
    found: dict[str, None] = {}
    while len(found) < many:
        found.setdefault(one(chance))
    return list(found)


def music(many: int) -> list[Song]:
    """Music videos. A few artists have very many, and most have few, as in any collection."""
    chance = random.Random(1981)
    artists = _names(chance, max(6, many // 12), _artist)
    weights = [1 / (1 + rank / 30) for rank in range(len(artists))]
    genre_of = {one: chance.choice(GENRES) for one in artists}
    made: dict[str, Song] = {}
    while len(made) < many:
        for artist in chance.choices(artists, weights, k=many - len(made)):
            title = f"{chance.choice(SONG)} {chance.choice(FIRST)} {chance.choice(SECOND)}"
            year = chance.randint(1965, 2025) if chance.random() < 0.95 else None
            guest = chance.choice(artists) if chance.random() < 0.05 else None
            said = f"{title} feat. {guest}" if guest and guest != artist else title
            path = f"{artist}/[{artist}] [{said}]{f' [{year}]' if year else ''}.mp4"
            genre = genre_of[artist] if chance.random() < 0.8 else None
            song = Song(path, artist, title, year, genre, guest if said != title else None, chance.randint(120, 420))  # fmt: skip
            made.setdefault(path, song)
    return list(made.values())


def home(many: int) -> list[Moment]:
    """Home videos: many on some days, none on most."""
    chance = random.Random(2004)
    people = _names(chance, 400, lambda c: f"{c.choice(GIVEN)} {c.choice(FAMILY)}")
    often = [1 / (1 + rank) for rank in range(len(people))]
    events = [f"{one} {chance.choice(GIVEN)}" for one in EVENT * 6]
    at, made = datetime(1988, 3, 5, 9, 0, 0), {}
    days = max(
        1.0, 13_500 * 9 / many
    )  # between two days with videos, so that all of them fill the years to 2025
    while len(made) < many:
        at = (at + timedelta(days=chance.expovariate(1 / days))).replace(hour=chance.randint(8, 18))
        event = chance.choice(events) if chance.random() < 0.3 else None
        there = sorted(set(chance.choices(people, often, k=6)))
        for _ in range(min(many - len(made), max(1, int(chance.expovariate(1 / 9))))):
            at += timedelta(seconds=chance.randint(5, 900))
            who = tuple(chance.sample(there, k=min(len(there), chance.choice((0, 1, 1, 2, 3)))))
            tags = "".join(f" [{one}]" for one in (*who, *([event] if event else [])))
            day, clock = f"{at:%Y-%m-%d}", f"{at:%H-%M-%S}"
            if chance.random() < 0.02:
                path, known = f"Undated/tape {len(made)}{tags}.mp4", (None, None)
            else:
                path, known = f"{at.year}/({day}) {clock}{tags}.mp4", (day, clock.replace("-", ":"))
            made.setdefault(path, Moment(path, *known, who, (event,) if event else (), chance.randint(5, 600)))  # fmt: skip
    return list(made.values())
