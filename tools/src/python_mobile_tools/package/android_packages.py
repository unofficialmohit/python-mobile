"""Arranges Python packages the way an Android app can use them.

Compiled code goes where Android loads it from, under the names that `python_mobile.native_modules` expects. Everything
else goes into zip files, which the library unpacks when the app first starts: many packages open files next to their own
code, and that works only with real files.
"""

import hashlib
import shutil
from dataclasses import dataclass
from typing import TYPE_CHECKING

from python_mobile_tools.package import audit, site_packages
from python_mobile_tools.package.library import (
    compile_bytecode,
    own_python,
    remove_sources,
    write_zip,
)
from python_mobile_tools.recipes import TARGETS

if TYPE_CHECKING:
    from pathlib import Path

    from python_mobile_tools.package.site_packages import Selection, SitePackages
    from python_mobile_tools.recipes import Target

ABIS = {target.abi: target for target in TARGETS if target.platform == "android"}

ASSETS = "python-mobile-packages"
"""The folder in which the library looks for the packages."""

PARTS = 4
"""How many threads of a phone unpack the packages. Each needs a zip file of its own to read."""

COST_OF_A_FILE = 16 * 1024
"""Creating a file takes about as long as unpacking so many bytes."""


@dataclass(frozen=True)
class Output:
    """Two folders of an app to fill."""

    libraries: Path
    assets: Path


def package(
    wheels: dict[Target, list[Path]],
    selection: Selection,
    output: Output,
    staging: Path,
    series: str,
) -> None:
    """Add packages to an app. `staging` is a folder for the steps before."""
    unpacked = {
        target: site_packages.unpack(files, staging / target.abi, selection.exclude)
        for target, files in wheels.items()
    }
    contents = list(unpacked.values())
    site_packages.warn_about_unused(contents)
    names = sorted(contents[0].modules)
    for content in contents:
        if difference := content.modules.keys() ^ set(names):
            raise RuntimeError(f"These modules exist only for some devices: {sorted(difference)}")
    for target, content in unpacked.items():
        _move_libraries(content, output.libraries / target.abi, series)

    # the parts written in Python are the same for every ABI
    folder = contents[0].folder
    (folder / "native-modules.txt").write_text("\n".join(names), encoding="utf-8")
    compile_bytecode(own_python(series), folder, "site-packages")
    if not selection.sources:
        remove_sources(folder)
    assets = output.assets / ASSETS
    digest = hashlib.sha256()
    for number, files in enumerate(_parts(folder)):
        archive = assets / f"site-packages-{number}.zip"
        write_zip(folder, archive, files=files)
        digest.update(archive.read_bytes())
    (assets / "build-id").write_text(digest.hexdigest()[:16], encoding="ascii")


def _parts(folder: Path) -> list[list[Path]]:
    """Divide the files into parts that take a phone about the same time to unpack.

    Files of one folder stay together, because two threads can't create files in the same folder at the same time.
    """
    files = [path for path in sorted(folder.rglob("*")) if path.is_file()]
    costs = [path.stat().st_size + COST_OF_A_FILE for path in files]
    total = sum(costs)
    parts: list[list[Path]] = [[] for _ in range(PARTS)]
    done = 0
    for file, cost in zip(files, costs, strict=True):
        parts[done * PARTS // total].append(file)
        done += cost
    return [part for part in parts if part]


def _move_libraries(content: SitePackages, folder: Path, series: str) -> None:
    folder.mkdir(parents=True)
    for module, file in content.modules.items():
        shutil.move(file, folder / f"libpy_{module}.so")
    for file in content.libraries:
        shutil.move(file, folder / file.name)
    python = audit.android_python_libraries(series)
    shipped = {file.name for file in folder.iterdir()}
    if both := python & shipped:
        raise RuntimeError(f"A package brings along what Python already has: {sorted(both)}")
    for library in folder.iterdir():
        audit.check_android(library, shipped=python | shipped)
