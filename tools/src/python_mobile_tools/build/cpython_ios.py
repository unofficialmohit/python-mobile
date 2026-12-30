"""Compiles CPython for iOS with every standard C module inside the one Python binary.

CPython's own Apple build script does the work, so its pinned OpenSSL, libffi and other dependencies always match the
CPython version. Two things are added to it:

- `MODULE_BUILDTYPE=static` builds the C modules into the library. By default each becomes a separate file, and every one
  of those would need its own framework in the app.
- `LIBHACL_HMAC_OBJS` is reduced to the files that belong to HMAC alone. Its archive also holds copies of the hash
  modules, which the iOS link step would otherwise add twice.
"""

import logging
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import TYPE_CHECKING

from python_mobile_tools.shell import run
from python_mobile_tools.sources.download import extract, fetch

if TYPE_CHECKING:
    from pathlib import Path

    from python_mobile_tools.project import Project

log = logging.getLogger(__name__)

# only the system tools: a build that finds Homebrew's libraries would work on this Mac alone
SYSTEM_PATH = "/usr/bin:/bin:/usr/sbin:/sbin"

HMAC_OBJECTS = r"LIBHACL_HMAC_OBJS=Modules/_hacl/Hacl_HMAC.o\ Modules/_hacl/Hacl_Streaming_HMAC.o"


@dataclass(frozen=True)
class Target:
    """One architecture of one Apple platform, in CPython's naming."""

    triple: str
    multiarch: str

    @property
    def arch(self) -> str:
        return self.multiarch.split("-", 1)[0]


# XCFramework slice -> the targets merged into it
SLICES: dict[str, tuple[Target, ...]] = {
    "ios-arm64": (Target("arm64-apple-ios", "arm64-iphoneos"),),
    "ios-arm64_x86_64-simulator": (
        Target("arm64-apple-ios-simulator", "arm64-iphonesimulator"),
        Target("x86_64-apple-ios-simulator", "x86_64-iphonesimulator"),
    ),
}


@dataclass(frozen=True)
class CPythonBuild:
    """The folders of a CPython source tree and what was compiled from it."""

    source: Path

    @property
    def cross_build(self) -> Path:
        return self.source / "cross-build"

    @property
    def host_python(self) -> Path:
        """The interpreter of the same version that runs on this Mac."""
        return self.cross_build / "build" / "python.exe"

    def build_folder(self, target: Target) -> Path:
        return self.cross_build / target.triple

    def installed(self, target: Target) -> Path:
        """The folder with Python.framework and lib/ for one target."""
        frameworks = "Platforms/Apple/iOS/Frameworks"
        return self.build_folder(target) / frameworks / target.multiarch


def build(project: Project) -> CPythonBuild:
    """Compile every target. Finished parts are kept, so a second run only does what is missing."""
    cpython = project.versions.cpython
    result = CPythonBuild(project.ios_build / f"Python-{cpython.version}")
    if not (result.source / "configure").is_file():
        extract(fetch(cpython, project.downloads), project.ios_build)

    if not result.host_python.is_file():
        _upstream(project, result, "configure-build")
        _upstream(project, result, "make-build")

    targets = [
        target
        for slice_targets in SLICES.values()
        for target in slice_targets
        if not _is_complete(result, target)
    ]
    # `configure` uses one core and `make` uses all of them
    with ThreadPoolExecutor(max_workers=len(SLICES) + 1) as pool:
        list(pool.map(lambda target: _configure(project, result, target), targets))
    for target in targets:
        _make(project, result, target)
    return result


def _is_complete(result: CPythonBuild, target: Target) -> bool:
    installed = result.installed(target)
    return (installed / "Python.framework" / "Python").is_file() and (installed / "lib").is_dir()


def _configure(project: Project, result: CPythonBuild, target: Target) -> None:
    folder = result.build_folder(target)
    shutil.rmtree(folder, ignore_errors=True)
    _upstream(
        project,
        result,
        "configure-host",
        "iOS",
        target.triple,
        "--cache-dir",
        str(project.downloads),
        "--",
        "--disable-test-modules",
        env={"MODULE_BUILDTYPE": "static"},
    )
    # upstream's way to select the module list that MODULE_BUILDTYPE applies to
    shutil.copyfile(folder / "Modules" / "Setup.stdlib", folder / "Modules" / "Setup.local")


def _make(project: Project, result: CPythonBuild, target: Target) -> None:
    _upstream(project, result, "make-host", "iOS", target.triple, env={"MAKEFLAGS": HMAC_OBJECTS})
    shared = [path.name for path in (result.installed(target) / "lib").rglob("*.so")]
    if shared:
        raise RuntimeError(f"{target.triple}: these modules were not linked statically: {shared}")


def _upstream(
    project: Project, result: CPythonBuild, *arguments: str, env: dict[str, str] | None = None
) -> None:
    log_name = "-".join(part for part in arguments[:3] if not part.startswith("--"))
    run(
        [sys.executable, "Platforms/Apple", *arguments],
        cwd=result.source,
        env={"PATH": SYSTEM_PATH, **(env or {})},
        log_file=project.ios_build / "logs" / f"{log_name}.log",
    )

