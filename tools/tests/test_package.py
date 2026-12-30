import plistlib
import zipfile
from pathlib import Path

import pytest

from python_mobile_tools.build.cpython_ios import SLICES, CPythonBuild
from python_mobile_tools.package import framework, library, privacy, python_framework
from python_mobile_tools.project import Download, Project
from python_mobile_tools.sources.download import sha256

SIMULATOR = SLICES["ios-arm64_x86_64-simulator"]


@pytest.fixture
def build(project: Project) -> CPythonBuild:
    """An installed CPython with one file of every kind that matters to packaging."""
    result = CPythonBuild(project.ios_build / "Python")
    resources = result.source / "Platforms" / "Apple" / "iOS" / "Resources"
    write(resources / "pyconfig.h", "dispatch")
    for targets in SLICES.values():
        for target in targets:
            installed = result.installed(target)
            write(installed / "Python.framework" / "Python", "binary")
            write(installed / "Python.framework" / "Headers" / "pyconfig.h", target.arch)
            library = installed / "lib" / "python3.15"
            for name in ("os.py", "test/test_os.py", "tkinter/__init__.py", "json/tool.py"):
                write(library / name, "")
            write(library / "config-3.15-ios" / "libpython3.15.a", "")
            write(library / f"_sysconfigdata__ios_{target.multiarch}.py", "")
    return result


@pytest.fixture
def commands(project: Project, monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """Record the Apple tools instead of running them, and serve a small wheel for every download."""
    seen: list[list[str]] = []

    def run(command: list[object], **_: object) -> str:
        arguments = [str(part) for part in command]
        seen.append(arguments)
        if arguments[0] == "lipo":
            write(Path(arguments[3]), "binary")
        if arguments[0] == "xcodebuild":
            index = Path(arguments[-1]) / "Info.plist"
            write(index, plistlib.dumps({"AvailableLibraries": []}).decode())
        if "nm" in arguments:
            return "  _fstat\n  _mach_absolute_time\n  _write\n"
        return "   minos 13.0\n" if "vtool" in arguments else ""

    def fetch(download: Download, folder: Path) -> Path:
        path = folder / f"{download.name}.whl"
        folder.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path, "w") as wheel:
            wheel.writestr(f"{download.name}/__init__.py", "")
        return path

    write(project.runtime_package / "startup.py", "")
    monkeypatch.setattr(framework, "run", run)
    monkeypatch.setattr(python_framework, "run", run)
    monkeypatch.setattr(library, "run", run)
    monkeypatch.setattr(privacy, "run", run)
    monkeypatch.setattr(library, "fetch", fetch)
    return seen


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_framework_carries_its_library(
    project: Project, build: CPythonBuild, commands: list[list[str]]
) -> None:
    output = python_framework.package(project, build)
    packaged = project.ios_build / "staging" / "ios-arm64_x86_64-simulator" / "Python.framework"
    packed = packaged / "lib" / "python3.15"

    assert (packed / "os.py").is_file()
    assert (packed / "json" / "tool.py").is_file()
    assert {path.name for path in packed.glob("_sysconfigdata*")} == {
        f"_sysconfigdata__ios_{target.multiarch}.py" for target in SIMULATOR
    }
    assert {path.name for path in (packed / "site-packages").iterdir()} == {
        "certifi",
        "tzdata",
        "python_mobile",
        "sitecustomize.py",
    }
    for left_out in ("test", "tkinter", "config-3.15-ios"):
        assert not (packed / left_out).exists()
    assert (packaged / "Headers" / "pyconfig.h").read_text(encoding="utf-8") == "dispatch"
    assert (packaged / "Headers" / "pyconfig-x86_64.h").read_text(encoding="utf-8") == "x86_64"
    assert commands[-1][:2] == ["xcodebuild", "-create-xcframework"]
    assert commands[-1][-1] == str(output)


def test_info_plist_matches_the_binary(
    project: Project, build: CPythonBuild, commands: list[list[str]]
) -> None:
    python_framework.package(project, build)
    for slice_name, platform in framework.PLATFORMS.items():
        packaged = project.ios_build / "staging" / slice_name / "Python.framework"
        info = plistlib.loads((packaged / "Info.plist").read_bytes())
        assert info["CFBundleSupportedPlatforms"] == [platform]
        assert info["MinimumOSVersion"] == "13.0"
        assert info["CFBundleShortVersionString"] == project.versions.cpython.version
        privacy_manifest = plistlib.loads((packaged / "PrivacyInfo.xcprivacy").read_bytes())
        assert privacy_manifest["NSPrivacyTracking"] is False
        assert [
            entry["NSPrivacyAccessedAPIType"]
            for entry in privacy_manifest["NSPrivacyAccessedAPITypes"]
        ] == [privacy.FILE_TIMESTAMP, privacy.SYSTEM_BOOT_TIME]


def test_refuses_text_that_apple_rejects(
    project: Project, build: CPythonBuild, commands: list[list[str]]
) -> None:
    installed = build.installed(SLICES["ios-arm64"][0]) / "lib" / "python3.15"
    write(installed / "urllib" / "parse.py", "schemes = ['itms-services']")
    with pytest.raises(RuntimeError, match="which Apple rejects"):
        python_framework.package(project, build)


def test_binary_without_platform(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(framework, "run", lambda _: "")
    with pytest.raises(ValueError, match="does not say"):
        framework.minimum_os(Path("Python"))


def test_hash_of_a_file(tmp_path: Path) -> None:
    (tmp_path / "x").write_bytes(b"")
    assert sha256(tmp_path / "x").startswith("e3b0c442")
