"""Unpacks wheels into one folder and finds the compiled code in it."""

import shutil
from dataclasses import dataclass
from typing import TYPE_CHECKING

from python_mobile_tools.sources.download import extract

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path


@dataclass(frozen=True)
class SitePackages:
    """The unpacked packages for one target."""

    folder: Path
    modules: dict[str, Path]
    """Compiled modules by their full name."""
    libraries: tuple[Path, ...]
    """Compiled code that isn't a module, which some modules bring along."""


def unpack(wheels: Iterable[Path], folder: Path, *, excluded: Iterable[str] = ()) -> SitePackages:
    """Install wheels into an empty folder, without the files that match an `excluded` pattern."""
    shutil.rmtree(folder, ignore_errors=True)
    for wheel in wheels:
        extract(wheel, folder)
    _place_data(folder)
    # static libraries are for compiling other packages, and the App Store refuses apps that contain one
    for pattern in ("**/*.a", *excluded):
        for path in list(folder.glob(pattern)):
            shutil.rmtree(path) if path.is_dir() else path.unlink()

    compiled = sorted(folder.rglob("*.so"))
    # tools that repair wheels put shared libraries into <package>.libs
    libraries = tuple(path for path in compiled if path.parent.suffix == ".libs")
    modules = {_module_name(folder, path): path for path in compiled if path not in libraries}
    return SitePackages(folder, modules, libraries)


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
