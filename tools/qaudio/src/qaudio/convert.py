"""Making what browsers cannot play into what they can (D12), with FFmpeg: FLAC from what lost nothing, and
otherwise AAC. AAC without a container keeps its sound, and only gets one."""

from __future__ import annotations

import subprocess
from pathlib import Path

from qaudio import carry, ffmpeg, raw as tags, sound
from qaudio.errors import QaudioError
from qaudio.sound import Sound

WHOLE = {"alac", "wav", "aiff", "flac"}  # nothing was left out of these, so nothing may be lost
EACH = 128_000  # bits a second for each channel of AAC


def ending(said: Sound) -> str:
    """What the converted file ends in."""
    return ".flac" if said.kind in WHOLE else ".m4a"


def convert(source: Path, said: Sound, target: Path) -> Sound:
    """Write `target`, whose ending is that of `ending`, with the tags of the source; what it sounds like."""
    bare = target.with_name(target.name + ".part")
    try:
        if target.suffix == ".flac":
            _flac(source, said, bare)
        else:
            _aac(source, said, bare)
        found = tags.read(source, said)
        (carry.flac if target.suffix == ".flac" else carry.mp4)(bare, target, found)
    finally:
        bare.unlink(missing_ok=True)
    made = sound.look(target)
    if made is None or not made.plays_everywhere:
        raise QaudioError("what came out of converting it cannot be played")
    return made


def _flac(source: Path, said: Sound, bare: Path) -> None:
    """Sample by sample the same, which is seen by reading both. FLAC has at most 24 bits."""
    deep = said.bit_depth is None or said.bit_depth > 16
    form = ["-sample_fmt", "s32", "-bits_per_raw_sample", "24"] if deep else ["-sample_fmt", "s16"]
    samples = [
        "-map",
        "0:a:0",
        "-c:a",
        "pcm_s24le" if deep else "pcm_s16le",
        "-f",
        "hash",
        "-hash",
        "sha256",
        "-",
    ]
    before, _wrong = _run(
        source,
        "-map_metadata",
        "-1",
        "-map",
        "0:a:0",
        "-c:a",
        "flac",
        *form,
        "-f",
        "flac",
        str(bare),
        *samples,
    )
    after, _wrong = _run(bare, *samples)
    if before != after or b"=" not in before:
        raise QaudioError("the FLAC made of it does not have the same samples")


def _aac(source: Path, said: Sound, bare: Path) -> None:
    codec = ["-c:a", "aac", "-b:a", str(EACH * min(said.channels or 2, 6))]
    if (said.sample_rate or 0) > 48000:
        codec += ["-ar", "48000"]
    if said.kind == "aac":
        codec = ["-c:a", "copy"]
    _said, wrong = _run(
        source,
        "-map",
        "0:a:0",
        "-map_metadata",
        "-1",
        "-map_chapters",
        "-1",
        *codec,
        "-f",
        "ipod",
        str(bare),
    )
    made = sound.look(bare)
    if made is None or not made.seconds:
        raise QaudioError(wrong or "there is no sound in it")
    if wrong and made.seconds < said.seconds * 0.98 - 1:
        raise QaudioError(
            f"only {made.seconds:.0f} of its {said.seconds:.0f} seconds can be read ({wrong})"
        )


def _run(source: Path, *asked: str) -> tuple[bytes, str]:
    """What FFmpeg says, and the last thing it complained of."""
    program = ffmpeg.tool()
    if program is None:
        raise QaudioError("FFmpeg is not installed")
    exact = ["-fflags", "+bitexact", "-flags:a", "+bitexact"]  # (the same file each time)
    ran = subprocess.run(
        [
            program,
            "-v",
            "error",
            "-nostdin",
            "-y",
            "-threads",
            "1",
            "-i",
            f"file:{source}",
            *exact,
            *asked,
        ],
        capture_output=True,
    )
    wrong = ran.stderr.decode("utf-8", "replace").strip().splitlines()
    last = wrong[-1].rpartition("] ")[2] if wrong else ""
    if ran.returncode:
        raise QaudioError(f"FFmpeg cannot convert it: {last or ran.returncode}")
    return ran.stdout, last
