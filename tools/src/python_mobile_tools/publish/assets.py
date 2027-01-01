"""Collects the files that a release publishes in build/release, from what the other commands have built.

- `files`: for the page of the release on GitHub. iOS apps and our own packages for both platforms come from there.
  It also has the Android library and its Gradle plugin, for builds that can't get them from Maven Central.
- `maven`: the Android library and its Gradle plugin, for Maven Central.
- `pypi`: the command `python-mobile`, for PyPI.
"""

import logging
import shutil
from pathlib import Path
from typing import TYPE_CHECKING
from zipfile import ZIP_DEFLATED, ZipFile

from python_mobile_tools.lockfile import uv
from python_mobile_tools.own_builds import OwnBuilds, index_name
from python_mobile_tools.shell import run
from python_mobile_tools.sources.download import sha256

if TYPE_CHECKING:
    from python_mobile_tools.project import Project

log = logging.getLogger(__name__)

FOR_SPM = "Python.xcframework.zip"
FOR_COCOAPODS = "python-mobile-cocoapods.zip"
ZIP_FILES = (FOR_SPM, FOR_COCOAPODS)

XCFRAMEWORK = "build/ios/artifacts/Python.xcframework"
POD_CONTENTS = ("LICENSE", "native/CPythonRuntime", "ios/Sources/PythonMobile", XCFRAMEWORK)

MAVEN_GROUP = "io/github/unofficialmohit"
PLUGIN_ID = "io.github.unofficialmohit.python-mobile"
ANDROID_LIBRARY = "python-mobile/{version}/python-mobile-{version}"
GRADLE_PLUGIN = "python-mobile-gradle-plugin/{version}/python-mobile-gradle-plugin-{version}"
# Gradle reads in a .module file what the other one needs
FOR_GRADLE = (
    f"{ANDROID_LIBRARY}.aar",
    f"{ANDROID_LIBRARY}.module",
    f"{GRADLE_PLUGIN}.jar",
    f"{GRADLE_PLUGIN}.module",
)
MAVEN_FILES = (
    *FOR_GRADLE,
    f"python-mobile/{PLUGIN_ID}.gradle.plugin/{{version}}/{PLUGIN_ID}.gradle.plugin-{{version}}.pom",
)


def pack_ios(project: Project) -> None:
    """Collect the files for iOS apps."""
    files = project.release / "files"
    files.mkdir(parents=True, exist_ok=True)
    _zip(files / FOR_SPM, project.ios_artifacts, "Python.xcframework")
    _zip(files / FOR_COCOAPODS, project.root, *POD_CONTENTS)
    _copy_own_packages(project, "ios")


def pack_android(project: Project) -> None:
    """Collect the files for Android apps."""
    built = project.root / "build" / "maven"
    version = project.versions.library
    for example in MAVEN_FILES:
        folder = (Path(MAVEN_GROUP) / example.format(version=version)).parent
        shutil.copytree(built / folder, project.release / "maven" / folder, dirs_exist_ok=True)
    _copy_own_packages(project, "android")
    for name in FOR_GRADLE:
        shutil.copy(built / MAVEN_GROUP / name.format(version=version), project.release / "files")


def pack_tools(project: Project) -> None:
    """Build the command that app developers install."""
    output = project.release / "pypi"
    shutil.rmtree(output, ignore_errors=True)
    run([uv(), "build", "--quiet", "--out-dir", output, project.root / "tools"])
    (output / ".gitignore").unlink(missing_ok=True)


def zip_hashes(project: Project) -> dict[str, str]:
    """Return the hashes of the files that the manifests for iOS name."""
    return {name: sha256(project.release / "files" / name) for name in ZIP_FILES}


def check_complete(project: Project) -> None:
    """Refuse a release that lacks a file, because nobody can add one later."""
    version = project.versions.library
    for_gradle = [Path(name.format(version=version)).name for name in FOR_GRADLE]
    expected = [project.release / "files" / name for name in (*ZIP_FILES, *for_gradle)]
    expected += [
        project.release / "maven" / MAVEN_GROUP / name.format(version=version)
        for name in MAVEN_FILES
    ]
    expected += [
        project.release / "pypi" / f"python_mobile_tools-{version}{end}"
        for end in ("-py3-none-any.whl", ".tar.gz")
    ]
    missing = [path for path in expected if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"The release has no {', '.join(path.name for path in missing)}.")
    for platform in ("ios", "android"):
        for file, digest in _own_packages(project, project.release / "files", platform):
            if sha256(file) != digest:
                raise RuntimeError(f"{file} isn't the file that the index describes.")


def _own_packages(project: Project, folder: Path, platform: str) -> list[tuple[Path, str]]:
    own = OwnBuilds.load(str(folder), platform, project.versions.python_series)
    return [(folder / name, digest) for name, digest in own.files.values()]


def _copy_own_packages(project: Project, platform: str) -> None:
    files = project.release / "files"
    files.mkdir(parents=True, exist_ok=True)
    shutil.copy(project.own_packages / index_name(platform), files)
    for wheel, _ in _own_packages(project, project.own_packages, platform):
        shutil.copy(wheel, files)


def _zip(target: Path, folder: Path, *names: str) -> None:
    """Pack files and folders, which are named by their paths in `folder`."""
    with ZipFile(target, "w", ZIP_DEFLATED, strict_timestamps=False) as archive:
        for name in names:
            source = folder / name
            for path in sorted(source.rglob("*")) if source.is_dir() else [source]:
                if path.is_symlink():
                    raise RuntimeError(f"{path} is a link, which the zip file would lose.")
                if path.is_file():
                    archive.write(path, path.relative_to(folder))
    log.info("Created %s, %.0f MB", target, target.stat().st_size / 1e6)
