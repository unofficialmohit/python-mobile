"""Unpacks wheels into one folder, without what the app leaves out, and finds the compiled code in it."""

import csv
import logging
import shutil
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from python_mobile_tools.sources.download import extract

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable
    from pathlib import Path

log = logging.getLogger(__name__)

METADATA = ".dist-info"


@dataclass(frozen=True)
class Selection:
    """What an app takes from its packages."""

    exclude: tuple[str, ...] = ()
    """Patterns for files and folders to leave out, such as `**/tests`, seen from the folder with all packages."""
    sources: bool = True
    """Whether to keep the .py files next to their bytecode."""

    def __post_init__(self) -> None:
        for pattern in self.exclude:
            path = PurePosixPath(pattern)
            if not path.parts or path.is_absolute() or ".." in path.parts or "\\" in pattern:
                raise RuntimeError(
                    f"{pattern!r} can't be excluded. Name files or folders as your code imports them, "
                    "with / between them, such as: twisted/conch or **/tests"
                )


EVERYTHING = Selection()


@dataclass(frozen=True)
class SitePackages:
    """The unpacked packages for one target."""

    folder: Path
    modules: dict[str, Path]
    """Compiled modules by their full name."""
    libraries: tuple[Path, ...]
    """Compiled code that isn't a module, which some modules bring along."""
    unused: frozenset[str] = frozenset()
    """Patterns that matched nothing."""


def unpack(wheels: Iterable[Path], folder: Path, exclude: Collection[str] = ()) -> SitePackages:
    """Install wheels into an empty folder, without the files and folders that match a pattern."""
    shutil.rmtree(folder, ignore_errors=True)
    for wheel in wheels:
        extract(wheel, folder)
    _place_data(folder)
    # static libraries are for compiling other packages, and the App Store refuses apps that contain one
    for library in list(folder.rglob("*.a")):
        library.unlink()
    unused = _leave_out(folder, exclude)

    compiled = sorted(folder.rglob("*.so"))
    # tools that repair wheels put shared libraries into <package>.libs
    libraries = tuple(path for path in compiled if path.parent.suffix == ".libs")
    modules = {_module_name(folder, path): path for path in compiled if path not in libraries}
    return SitePackages(folder, modules, libraries, unused)


def warn_about_unused(contents: Iterable[SitePackages]) -> None:
    """Name the patterns that matched nothing on any device, because they are probably misspelt."""
    for pattern in sorted(frozenset.intersection(*(content.unused for content in contents))):
        log.warning("warning: %r in `exclude` matches nothing in the Python packages.", pattern)


def _leave_out(folder: Path, patterns: Collection[str]) -> frozenset[str]:
    """Delete what matches a pattern, and return the patterns that match nothing.

    A package's metadata stays as long as anything else of the package does: others ask it for the version, and it
    holds the licence. When all of a package is gone, its metadata goes too, so that nobody takes it for installed.
    """
    if not patterns:
        return frozenset()
    installed = {
        metadata: files
        for metadata in folder.glob(f"*{METADATA}")
        if (files := _files_of(metadata))
    }
    # all searches come first, because one pattern can match something inside of another's folder
    found = {
        pattern: [
            path
            # asking for the case makes it the same on every computer
            for path in folder.glob(pattern, case_sensitive=True)
            if path != folder and not path.relative_to(folder).parts[0].endswith(METADATA)
        ]
        for pattern in patterns
    }
    for path in {path for paths in found.values() for path in paths}:
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)  # it may have been in a folder that is gone already
    for metadata, files in installed.items():
        if not any(file.exists() for file in files):
            shutil.rmtree(metadata)
    return frozenset(pattern for pattern, paths in found.items() if not paths)


def _files_of(metadata: Path) -> list[Path]:
    """Return the files that a package has besides its metadata."""
    record = metadata / "RECORD"
    if not record.is_file():
        return []
    with record.open(encoding="utf-8", newline="") as file:
        names = [PurePosixPath(row[0]) for row in csv.reader(file) if row]
    files = []
    for name in names:
        top, *rest = name.parts
        if top.endswith(".data"):  # see _place_data
            name = PurePosixPath(*rest[1:])  # noqa: PLW2901
        path = metadata.parent / name
        if top != metadata.name and path.is_file():
            files.append(path)
    return files


def _module_name(folder: Path, path: Path) -> str:
    """`lxml/etree.cpython-315-iphoneos.so` is `lxml.etree`."""
    name = path.name.split(".", 1)[0]
    return ".".join((*path.relative_to(folder).parent.parts, name))


def _place_data(folder: Path) -> None:
    """Handle what a wheel wants outside of the usual place.

    Modules move to where Python finds them. Command line programs, manuals and C headers have no use in an app.
    """
    for data in folder.glob("*.data"):
        for kind in ("purelib", "platlib"):
            if (data / kind).is_dir():
                shutil.copytree(data / kind, folder, dirs_exist_ok=True)
        shutil.rmtree(data)
