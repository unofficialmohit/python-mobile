"""Prepares Python files for shipping inside an app, on every platform."""

import shutil
import sys
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING

from python_mobile_tools.shell import run
from python_mobile_tools.sources.download import extract, fetch

if TYPE_CHECKING:
    from python_mobile_tools.project import Project

# Parts of the standard library that can't work in an app: tests, desktop windows, installers and build files.
EXCLUDED = (
    "__pycache__",
    "build-details.json",
    "config-*",
    "ensurepip",
    "idlelib",
    "lib-dynload",
    "site-packages",
    "test",
    "tkinter",
    "turtle.py",
    "turtledemo",
)

ZIP_DATE = (1980, 1, 1, 0, 0, 0)  # the same input must give the same zip


def own_python(series: str) -> Path:
    """Return the Python that runs this. Bytecode works only in the Python series that wrote it."""
    own = f"{sys.version_info.major}.{sys.version_info.minor}"
    if own != series:
        raise RuntimeError(f"Packaging Python {series} needs Python {series}, but this is {own}.")
    return Path(sys.executable)


def write_zip(folder: Path, archive: Path) -> None:
    """Pack a folder. Uncompressed: the APK compresses it already, and Python would need its zlib module to read it."""
    archive.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_STORED) as output:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                info = zipfile.ZipInfo(path.relative_to(folder).as_posix(), ZIP_DATE)
                output.writestr(info, path.read_bytes())


def copy_standard_library(installed: Path, target: Path) -> None:
    """Add the usable part of an installed standard library to `target`.

    Call it once per architecture: they differ only in their _sysconfigdata files, whose names differ too.
    """
    shutil.copytree(installed, target, ignore=shutil.ignore_patterns(*EXCLUDED), dirs_exist_ok=True)


def add_packages(project: Project, folder: Path) -> None:
    """Add the bundled packages and python-mobile's own startup code."""
    for download in project.versions.bundled:
        extract(fetch(download, project.downloads), folder)
    shutil.copytree(
        project.runtime_package,
        folder / "python_mobile",
        ignore=shutil.ignore_patterns("__pycache__"),
    )


def compile_bytecode(
    python: Path, folder: Path, shown_as: str, *, beside_source: bool = False
) -> None:
    """Add bytecode. Apps can't write it themselves, and without it each start compiles every module again.

    Unchecked, because copying the files changes the dates that bytecode is normally compared with. `shown_as` replaces
    the path of `folder` in tracebacks. Python finds bytecode in a zip only `beside_source`.
    """
    options = ["-q", "-j", "0", "--invalidation-mode", "unchecked-hash"]
    if beside_source:
        options.append("-b")
    run([python, "-m", "compileall", *options, "-s", str(folder), "-p", shown_as, folder])
