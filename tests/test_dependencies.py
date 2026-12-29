"""Every package Caixa imports is declared (ticket 20261125-04).

numpy was imported by validation, embeddings, search and Ask but declared nowhere, so a fresh
install could not import a scanned PDF. This test reads every import in `caixa/`, including those
inside functions, and checks each third-party one against `pyproject.toml` and
`caixa.requirements`.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import pytest

from caixa import requirements
from caixa.collectors.inputs import InputError

tomllib = pytest.importorskip("tomllib")

ROOT = Path(__file__).resolve().parents[1]
FIRST_PARTY = {"caixa", "chattr", "qfoto", "qaudio", "qvideo", "__future__"}


def _project() -> dict:
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]


def _names(specs: list[str]) -> set[str]:
    return {re.split(r"[<>=!~\[; ]", spec, maxsplit=1)[0].strip().lower() for spec in specs}


def _guarded(node: ast.Try) -> bool:
    for handler in node.handlers:
        caught = handler.type
        names = caught.elts if isinstance(caught, ast.Tuple) else [caught]
        if any(
            isinstance(n, ast.Name) and n.id in ("ImportError", "ModuleNotFoundError")
            for n in names
        ):
            return True
    return False


def _imports() -> dict[str, dict[Path, bool]]:
    """Each third-party module: the files importing it, and whether one import there is guarded
    by `except ImportError`."""
    found: dict[str, dict[Path, bool]] = {}
    for path in sorted((ROOT / "caixa").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        guarded_nodes = {
            id(inner)
            for node in ast.walk(tree)
            if isinstance(node, ast.Try) and _guarded(node)
            for statement in node.body
            for inner in ast.walk(statement)
        }
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                modules = [node.module]
            else:
                continue
            for module in modules:
                top = module.split(".")[0]
                if top in sys.stdlib_module_names or top in FIRST_PARTY:
                    continue
                files = found.setdefault(top, {})
                files[path] = files.get(path, False) or id(node) in guarded_nodes
    return found


def test_numpy_is_a_dependency() -> None:
    assert "numpy" in _names(_project()["dependencies"])


def test_every_third_party_import_is_known_to_caixa() -> None:
    known = set(requirements.REQUIRED) | set(requirements.OPTIONAL)
    unknown = sorted(set(_imports()) - known)
    assert not unknown, f"imported but not in caixa.requirements: {unknown}"


def test_required_packages_are_dependencies() -> None:
    declared = _names(_project()["dependencies"])
    missing = sorted(d for d in requirements.REQUIRED.values() if d.lower() not in declared)
    assert not missing, f"required but not in [project] dependencies: {missing}"


def test_optional_packages_are_in_an_extra_and_imported_with_care() -> None:
    extras = set().union(*(_names(specs) for specs in _project()["optional-dependencies"].values()))
    imports = _imports()
    for module, distribution in requirements.OPTIONAL.items():
        assert distribution.lower() in extras, f"{distribution} is in no extra"
        for path, guarded in imports.get(module, {}).items():
            assert guarded, f"{path.name} never imports {module} under `except ImportError`"


@pytest.mark.parametrize("tool", ["chattr", "qfoto", "qaudio", "qvideo"])
def test_the_tools_developed_here_are_installed_from_here(tool: str) -> None:
    """Both are named in Caixa's dependencies, so an install that did not take them from this
    checkout would look on PyPI, where Chattr's name is another project's."""
    assert tool in _names(_project()["dependencies"])
    assert f'-e "$ROOT/tools/{tool}"' in (ROOT / "tools" / "install.sh").read_text(encoding="utf-8")
    assert f"-e tools/{tool} " in (ROOT / "README.md").read_text(encoding="utf-8")


def test_a_tool_that_is_missing_is_installed_from_the_checkout(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(requirements, "_found", lambda module: module != "qfoto")
    with pytest.raises(InputError) as said:
        requirements.check("import photos", ["qfoto"])
    assert "Caixa cannot import photos: qfoto is missing" in str(said.value)
    assert f"-e {ROOT / 'tools' / 'qfoto'}" in str(said.value) and "pip install qfoto" not in str(said.value)


def test_a_tool_that_is_not_the_one_of_this_checkout_is_named(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Such as that of a checkout of its own, installed for the same Python: it may be older than this Caixa needs."""
    assert not [line for line in requirements.report() if "not the one" in line]
    other = tmp_path / "qaudio" / "src" / "qaudio" / "__init__.py"
    other.parent.mkdir(parents=True)
    other.write_text("")
    where = requirements.place
    monkeypatch.setattr(requirements, "place", lambda module: other.parent if module == "qaudio" else where(module))
    (line,) = [line for line in requirements.report() if "not the one" in line]
    assert line.startswith("qaudio ") and str(other.parent) in line
    assert requirements.install_command(["qaudio"]) in line
