"""Packs CPython into one Python.xcframework that carries its own standard library.

Everything sits inside the framework, so Xcode embeds and signs it like any other dependency and the app needs no
build script.
"""

import logging
import shutil
from typing import TYPE_CHECKING

from python_mobile_tools.build.cpython_ios import SLICES, CPythonBuild, Target
from python_mobile_tools.package.framework import (
    PLATFORMS,
    create_xcframework,
    sign,
    write_info_plist,
)
from python_mobile_tools.package.library import (
    add_packages,
    compile_bytecode,
    copy_standard_library,
)
from python_mobile_tools.package.privacy import write_manifest
from python_mobile_tools.shell import run

if TYPE_CHECKING:
    from pathlib import Path

    from python_mobile_tools.project import Project

log = logging.getLogger(__name__)

# Text that makes Apple reject an app. CPython's build removes it from the installed standard library.
REJECTED_TEXT = "itms-services"

# Python runs this module at the start of every interpreter, subinterpreters included
SITE_CUSTOMIZE = """\
from python_mobile import paths

paths.activate()
"""


def package(project: Project, build: CPythonBuild) -> Path:
    """Create Python.xcframework from a finished build and return its path."""
    staging = project.ios_build / "staging"
    shutil.rmtree(staging, ignore_errors=True)
    frameworks = [
        _framework(project, build, staging / slice_name / "Python.framework", slice_name, targets)
        for slice_name, targets in SLICES.items()
    ]
    output = project.ios_artifacts / "Python.xcframework"
    create_xcframework(frameworks, output)
    log.info("Created %s", output)
    return output


def _framework(
    project: Project,
    build: CPythonBuild,
    framework: Path,
    slice_name: str,
    targets: tuple[Target, ...],
) -> Path:
    versions = project.versions
    framework.mkdir(parents=True)
    binary = framework / "Python"
    parts = [build.installed(target) / "Python.framework" / "Python" for target in targets]
    run(["lipo", "-create", "-output", binary, *parts])
    run(["xcrun", "strip", "-x", binary])

    _copy_headers(build, framework / "Headers", targets)
    _copy_library(project, build, framework / "lib" / f"python{versions.python_series}", targets)
    write_info_plist(
        framework,
        identifier="org.python.python",
        version=versions.cpython.version,
        platform=PLATFORMS[slice_name],
    )
    write_manifest(framework)
    sign(framework)
    return framework


def _copy_headers(build: CPythonBuild, headers: Path, targets: tuple[Target, ...]) -> None:
    shutil.copytree(build.installed(targets[0]) / "Python.framework" / "Headers", headers)
    for target in targets:
        config = build.installed(target) / "Python.framework" / "Headers" / "pyconfig.h"
        shutil.copyfile(config, headers / f"pyconfig-{target.arch}.h")
    # upstream's pyconfig.h includes the one of the architecture being compiled
    shutil.copyfile(
        build.source / "Platforms" / "Apple" / "iOS" / "Resources" / "pyconfig.h",
        headers / "pyconfig.h",
    )


def _copy_library(
    project: Project, build: CPythonBuild, library: Path, targets: tuple[Target, ...]
) -> None:
    for target in targets:
        copy_standard_library(build.installed(target) / "lib" / library.name, library)
    add_packages(project, library / "site-packages")
    customize = library / "site-packages" / "sitecustomize.py"
    customize.write_text(SITE_CUSTOMIZE, encoding="utf-8")
    _check(library)
    compile_bytecode(build.host_python, library, shown_as=library.name)


def _check(library: Path) -> None:
    for source in library.rglob("*.py"):
        if REJECTED_TEXT in source.read_text(encoding="utf-8", errors="replace"):
            raise RuntimeError(f"{source} contains {REJECTED_TEXT!r}, which Apple rejects.")
