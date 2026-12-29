"""A report a person can paste when something does not work.

It answers what is installed, what is set up, and what happened lately, and, for a source that would
not import, what Caixa sees in it. It never holds a name, a number or message text: file names inside
a source are shown as shapes (letters as x, digits as 9) and the home folder's name is hidden.
Making it changes nothing in the box.
"""

from __future__ import annotations

import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, Optional

from caixa import __version__, requirements, serve, settings
from caixa.collectors.inputs import InputError
from caixa.collectors.options import validate
from caixa.state import caixa_home

if TYPE_CHECKING:
    from caixa.service import Service

#: Programs Caixa can use, and what each one is for.
PROGRAMS = (
    ("ffmpeg", "voicemail transcription; converting music and hearing how loud it is; looking into videos and making their stills"),
    ("whisper-cli", "voicemail transcription"),
    ("exiftool", "importing photos and home videos; dates and places in social pictures and videos"),
    ("ocrmypdf", "making scanned PDFs searchable (brew install ocrmypdf)"),
    ("tesseract", "making scanned PDFs searchable (comes with ocrmypdf)"),
    ("gs", "OCR of some PDFs (Ghostscript, comes with ocrmypdf; optional)"),
)


def _run(argv: list[str]) -> str:
    try:
        done = subprocess.run(argv, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return ""
    return (
        (done.stdout or done.stderr).strip().splitlines()[0] if (done.stdout or done.stderr) else ""
    )


def _size(count: int) -> str:
    return f"{count / 1024:.1f} KB" if count < 1024 * 1024 else f"{count / 1024 / 1024:.1f} MB"


def _programs() -> list[str]:
    lines = []
    for name, purpose in PROGRAMS:
        found = shutil.which(name)
        if not found:
            lines.append(f"{name}: not found (used for {purpose})")
            continue
        version = _run([found, "--version"] if name != "ffmpeg" else [found, "-version"])
        lines.append(f"{name}: {found}" + (f" ({version[:60]})" if version else ""))
        if name == "tesseract":
            from caixa.documents.pdf.ocr import tools

            languages = tools().languages
            lines.append(f"tesseract languages: {', '.join(languages) or 'none found'}")
    try:
        import pillow_heif

        lines.append(f"HEIC pictures: pillow-heif {pillow_heif.__version__}")
    except ImportError:
        lines.append("HEIC pictures: pillow-heif not installed (iPhone pictures are filed as they are)")
    return lines


def _collectors(service: "Service") -> list[str]:
    registry = service.registry
    lines = [", ".join(c.info.id for c in registry.all()) or "none found"]
    if registry.fallbacks:
        lines.append(
            f"{', '.join(registry.fallbacks)}: not in this install's records, loaded all the same; "
            "install again to bring them up to date (./tools/install.sh, or "
            'pip install -e tools/chattr -e tools/qfoto -e tools/qaudio -e tools/qvideo -e ".[ocr]")'
        )
    lines += [f"could not load {problem}" for problem in registry.problems]
    return lines


def _interface() -> list[str]:
    home = caixa_home()
    lines = [f"Caixa's folder: {home}"]
    running = serve.read_state(home, check=False)
    lines.append(f"window: running on port {running['port']}" if running else "window: not running")
    built = Path(__file__).resolve().parent / "data" / "web" / "app.js"
    lines.append(f"window built in: {'yes' if built.is_file() else 'no'}")
    lines.append(f"remembered state: {'yes' if (home / 'state.json').is_file() else 'none yet'}")
    return lines


def _box(service: "Service") -> list[str]:
    box = service.box
    if box is None:
        return ["no box is open"]
    status = box.status(read_only=service.read_only)
    lines = [
        f"{status['name']} at {box.root}",
        f"{status['items']} items, {status['people']} people",
        f"read-only: {'yes' if service.read_only else 'no'}",
    ]
    values = settings.load(box)
    model = str(values.get("speech.model") or "")
    if not model:
        lines.append("speech model: not set")
    else:
        path = Path(model).expanduser()
        lines.append(
            f"speech model: set, file found ({_size(path.stat().st_size)})"
            if path.is_file()
            else "speech model: set, but there is no file at that path"
        )
    lines.append(f"speech language: {values.get('speech.language') or '(detect)'}")
    lines.append(
        f"translation: {'on' if values.get('translation.enabled') else 'off'}"
        + (", endpoint set" if values.get("translation.endpoint") else "")
    )
    return lines


def _jobs(service: "Service") -> list[str]:
    if service.box is None or service.jobs is None:
        return []
    lines = []
    for job in service.jobs.list(limit=5):
        error = (job.get("error") or "").splitlines()
        line = f"#{job['id']} {job['collector'] or job['kind']} {job['status']}"
        if job["status"] not in ("done", "queued"):
            line += f" at {job['stage'] or '?'}"
        lines.append(line)
        lines.extend(f"    {text}" for text in error[:12])
    return lines


def _source(service: "Service", collector: str, source: str) -> list[str]:
    try:
        found = service.registry.get(collector)
    except KeyError:
        return [f"unknown collector '{collector}'"]
    lines = [f"collector: {collector} ({found.info.name})", f"source: {source}"]
    try:
        options = validate(found.info.options_schema, {})
        preview = found.preview(Path(source).expanduser(), options, service.box)
    except InputError as error:
        lines.append("Cannot be imported:")
        lines.extend(f"    {text}" for text in str(error).splitlines())
        return lines
    except Exception as error:  # the report must always be made
        lines.append(f"Cannot be imported: {type(error).__name__}: {error}")
        return lines
    lines.append(f"Would import: {preview.items} items in {preview.conversations} conversations")
    if preview.first:
        lines.append(f"from {preview.first} to {preview.last}")
    if preview.unresolved:
        lines.append(f"{len(preview.unresolved)} names or numbers would need linking to people")
    lines.extend(preview.warnings)
    return lines


def report(
    service: "Service", collector: Optional[str] = None, source: Optional[str] = None
) -> str:
    """The report as text. With a `collector` and `source`, it also checks that source."""
    sections: list[tuple[str, list[str]]] = [
        (
            "Caixa",
            [
                f"caixa {__version__}",
                f"python {platform.python_version()} at {sys.executable}",
                f"{platform.system()} {platform.release()} ({platform.machine()})",
            ],
        ),
        ("Python packages", requirements.report()),
        ("Programs", _programs()),
        ("Collectors", _collectors(service)),
        ("Interface", _interface()),
        ("Box", _box(service)),
    ]
    recent = _jobs(service)
    if recent:
        sections.append(("Recent imports", recent))
    if collector and source:
        sections.append(("This source", _source(service, collector, source)))
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    text = f"Caixa diagnostic report ({stamp})\n"
    for title, lines in sections:
        text += f"\n== {title} ==\n" + "\n".join(lines) + "\n"
    home = str(Path.home())
    return text.replace(home, "~") if home not in ("", "/") else text
