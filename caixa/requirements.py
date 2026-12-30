"""The Python packages Caixa imports, and whether the Python running it has them.

`REQUIRED` and `OPTIONAL` map each third-party module Caixa imports to the package that brings it
(a test holds them to `pyproject.toml`). `check` stops a task before it starts when a required one
is missing, naming the command that installs it for *this* Python: a package installed with
another Python's `pip` is invisible to Caixa, and an import found missing an hour in loses the
hour.
"""

from __future__ import annotations

import importlib.metadata
import importlib.util
import shlex
import sys
from pathlib import Path
from typing import Optional, Sequence

from caixa.collectors.inputs import InputError

CHECKOUT = Path(__file__).resolve().parents[1]
#: Module → package, for those Caixa cannot work without.
REQUIRED = {"jinja2": "jinja2", "markupsafe": "markupsafe", "numpy": "numpy", "pymupdf": "pymupdf",
            "PIL": "pillow", "pillow_heif": "pillow-heif",  # (the social pictures)
            "markdown_it": "markdown-it-py", "mdit_py_plugins": "mdit-py-plugins", "nh3": "nh3", "yaml": "pyyaml"}  # (notes)
#: The tools developed in this repository, installed from the checkout: another project may have the
#: name of one on PyPI (Chattr's is taken).
OWN = {"chattr": "tools/chattr", "qfoto": "tools/qfoto", "qaudio": "tools/qaudio", "qvideo": "tools/qvideo"}
#: Module → package, for those Caixa works without, with less (`pip install "caixa[ocr]"`).
OPTIONAL = {"ocrmypdf": "ocrmypdf", "pikepdf": "pikepdf"}
#: What each optional package is for.
PURPOSE = {
    "ocrmypdf": "making scanned PDFs searchable",
    "pikepdf": "a second check of every OCR'd PDF",
}


def _found(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def place(module: str) -> Optional[Path]:
    """The folder a module is imported from."""
    found = importlib.util.find_spec(module) if _found(module) else None
    return Path(found.origin).resolve().parent if found and found.origin else None


def _elsewhere(module: str) -> Optional[Path]:
    """Where one of our own tools is, when it is not the one of this checkout: it may be older than this Caixa needs."""
    ours, at = CHECKOUT / OWN[module], place(module)
    return at if at is not None and ours.is_dir() and ours not in at.parents else None


def version(module: str) -> Optional[str]:
    """The installed version of the package bringing `module`, or None when it is missing."""
    if not _found(module):
        return None
    package = REQUIRED.get(module) or OPTIONAL.get(module) or module
    try:
        return importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        return "installed"


def install_command(modules: Sequence[str]) -> str:
    packages = [
        f"-e {shlex.quote(str(CHECKOUT / OWN[m]))}" if m in OWN else REQUIRED.get(m) or OPTIONAL.get(m) or m
        for m in modules
    ]
    return f"{sys.executable} -m pip install {' '.join(packages)}"


def missing(modules: Sequence[str] = tuple(REQUIRED)) -> list[str]:
    return [module for module in modules if not _found(module)]


def check(task: str, modules: Sequence[str] = tuple(REQUIRED)) -> None:
    """Raise `InputError` when a module `task` needs cannot be imported by this Python."""
    absent = missing(modules)
    if not absent:
        return
    raise InputError(
        f"Caixa cannot {task}: {', '.join(absent)} "
        f"{'is' if len(absent) == 1 else 'are'} missing from the Python it runs on.",
        [
            f"Install with: {install_command(absent)}",
            "or run tools/install.sh again from Caixa's folder.",
        ],
    )


def report() -> list[str]:
    """Lines for `caixa doctor`: each required package and its version, then the optional ones."""
    lines = []
    for module in OWN:
        found = version(module)
        lines.append(f"{module} {found}" if found else f"{module}: missing ({install_command([module])})")
        if found and (at := _elsewhere(module)):
            lines[-1] += f": not the one of this Caixa, but {at} (put it right with: {install_command([module])})"
    for module in REQUIRED:
        found = version(module)
        lines.append(
            f"{module} {found}" if found else f"{module}: missing ({install_command([module])})"
        )
    for module in OPTIONAL:
        found = version(module)
        state = found if found else "not installed"
        lines.append(f"{module} {state} (optional: {PURPOSE[module]})")
    return lines


__all__ = ["OPTIONAL", "OWN", "REQUIRED", "check", "install_command", "missing", "report", "version"]
