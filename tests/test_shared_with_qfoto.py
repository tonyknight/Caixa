"""qaudio began as qfoto, and qvideo as qaudio. Each carries its own copy of what is about neither photos, audio nor video.

These files are the same but for the tool's name. When one is corrected, the others have to be too.
"""

from __future__ import annotations

from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
SAME = ("words.py", "files.py", "log.py", "lock.py", "database.py")
#: The same in qaudio and qvideo.
SAME_IN_QVIDEO = ("errors.py", "words.py", "files.py", "log.py", "lock.py", "parallel.py", "helper.py", "database.py", "library.py", "running.py")


def as_qaudio(text: str) -> str:
    return text.replace("qfoto", "qaudio").replace("Qfoto", "Qaudio").replace("library", "vault")


@pytest.mark.parametrize("name", SAME)
def test_it_is_the_same_in_both(name: str) -> None:
    qfoto = (TOOLS / "qfoto" / "src" / "qfoto" / name).read_text(encoding="utf-8")
    qaudio = (TOOLS / "qaudio" / "src" / "qaudio" / name).read_text(encoding="utf-8")
    assert qaudio == as_qaudio(qfoto), (
        f"{name} is no longer the same in qfoto and qaudio. What was corrected in one belongs in the "
        "other; if they have to differ from now on, take it out of SAME."
    )


def as_qvideo(text: str) -> str:
    return text.replace("qaudio", "qvideo").replace("Qaudio", "Qvideo").replace("QAUDIO", "QVIDEO")


@pytest.mark.parametrize("name", SAME_IN_QVIDEO)
def test_it_is_the_same_in_qvideo(name: str) -> None:
    qaudio = (TOOLS / "qaudio" / "src" / "qaudio" / name).read_text(encoding="utf-8")
    qvideo = (TOOLS / "qvideo" / "src" / "qvideo" / name).read_text(encoding="utf-8")
    assert qvideo == as_qvideo(qaudio), (
        f"{name} is no longer the same in qaudio and qvideo. What was corrected in one belongs in the "
        "other; if they have to differ from now on, take it out of SAME_IN_QVIDEO."
    )
