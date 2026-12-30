"""Compiles Python packages for phones with cibuildwheel, one package for one target at a time."""

import hashlib
import logging
import platform
import shlex
import shutil
import sys
import tomllib
from importlib.metadata import version
from pathlib import Path
from typing import TYPE_CHECKING

from python_mobile_tools.android_sdk import install_ndk, sdk_folder
from python_mobile_tools.shell import run
from python_mobile_tools.sources.download import extract, fetch

if TYPE_CHECKING:
    from python_mobile_tools.project import Download, Project
    from python_mobile_tools.recipes import Recipe, Target

log = logging.getLogger(__name__)

# Cache entries, because CMake drops plain variables with these names when it sets up the compiler
CMAKE_TOOLCHAIN = """\
set(CMAKE_SYSTEM_NAME iOS)
set(CMAKE_OSX_SYSROOT {sdk})
set(CMAKE_OSX_ARCHITECTURES {arch} CACHE STRING "" FORCE)
"""


def build(project: Project, recipe: Recipe, target: Target) -> Path:
    """Return the wheel of a package for one target, and compile it unless that was done before."""
    output = project.wheels / target.name / f"{recipe.name}-{_fingerprint(project, recipe)}"
    if finished := _wheel(output):
        return finished
    if target.platform == "android":
        install_ndk()

    log.info("Compiling %s %s for %s", recipe.name, recipe.source.version, target.name)
    work = project.root / "build" / "work" / target.name / recipe.name
    shutil.rmtree(work, ignore_errors=True)
    source = _unpack(recipe.source, project, work / "source")
    for patch in sorted(recipe.folder.glob("*.patch")):
        run(["patch", "--strip=1", "--fuzz=0", "--silent", f"--input={patch}"], cwd=source)
    for download in recipe.downloads_for(target):
        _unpack(download, project, work / "dependencies" / download.name)

    series = project.versions.python_series.replace(".", "")
    identifier = f"cp{series}-{target.name}"
    run(
        [
            *(sys.executable, "-m", "python_mobile_tools.build.cibuildwheel_here"),
            *("--only", identifier),
            *("--config-file", recipe.file),
            *("--output-dir", work / "wheel"),
            source,
        ],
        cwd=source,
        env=_environment(project, recipe, target, work, source),
        log_file=project.root / "build" / "logs" / "wheels" / f"{recipe.name}-{target.name}.log",
    )
    wheel = _wheel(work / "wheel")
    if wheel is None:
        raise RuntimeError(f"{recipe.name}: cibuildwheel created no wheel for {target.name}.")
    _check_symbols(recipe, target, wheel, work / "checked")
    output.parent.mkdir(parents=True, exist_ok=True)
    (work / "wheel").rename(output)
    shutil.rmtree(work)
    built = _wheel(output)
    assert built is not None
    return built


def _wheel(folder: Path) -> Path | None:
    return next(folder.glob("*.whl"), None)


def _check_symbols(recipe: Recipe, target: Target, wheel: Path, folder: Path) -> None:
    required = {name for wanted, name in recipe.required_symbols if wanted == target.name}
    if not required:
        return
    extract(wheel, folder)
    symbols = run(["xcrun", "nm", *sorted(folder.rglob("*.so"))]).split()
    if missing := required.difference(symbols):
        raise RuntimeError(f"{recipe.name} for {target.name} lacks {sorted(missing)}.")


def _fingerprint(project: Project, recipe: Recipe) -> str:
    """Changes with everything that decides what the wheel contains."""
    digest = hashlib.sha256(Path(__file__).read_bytes())
    digest.update(f"{project.versions.python_series} {version('cibuildwheel')}".encode())
    files = [path for path in recipe.folder.rglob("*") if path.is_file()]
    if recipe.folder / "before_build.sh" in files:
        files += project.packages.glob("*.sh")
    for file in sorted(files):
        digest.update(file.relative_to(project.packages).as_posix().encode() + file.read_bytes())
    return digest.hexdigest()[:12]


def _unpack(download: Download, project: Project, folder: Path) -> Path:
    """Unpack an archive, and return the folder inside when that holds everything."""
    extract(fetch(download, project.downloads), folder)
    children = list(folder.iterdir())
    return children[0] if len(children) == 1 and children[0].is_dir() else folder


def _environment(
    project: Project, recipe: Recipe, target: Target, work: Path, source: Path
) -> dict[str, str]:
    environment = {
        "CIBW_CACHE_PATH": str(_cibuildwheel_cache(project)),
        "CIBW_BUILD_VERBOSITY": "1",
        "CARGO_TARGET_DIR": str(work / "cargo"),
        "DEPENDENCIES": str(work / "dependencies"),  # for the recipes
    }
    steps = []
    if target.platform == "android":
        environment["ANDROID_HOME"] = str(sdk_folder())
    else:
        environment |= _ios_environment(project, target, work)
        steps.append(_install_build_tools(source, work))
    if (script := recipe.folder / "before_build.sh").is_file():
        steps.append(shlex.join(["sh", str(script)]))
    if steps:
        environment["CIBW_BEFORE_BUILD"] = " && ".join(steps)
    return environment


def _cibuildwheel_cache(project: Project) -> Path:
    return project.root / "build" / "cibuildwheel"


# What cibuildwheel does by itself for Android, but not for iOS


def _ios_environment(project: Project, target: Target, work: Path) -> dict[str, str]:
    versions = project.versions
    is_device = target.machine.endswith("iphoneos")
    slice_name = "ios-arm64" if is_device else "ios-arm64_x86_64-simulator"
    download = f"python-{versions.cpython.version}-iOS-XCframework"
    arch, sdk = target.arch, target.machine.rsplit("_", 1)[1]
    python = _cibuildwheel_cache(project) / download / "Python.xcframework" / slice_name / f"lib-{arch}"
    toolchain = work / "toolchain.cmake"
    toolchain.write_text(CMAKE_TOOLCHAIN.format(sdk=sdk, arch=arch), encoding="utf-8")
    return {
        "CIBW_BUILD_FRONTEND": "build; args: --no-isolation",
        "CMAKE_TOOLCHAIN_FILE": str(toolchain),
        "CARGO_BUILD_TARGET": target.rust,
        "PYO3_CROSS_LIB_DIR": str(python / f"python{versions.python_series}"),
        "RUSTFLAGS": f"-L native={python}",
    }


def _install_build_tools(source: Path, work: Path) -> str:
    """Return the command that installs what the package needs for building.

    The tools run on this Mac, so they need its wheels. Left alone, pip would choose the ones for iOS.
    """
    with (source / "pyproject.toml").open("rb") as file:
        requirements = tomllib.load(file)["build-system"]["requires"]
    listed = work / "build-requirements.txt"
    listed.write_text("\n".join(requirements), encoding="utf-8")
    uv = shutil.which("uv")
    if uv is None:
        raise FileNotFoundError("uv is not on the PATH: https://docs.astral.sh/uv/")
    this_mac = f"{platform.machine().replace('arm64', 'aarch64')}-apple-darwin"
    options = ["--python-platform", this_mac, "--requirement", str(listed)]
    return shlex.join([uv, "pip", "install", *options]) + ' --python "$(which python)"'
