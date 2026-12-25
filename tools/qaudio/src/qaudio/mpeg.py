"""The frames of MP3 and of AAC without a container: whether they are there, and how long they last."""

from __future__ import annotations

from dataclasses import dataclass
from typing import BinaryIO, Iterator

LOOK = 128 * 1024  # bytes in which the first frame must be
SPOTS = 12  # places at which the rate is compared, to know that it is the same throughout

_RATES = {  # kbit/s, by version (1, or 2 and 2.5) and layer
    (1, 1): (0, 32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448),
    (1, 2): (0, 32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384),
    (1, 3): (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320),
    (2, 1): (0, 32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256),
    (2, 2): (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160),
    (2, 3): (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160),
}
_SAMPLES = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}
_ADTS = (96000, 88200, 64000, 48000, 44100, 32000, 24000, 22050, 16000, 12000, 11025, 8000, 7350)


@dataclass(frozen=True)
class Frame:
    kind: str  # 'mp1', 'mp2', 'mp3' or 'aac'
    size: int  # bytes, with its head
    samples: int
    rate: int  # samples a second
    channels: int
    bits: int  # a second; 0 when a frame does not say
    beside: int = 0  # bytes between the head and the sound, where an encoder may write


@dataclass(frozen=True)
class Stream:
    """What the frames add up to."""

    kind: str
    seconds: float
    bit_rate: int
    sample_rate: int
    channels: int


def frame(head: bytes) -> Frame | None:
    """The frame that begins with these bytes (7 are enough), or None."""
    if len(head) < 7 or head[0] != 0xFF or head[1] & 0xE0 != 0xE0:
        return None
    if head[1] & 0xF6 == 0xF0:  # AAC
        place = head[2] >> 2 & 0xF
        size = (head[3] & 3) << 11 | head[4] << 3 | head[5] >> 5
        if place >= len(_ADTS) or size < 7:
            return None
        channels = (head[2] & 1) << 2 | head[3] >> 6
        blocks = (head[6] & 3) + 1
        return Frame(
            "aac", size, 1024 * blocks, _ADTS[place], {0: 2, 7: 8}.get(channels, channels), 0
        )
    version, layer = head[1] >> 3 & 3, 4 - (head[1] >> 1 & 3)
    bits, place = head[2] >> 4, head[2] >> 2 & 3
    if version == 1 or layer == 4 or bits in (0, 15) or place == 3 or head[3] & 3 == 2:
        return None
    first = 1 if version == 3 else 2
    rate, kilobits = _SAMPLES[version][place], _RATES[first, layer][bits]
    samples = 384 if layer == 1 else 576 if layer == 3 and first == 2 else 1152
    padding = head[2] >> 1 & 1
    if layer == 1:
        size = (12000 * kilobits // rate + padding) * 4
    else:
        size = samples // 8 * 1000 * kilobits // rate + padding
    one = head[3] >> 6 == 3
    beside = 0 if layer != 3 else (17 if one else 32) if first == 1 else (9 if one else 17)
    return Frame(f"mp{layer}", size, samples, rate, 1 if one else 2, kilobits * 1000, 4 + beside)


def find(data: bytes, at: int = 0, end: bool = False) -> int:
    """Where the first frame begins, or -1. Three must follow one another, so that chance finds none.
    `end`: the data end where the file does, and so may the frames."""
    while True:
        at = data.find(b"\xff", at)
        if at < 0:
            return -1
        first = one = frame(data[at : at + 7])
        place, found = at, 0
        while one and first and (one.kind, one.rate) == (first.kind, first.rate):
            found, place = found + 1, place + one.size
            if found == 3 or (end and found and abs(place - len(data)) < 2):
                return at
            one = frame(data[place : place + 7])
        at += 1


def _frames(data: bytes, at: int) -> Iterator[Frame]:
    while at >= 0:
        one = frame(data[at : at + 7])
        if one is None or at + one.size > len(data) + 4:
            if at >= len(data) - 7:
                return
            at = find(data, at + 1, end=True)  # rubbish between frames
            continue
        yield one
        at += one.size


def measure(file: BinaryIO, start: int, end: int) -> Stream | None:
    """What is in this part of a file; None when it is neither MP3 nor AAC."""
    file.seek(start)
    data = file.read(min(LOOK, end - start))
    at = find(data, end=len(data) == end - start)
    if at < 0:
        return None
    first = frame(data[at : at + 7])
    assert first
    size = end - start - at
    said = _said(data[at : at + 400], first) if first.kind != "aac" else None
    if said is not None:
        return Stream(
            first.kind,
            said,
            round(size * 8 / said) if said else first.bits,
            first.rate,
            first.channels,
        )
    if first.bits and _constant(file, start + at, end, first):
        return Stream(first.kind, size * 8 / first.bits, first.bits, first.rate, first.channels)
    file.seek(start + at)
    samples = sum(one.samples for one in _frames(file.read(size), 0))
    seconds = samples / first.rate
    return Stream(
        first.kind, seconds, round(size * 8 / seconds) if seconds else 0, first.rate, first.channels
    )


def _said(data: bytes, first: Frame) -> float | None:
    """How many seconds the encoder says there are, in what it wrote into the first frame."""

    def number(place: int, size: int = 4) -> int:
        return int.from_bytes(data[place : place + size], "big")

    at = first.beside
    if data[at : at + 4] in (b"Xing", b"Info"):
        flags = number(at + 4)
        if not flags & 1 or not number(at + 8):
            return None
        samples = number(at + 8) * first.samples
        after = at + 8 + 4 + 4 * (flags >> 1 & 1) + 100 * (flags >> 2 & 1) + 4 * (flags >> 3 & 1)
        if data[after : after + 4] in (
            b"LAME",
            b"Lavf",
            b"Lavc",
            b"GOGO",
        ):  # what it added in front and behind
            added = number(after + 21, 3)
            cut = (added >> 12) + (added & 0xFFF)
            samples -= cut if cut < samples else 0
        return samples / first.rate
    if data[36:40] == b"VBRI" and number(50):
        return number(50) * first.samples / first.rate
    return None


def _constant(file: BinaryIO, start: int, end: int, first: Frame) -> bool:
    """Whether every frame looked at, all along the file, has the rate of the first."""
    for spot in range(SPOTS):
        file.seek(start + (end - start) * spot // SPOTS)
        data = file.read(8192)
        place = find(data)
        if place < 0:
            continue  # (nothing there to compare)
        for _, one in zip(range(4), _frames(data, place)):
            if one.bits != first.bits:
                return False
    return True
