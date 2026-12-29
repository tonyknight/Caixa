"""A page that finds out by itself what a browser plays: `python tests/kinds_page.py <folder>`, then open `index.html` in it.

It holds a film of every kind the Rules speak of (section 10), and tries them all. What it finds stands beside what the Rules say.
"""

from __future__ import annotations

import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

H264 = "-c:v libx264 -preset veryfast -pix_fmt yuv420p"
H265 = "-c:v libx265 -preset ultrafast -x265-params log-level=error -pix_fmt yuv420p -tag:v hvc1"
AAC, MP3, OPUS = "-c:a aac", "-c:a libmp3lame", "-c:a libopus"
VP9 = "-c:v libvpx-vp9 -deadline realtime -cpu-used 8 -pix_fmt yuv420p"
AV1 = "-c:v libaom-av1 -cpu-used 8 -crf 40 -pix_fmt yuv420p"

# File, how FFmpeg makes it, and what the Rules say: "yes", "some" or "no".
KINDS: list[tuple[str, str, str]] = [
    ("H.264 and AAC.mp4", f"{H264} {AAC}", "yes"),
    ("H.264 and AAC.m4v", f"{H264} {AAC} -f mp4", "yes"),
    ("H.264 and AAC.mov", f"{H264} {AAC}", "yes"),
    ("H.264 and MP3.mp4", f"{H264} {MP3}", "yes"),
    ("H.264 without sound.mp4", f"{H264} -an", "yes"),
    ("H.264 without sound.mov", f"{H264} -an", "yes"),
    ("VP8 and Vorbis.webm", "-c:v libvpx -deadline realtime -c:a libvorbis", "yes"),
    ("VP9 and Opus.webm", f"{VP9} {OPUS}", "yes"),
    ("AV1 and Opus.webm", f"{AV1} {OPUS}", "yes"),
    ("VP9 and Opus.mp4", f"{VP9} {OPUS}", "yes"),
    ("AV1 and AAC.mp4", f"{AV1} {AAC}", "yes"),
    ("H.265 and AAC.mp4", f"{H265} {AAC}", "some"),
    ("H.265 and AAC.mov", f"{H265} {AAC}", "some"),
    ("H.265 with 10 bits and AAC.mov", f"{H265.replace('yuv420p', 'yuv420p10le')} {AAC}", "some"),
    ("H.264 and AC-3.mp4", f"{H264} -c:a ac3", "some"),
    ("H.264 and E-AC-3.mp4", f"{H264} -c:a eac3", "some"),
    ("H.264 and uncompressed sound.mov", f"{H264} -c:a pcm_s16le", "some"),
    ("H.264 with 10 bits and AAC.mp4", f"{H264}10le {AAC}", "some"),
    ("H.264 in 4-2-2 and AAC.mp4", f"{H264.replace('yuv420p', 'yuv422p')} {AAC}", "some"),
    ("H.264 and AAC.mkv", f"{H264} {AAC}", "some"),
    ("H.264 and AAC.ts", f"{H264} {AAC}", "no"),
    ("H.264 and AAC.flv", f"{H264} {AAC}", "no"),
    ("MPEG-4 and MP3.avi", f"-c:v mpeg4 {MP3}", "no"),
    ("MPEG-4 and AAC.mp4", f"-c:v mpeg4 {AAC}", "no"),
    ("H.263 and AAC.3gp", f"-c:v h263 -s 176x144 {AAC}", "no"),
    ("MPEG-2 and MP2.mpg", "-c:v mpeg2video -c:a mp2", "no"),
    ("DV and uncompressed sound.dv", "-c:v dvvideo -s 720x576 -r 25 -pix_fmt yuv420p -c:a pcm_s16le", "no"),
    ("DV and uncompressed sound.mov", "-c:v dvvideo -s 720x576 -r 25 -pix_fmt yuv420p -c:a pcm_s16le", "no"),
    ("Motion JPEG and uncompressed sound.mov", "-c:v mjpeg -pix_fmt yuvj420p -c:a pcm_s16le", "no"),
    ("ProRes and uncompressed sound.mov", "-c:v prores_ks -pix_fmt yuv422p10le -c:a pcm_s16le", "no"),
    ("WMV and WMA.wmv", "-c:v wmv2 -c:a wmav2", "no"),
]  # fmt: skip

PAGE = """<!DOCTYPE html>
<html lang="en"><meta charset="utf-8"><title>What this browser plays</title>
<style>body { font: 1rem/1.5 system-ui, sans-serif; margin: 2rem; } td, th { text-align: left; padding: .15rem 1.2rem .15rem 0; }
video { width: 8rem; } tr.other { background: #ebcb8b55; }</style>
<h1>What this browser plays</h1>
<p id="browser"></p>
<p>Each film is tried by itself, without its sound being heard. Marked are those of which the Rules expect something else.</p>
<table><thead><tr><th></th><th>Film</th><th>In the Rules</th><th>Here</th></tr></thead><tbody></tbody></table>
<script>
const FILMS = [/*films*/];
document.querySelector("#browser").textContent = navigator.userAgent;
/** "yes", "without its sound", "only its sound", or "no". */
async function plays(film) {
  film.muted = true;
  const happens = (name) => new Promise((done) => film.addEventListener(name, () => done(name), { once: true }));
  const soon = new Promise((done) => setTimeout(done, 5000, "no"));
  const ended = Promise.race([happens("ended"), happens("error"), soon]);
  film.play().catch(() => {});
  if ((await ended) !== "ended") return "no";
  if (!film.videoWidth) return "only its sound";
  const heard = film.webkitAudioDecodedByteCount ?? film.mozHasAudio ?? film.audioTracks?.length;
  return film.src.includes("without") || heard ? "yes" : "without its sound";
}
async function one([name, rule]) {
  const film = document.createElement("video");
  film.src = encodeURIComponent(name);
  const row = document.querySelector("tbody").insertRow();
  row.insertCell().append(film);
  for (const text of [name, rule]) row.insertCell().textContent = text;
  const found = await plays(film);
  row.insertCell().textContent = found;
  row.className = rule !== "some" && rule !== (found === "yes" ? "yes" : "no") ? "other" : "";
  return [name, rule, found];
}
(async () => {
  const all = [];
  for (let k = 0; k < FILMS.length; k += 4) all.push(...(await Promise.all(FILMS.slice(k, k + 4).map(one)))); // (four at a time)
  window.found = all;
})();
</script></html>
"""


def make(path: Path, how: str, seconds: float = 1) -> None:
    """A film of this kind, with a tone. How it is made says what is to be left out."""
    if "h263" in how:
        how += " -ar 48000"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size=320x240:rate=25:duration={seconds}", "-f", "lavfi", "-i",
         f"sine=frequency=330:sample_rate=48000:duration={seconds}", *([] if "-an" in how else ["-ac", "2"]), "-threads", "1", *how.split(), str(path)],
        check=True, stdin=subprocess.DEVNULL,
    )  # fmt: skip


def build(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as workers:
        list(workers.map(lambda kind: make(folder / kind[0], kind[1]), KINDS))
    films = ", ".join(f'["{name}", "{rule}"]' for name, _, rule in KINDS)
    page = folder / "index.html"
    page.write_text(PAGE.replace("/*films*/", films), "utf-8")
    return page


if __name__ == "__main__":
    print(build(Path(sys.argv[1])))
