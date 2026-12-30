"""Arranges Python packages the way an Android app can use them.

Compiled code goes where Android loads it from, under the names that `python_mobile.native_modules` expects. Everything
else goes into a zip, which the library unpacks when the app first starts: many packages open files next to their own
code, and that works only with real files.
"""

import hashlib
import shutil
from typing import TYPE_CHECKING

from python_mobile_tools.package import audit, site_packages
from python_mobile_tools.package.library import compile_bytecode, own_python, write_zip
from python_mobile_tools.recipes import TARGETS

if TYPE_CHECKING:
    from pathlib import Path

    from python_mobile_tools.package.site_packages import SitePackages
    from python_mobile_tools.recipes import Target

ABIS = {target.abi: target for target in TARGETS if target.platform == "android"}

ASSETS = "python-mobile-packages"
"""The folder in which the library looks for the packages."""


def package(
    wheels: dict[Target, list[Path]], libraries: Path, assets: Path, staging: Path, series: str
) -> None:
    """Fill the folders `libraries` and `assets` of an app. `staging` is a folder for the steps before."""
    unpacked = {
        target: site_packages.unpack(files, staging / target.abi)
        for target, files in wheels.items()
    }
    contents = list(unpacked.values())
    names = sorted(contents[0].modules)
    for content in contents:
        if difference := content.modules.keys() ^ set(names):
            raise RuntimeError(f"These modules exist only for some devices: {sorted(difference)}")
    for target, content in unpacked.items():
        _move_libraries(content, libraries / target.abi, series)

    # the parts written in Python are the same for every ABI
    folder = contents[0].folder
    (folder / "native-modules.txt").write_text("\n".join(names), encoding="utf-8")
    compile_bytecode(own_python(series), folder, "site-packages")
    archive = assets / ASSETS / "site-packages.zip"
    write_zip(folder, archive)
    digest = hashlib.sha256(archive.read_bytes())
    (archive.parent / "build-id").write_text(digest.hexdigest()[:16], encoding="ascii")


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
