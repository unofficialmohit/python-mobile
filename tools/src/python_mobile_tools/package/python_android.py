"""Arranges CPython the way an Android app can use it.

An APK can load compiled code only from its library folders, and only files named lib*.so. So every compiled module is
renamed to libpy_<module>.so, and `python_mobile.native_modules` finds it under that name. Everything written in Python
goes into one zip, which Python reads directly.
"""

import hashlib
import logging
import shutil
from fnmatch import fnmatch
from typing import TYPE_CHECKING

from python_mobile_tools.package import audit
from python_mobile_tools.package.library import (
    add_packages,
    compile_bytecode,
    copy_standard_library,
    own_python,
    write_zip,
)

if TYPE_CHECKING:
    from pathlib import Path

    from python_mobile_tools.project import Project

log = logging.getLogger(__name__)

# compiled modules that exist only for CPython's own tests
TEST_MODULES = ("_ctypes_test", "_test*", "_xxtestfuzz", "xx*")

BUILD_ID = "build-id"

# Python runs this module at the start of every interpreter, subinterpreters included
SITE_CUSTOMIZE = """\
from python_mobile import native_modules, paths

native_modules.install({names!r})
paths.activate()
"""


def package(project: Project, prefixes: dict[str, Path]) -> Path:
    """Create the native libraries and assets of the AAR and return their folder."""
    series = project.versions.python_series
    python = own_python(series)
    output = project.android_library
    shutil.rmtree(output, ignore_errors=True)

    modules = {
        abi: _copy_native(prefix / "lib", output / "jniLibs" / abi, series)
        for abi, prefix in prefixes.items()
    }
    names = next(iter(modules.values()))
    for abi, found in modules.items():
        if found != names:
            raise RuntimeError(f"{abi} has other compiled modules: {sorted({*found} ^ {*names})}")

    library = project.android_build / "staging"
    shutil.rmtree(library, ignore_errors=True)
    for prefix in prefixes.values():
        copy_standard_library(prefix / "lib" / f"python{series}", library)
    add_packages(project, library)
    (library / "sitecustomize.py").write_text(customize(names), encoding="utf-8")
    compile_bytecode(python, library, shown_as=f"python{series}", beside_source=True)

    _write_assets(library, output / "assets" / "python-mobile", series)
    log.info("Created %s", output)
    return output


def customize(names: list[str]) -> str:
    """Return the module that lets Python find the compiled ones."""
    return SITE_CUSTOMIZE.format(names=names)


def write_build_id(assets: Path) -> None:
    """Tell an updated app that the copy it made of these files is out of date."""
    digest = hashlib.sha256()
    for file in sorted(assets.iterdir()):
        if file.name != BUILD_ID:
            digest.update(file.read_bytes())
    (assets / BUILD_ID).write_text(digest.hexdigest()[:16], encoding="ascii")


def _copy_native(source: Path, target: Path, series: str) -> list[str]:
    """Copy the compiled code of one ABI and return the names of its modules."""
    target.mkdir(parents=True)
    # the ones without `_python` in their names are for compiling other programs
    libraries = {*source.glob("libpython*.so"), *source.glob("lib*_python.so")}
    expected = audit.android_python_libraries(series)
    if difference := {library.name for library in libraries} ^ expected:
        raise RuntimeError(f"{source} has other libraries than expected: {sorted(difference)}")
    for library in libraries:
        shutil.copyfile(library, target / library.name)
    names = []
    for module in sorted((source / f"python{series}" / "lib-dynload").glob("*.so")):
        name = module.name.split(".", 1)[0]
        if not any(fnmatch(name, pattern) for pattern in TEST_MODULES):
            shutil.copyfile(module, target / f"libpy_{name}.so")
            names.append(name)
    return names


def _write_assets(library: Path, assets: Path, series: str) -> None:
    archive = assets / f"python{series.replace('.', '')}.zip"
    write_zip(library, archive)
    # OpenSSL reads its certificates itself and can't look into a zip
    shutil.copyfile(library / "certifi" / "cacert.pem", assets / "cacert.pem")
    write_build_id(assets)
