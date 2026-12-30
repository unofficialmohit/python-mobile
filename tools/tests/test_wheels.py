import shutil
import tarfile
import zipfile
from pathlib import Path

import pytest

from python_mobile_tools.android_sdk import PACKAGES_NDK
from python_mobile_tools.build import wheels
from python_mobile_tools.project import Download, Project
from python_mobile_tools.recipes import TARGETS, Recipe

PHONE, SIMULATOR, _, ANDROID, _ = TARGETS

RECIPE = """\
[package]
version = "1.0"
url = "https://example.com/example-1.0.tar.gz"
sha256 = "0"

[[download]]
name = "libexample"
url = "https://example.com/libexample.tar.gz"
sha256 = "0"

[[required-symbol]]
target = "ios_arm64_iphoneos"
name = "_needed"
"""


@pytest.fixture
def recipe(project: Project) -> Recipe:
    folder = project.packages / "example"
    folder.mkdir(parents=True)
    (folder / "recipe.toml").write_text(RECIPE, encoding="utf-8")
    return Recipe.load(folder / "recipe.toml")


class FakeTools:
    """Stands in for cibuildwheel and the other programs, and remembers how they were started."""

    symbols = "T _needed"
    creates_wheel = True

    def __init__(self) -> None:
        self.commands: list[list[str]] = []
        self.environment: dict[str, str] = {}

    def run(self, command: list[object], **options: object) -> str:
        arguments = [str(part) for part in command]
        self.commands.append(arguments)
        if "--output-dir" in arguments:
            self.environment = options["env"]  # type: ignore[assignment]
            if self.creates_wheel:
                folder = Path(arguments[arguments.index("--output-dir") + 1])
                folder.mkdir()
                with zipfile.ZipFile(folder / "example-1.0-cp315-cp315-any.whl", "w") as wheel:
                    wheel.writestr("example.so", "")
        return self.symbols if "nm" in arguments else ""


@pytest.fixture
def tools(project: Project, monkeypatch: pytest.MonkeyPatch) -> FakeTools:
    def fetch(download: Download, folder: Path) -> Path:
        content = folder / "content" / download.name
        content.mkdir(parents=True, exist_ok=True)
        (content / "pyproject.toml").write_text(
            '[build-system]\nrequires = ["setuptools"]\n', encoding="utf-8"
        )
        with tarfile.open(folder / download.filename, "w:gz") as archive:
            archive.add(content, download.name)
        return folder / download.filename

    fake = FakeTools()
    sdk = project.root / "sdk"
    (sdk / "ndk" / PACKAGES_NDK).mkdir(parents=True)
    (sdk / "ndk" / PACKAGES_NDK / "package.xml").touch()
    monkeypatch.setenv("ANDROID_HOME", str(sdk))
    monkeypatch.setattr(wheels, "fetch", fetch)
    monkeypatch.setattr(wheels, "run", fake.run)
    monkeypatch.setattr(shutil, "which", lambda name: f"/bin/{name}")
    return fake


def test_compiles_once(project: Project, recipe: Recipe, tools: FakeTools) -> None:
    wheel = wheels.build(project, recipe, ANDROID)
    assert wheel.parent.parent == project.wheels / "android_arm64_v8a"
    count = len(tools.commands)
    assert wheels.build(project, recipe, ANDROID) == wheel
    assert len(tools.commands) == count


def test_compiles_again_after_a_change(project: Project, recipe: Recipe, tools: FakeTools) -> None:
    first = wheels.build(project, recipe, ANDROID)
    (recipe.folder / "fix.patch").write_text("--- a\n+++ b\n", encoding="utf-8")
    assert wheels.build(project, recipe, ANDROID) != first
    assert any(command[0] == "patch" for command in tools.commands)


def test_the_shared_script_counts_only_where_it_is_used(
    project: Project, recipe: Recipe, tools: FakeTools
) -> None:
    script = project.packages / "c_libraries.sh"
    script.write_text("# first", encoding="utf-8")
    first = wheels.build(project, recipe, ANDROID)
    script.write_text("# second", encoding="utf-8")
    assert wheels.build(project, recipe, ANDROID) == first

    (recipe.folder / "before_build.sh").touch()
    second = wheels.build(project, recipe, ANDROID)
    script.write_text("# third", encoding="utf-8")
    assert wheels.build(project, recipe, ANDROID) != second


def test_android_settings(project: Project, recipe: Recipe, tools: FakeTools) -> None:
    (recipe.folder / "before_build.sh").touch()
    wheels.build(project, recipe, ANDROID)
    assert tools.environment["ANDROID_HOME"] == str(project.root / "sdk")
    assert tools.environment["CIBW_BEFORE_BUILD"] == f"sh {recipe.folder / 'before_build.sh'}"
    assert "CMAKE_TOOLCHAIN_FILE" not in tools.environment
    assert tools.commands[-1][3:5] == ["--only", "cp315-android_arm64_v8a"]


def test_ios_settings(
    project: Project, recipe: Recipe, tools: FakeTools, monkeypatch: pytest.MonkeyPatch
) -> None:
    contents: list[str] = []
    original = tools.run

    def run(command: list[object], **options: object) -> str:
        output = original(command, **options)
        if "--output-dir" in command:
            toolchain = Path(tools.environment["CMAKE_TOOLCHAIN_FILE"])
            contents.append(toolchain.read_text(encoding="utf-8"))
        return output

    monkeypatch.setattr(wheels, "run", run)
    wheels.build(project, recipe, SIMULATOR)
    assert "CMAKE_OSX_SYSROOT iphonesimulator" in contents[0]
    assert "CMAKE_OSX_ARCHITECTURES arm64 " in contents[0]
    assert tools.environment["CARGO_BUILD_TARGET"] == "aarch64-apple-ios-sim"
    assert "ios-arm64_x86_64-simulator/lib-arm64" in tools.environment["PYO3_CROSS_LIB_DIR"]
    assert "uv pip install" in tools.environment["CIBW_BEFORE_BUILD"]


def test_refuses_a_wheel_without_a_required_symbol(
    project: Project, recipe: Recipe, tools: FakeTools
) -> None:
    tools.symbols = "T _other"
    with pytest.raises(RuntimeError, match=r"example for ios_arm64_iphoneos lacks \['_needed'\]"):
        wheels.build(project, recipe, PHONE)
    wheels.build(project, recipe, SIMULATOR)  # needs it only on a real phone


def test_notices_a_missing_wheel(project: Project, recipe: Recipe, tools: FakeTools) -> None:
    tools.creates_wheel = False
    with pytest.raises(RuntimeError, match="created no wheel"):
        wheels.build(project, recipe, ANDROID)


def test_needs_uv(
    project: Project, recipe: Recipe, tools: FakeTools, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(shutil, "which", lambda _: None)
    with pytest.raises(FileNotFoundError, match="uv is not on the PATH"):
        wheels.build(project, recipe, PHONE)
