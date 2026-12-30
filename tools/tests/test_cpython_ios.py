from pathlib import Path

import pytest

from python_mobile_tools.build import cpython_ios
from python_mobile_tools.build.cpython_ios import SLICES, CPythonBuild, Target, build
from python_mobile_tools.project import Project

TRIPLES = [target.triple for targets in SLICES.values() for target in targets]


class FakeUpstream:
    """Stands in for CPython's build script and creates the files each step would."""

    def __init__(self, project: Project, *, leaves_shared_module: bool = False) -> None:
        self.result = CPythonBuild(project.ios_build / f"Python-{project.versions.cpython.version}")
        self.leaves_shared_module = leaves_shared_module
        self.steps: list[tuple[str, ...]] = []
        self.environments: dict[str, dict[str, str]] = {}
        self.result.source.mkdir(parents=True)
        (self.result.source / "configure").touch()

    def run(self, command: list[str], *, env: dict[str, str], **_: object) -> str:
        step, *arguments = command[2:]
        self.steps.append((step, *arguments[1:2]))
        self.environments[step] = env
        if step == "make-build":
            self.create(self.result.host_python)
        elif step == "configure-host":
            folder = self.result.build_folder(self.target(arguments[1]))
            self.create(folder / "Modules" / "Setup.stdlib")
        elif step == "make-host":
            installed = self.result.installed(self.target(arguments[1]))
            self.create(installed / "Python.framework" / "Python")
            name = "math.so" if self.leaves_shared_module else "os.py"
            self.create(installed / "lib" / name)
        return ""

    @staticmethod
    def create(path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("static", encoding="utf-8")

    @staticmethod
    def target(triple: str) -> Target:
        return next(t for targets in SLICES.values() for t in targets if t.triple == triple)


def test_builds_every_target_statically(project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    upstream = FakeUpstream(project)
    monkeypatch.setattr(cpython_ios, "run", upstream.run)
    result = build(project)

    assert upstream.steps[:2] == [("configure-build",), ("make-build",)]
    assert [arguments for step, *arguments in upstream.steps if step == "make-host"] == [
        [triple] for triple in TRIPLES
    ]
    assert upstream.environments["configure-host"]["MODULE_BUILDTYPE"] == "static"
    assert "MODULE_BUILDTYPE" not in upstream.environments["make-build"]
    assert upstream.environments["make-host"]["MAKEFLAGS"].startswith("LIBHACL_HMAC_OBJS=")
    for target in (upstream.target(triple) for triple in TRIPLES):
        setup = result.build_folder(target) / "Modules" / "Setup.local"
        assert setup.read_text(encoding="utf-8") == "static"


def test_finished_targets_are_kept(project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    upstream = FakeUpstream(project)
    monkeypatch.setattr(cpython_ios, "run", upstream.run)
    build(project)
    upstream.steps.clear()
    build(project)
    assert upstream.steps == []


def test_refuses_a_module_outside_the_binary(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    upstream = FakeUpstream(project, leaves_shared_module=True)
    monkeypatch.setattr(cpython_ios, "run", upstream.run)
    with pytest.raises(RuntimeError, match=r"not linked statically: \['math\.so'\]"):
        build(project)
