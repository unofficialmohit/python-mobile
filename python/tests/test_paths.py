import importlib
import os
import sys
from importlib.machinery import ExtensionFileLoader, ModuleSpec, SourceFileLoader
from importlib.util import find_spec
from pathlib import Path

import pytest

from python_mobile.native_modules import FOLDER_VARIABLE
from python_mobile.paths import MODULE_LIST, PACKAGES_VARIABLE, activate


@pytest.fixture(autouse=True)
def clean_state(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", ["/stdlib"])
    monkeypatch.setattr(sys, "path_hooks", [*sys.path_hooks])
    monkeypatch.setattr(sys, "path_importer_cache", {})
    monkeypatch.setattr(sys, "modules", {**sys.modules})
    monkeypatch.setenv(FOLDER_VARIABLE, "/app/lib")


@pytest.fixture
def packages(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A folder whose compiled modules went to the library folder, next to things with the same names."""
    for name in (
        "pm_example/__init__.py",
        "pm_example/twice.py",
        "pm_example/hints/hints.pyi",
        "pm_example/plain.py",
        "pm_example/plain/data.txt",
        "pm_other/__init__.py",
        "pm_other/twice.py",
    ):
        file = tmp_path / name
        file.parent.mkdir(exist_ok=True)
        file.touch()
    names = "pm_example.twice\npm_example.hints\npm_example.only\n_pm_example"
    (tmp_path / MODULE_LIST).write_text(names, encoding="utf-8")
    monkeypatch.setenv(PACKAGES_VARIABLE, str(tmp_path))
    activate()
    return tmp_path


def spec(name: str) -> ModuleSpec:
    found = find_spec(name)
    assert found is not None
    return found


@pytest.mark.parametrize(
    "name", ["_pm_example", "pm_example.only", "pm_example.twice", "pm_example.hints"]
)
def test_compiled_modules_win(packages: Path, name: str) -> None:
    assert spec(name).origin == f"/app/lib/libpy_{name}.so"
    assert isinstance(spec(name).loader, ExtensionFileLoader)


@pytest.mark.parametrize("name", ["pm_example.plain", "pm_other.twice"])
def test_everything_else_is_found_as_usual(packages: Path, name: str) -> None:
    assert spec(name).origin == str(packages / f"{name.replace('.', '/')}.py")
    assert isinstance(spec(name).loader, SourceFileLoader)
    assert importlib.import_module(name)


def test_the_app_can_replace_a_package(
    packages: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    own = tmp_path_factory.mktemp("app")
    (own / "_pm_example.py").touch()
    sys.path.insert(0, str(own))
    assert spec("_pm_example").origin == str(own / "_pm_example.py")


def test_packages_come_last_and_only_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(PACKAGES_VARIABLE, os.pathsep.join(["/packages", str(tmp_path)]))
    hooks = [*sys.path_hooks]
    activate()
    activate()
    assert sys.path == ["/stdlib", "/packages", str(tmp_path)]
    assert sys.path_hooks == hooks  # neither folder lists compiled modules


def test_does_nothing_without_packages(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(PACKAGES_VARIABLE, raising=False)
    activate()
    assert sys.path == ["/stdlib"]
