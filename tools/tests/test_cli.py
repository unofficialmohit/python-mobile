import pytest

from python_mobile_tools import cli
from python_mobile_tools.build import cpython_android, cpython_ios, own_packages
from python_mobile_tools.package import (
    android_library,
    python_android,
    python_framework,
)
from python_mobile_tools.project import Project
from python_mobile_tools.verify import android_emulator, ios_simulator
from python_mobile_tools.verify.results import Outcome


@pytest.fixture(autouse=True)
def inside_project(project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(project.root)


def test_render_check_fails_until_rendered() -> None:
    assert cli.main(["render", "--check"]) == 1
    assert cli.main(["render"]) == 0
    assert cli.main(["render", "--check"]) == 0


@pytest.mark.parametrize(
    ("results", "code"),
    [
        ([Outcome("a", ok=True, detail="")], 0),
        ([Outcome("a", ok=True, detail=""), Outcome("b", ok=False, detail="")], 1),
        ([], 1),
    ],
)
def test_verify_exit_code(
    results: list[Outcome], code: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ios_simulator, "verify", lambda *_: results)
    monkeypatch.setattr(android_emulator, "verify", lambda _: results)
    assert cli.main(["verify-ios", "spm"]) == code
    assert cli.main(["verify-android"]) == code


def test_build_packages_what_it_compiled(monkeypatch: pytest.MonkeyPatch) -> None:
    packaged: list[object] = []
    monkeypatch.setattr(cpython_ios, "build", lambda _: "compiled")
    monkeypatch.setattr(python_framework, "package", lambda _, build: packaged.append(build))
    assert cli.main(["build-ios"]) == 0
    assert packaged == ["compiled"]


def test_android_library_is_built_around_the_packaged_python(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    steps: list[object] = []
    monkeypatch.setattr(cpython_android, "prefixes", lambda _: "prefixes")
    monkeypatch.setattr(python_android, "package", lambda _, prefixes: steps.append(prefixes))
    monkeypatch.setattr(android_library, "gradle", lambda *tasks, **_: steps.append(len(tasks)))
    monkeypatch.setattr(android_library, "run", lambda command: steps.append(command[1]))
    monkeypatch.setattr(android_library, "check_jvm", lambda _: steps.append("jvm"))
    assert cli.main(["build-android"]) == 0
    assert steps == ["prefixes", 3, "jvm", "build"]


def test_build_packages_command(monkeypatch: pytest.MonkeyPatch) -> None:
    platforms: list[str] = []
    monkeypatch.setattr(own_packages, "build", lambda _, platform: platforms.append(platform))
    assert cli.main(["build-packages", "ios"]) == 0
    assert platforms == ["ios"]


def test_kotlin_tests_command(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[Project] = []
    monkeypatch.setattr(android_emulator, "run_kotlin_tests", calls.append)
    assert cli.main(["test-kotlin"]) == 0
    assert len(calls) == 1


def test_swift_tests_run_from_the_repository(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    commands: list[list[str]] = []

    def run(command: list[str], **_: object) -> str:
        commands.append(command)
        return ""

    monkeypatch.setattr(ios_simulator, "booted_simulator", lambda: "ID")
    monkeypatch.setattr(ios_simulator, "run", run)
    assert cli.main(["test-swift"]) == 0
    assert commands[0][:2] == ["xcodebuild", "test"]
    assert "platform=iOS Simulator,id=ID" in commands[0]
