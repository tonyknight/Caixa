"""What the tools have in common: some files of their code, and one run of all their tests.

qaudio began as qfoto, and qvideo as qaudio. Each carries its own copy of what is about neither photos, audio nor video.

These files are the same but for the tool's name. When one is corrected, the others have to be too.
"""

from __future__ import annotations

import ast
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


def test_no_test_gets_the_helper_of_another_tool() -> None:
    """Caixa runs all the tests together, and a bare name is then the first module of that name, whosever it is."""
    first: dict[str, Path] = {}
    folders = [TOOLS / tool / "tests" for tool in ("chattr", "qfoto", "qaudio", "qvideo")]
    for folder in folders:
        for file in folder.glob("*.py"):
            first.setdefault(file.stem, folder)
    wrong = []
    for folder in folders:
        for file in folder.glob("*.py"):
            for one in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
                names = [one.module] if isinstance(one, ast.ImportFrom) else [a.name for a in one.names] if isinstance(one, ast.Import) else []  # fmt: skip
                wrong += [f"{folder.parent.name}/{file.name}: {name}" for name in names
                          if name and (folder / f"{name}.py").exists() and first[name] != folder]  # fmt: skip
    assert not wrong, "give what is shared between tests a file of a name that no other tool has"
