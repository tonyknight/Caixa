"""qaudio began as qfoto, and each carries its own copy of what is about neither photos nor audio.

These files are the same but for the tool's name. When one is corrected, the other has to be too.
"""

from __future__ import annotations

from pathlib import Path

import pytest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
SAME = ("words.py", "files.py", "log.py", "lock.py", "database.py")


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
