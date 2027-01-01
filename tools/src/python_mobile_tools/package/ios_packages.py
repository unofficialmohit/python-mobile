"""Packs Python packages into XCFrameworks.

The App Store accepts compiled code only as the main file of a framework, so every compiled module gets one. A last
framework holds everything written in Python. In it, a small `.fwork` file stands where each compiled module was and
says where that module is now. This is CPython's own convention: https://docs.python.org/3/using/ios.html
"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import TYPE_CHECKING

from python_mobile_tools.package import audit, privacy, site_packages
from python_mobile_tools.package.framework import (
    PLATFORMS,
    create_xcframework,
    sign,
    write_info_plist,
)
from python_mobile_tools.package.library import compile_bytecode, own_python, remove_sources
from python_mobile_tools.package.site_packages import EVERYTHING, Selection
from python_mobile_tools.recipes import TARGETS
from python_mobile_tools.shell import run

if TYPE_CHECKING:
    from pathlib import Path

    from python_mobile_tools.package.site_packages import SitePackages
    from python_mobile_tools.recipes import Target

IDENTIFIER = "io.github.unofficialmohit.pythonmobile"
PARALLEL_TOOLS = 4


@dataclass(frozen=True)
class Slice:
    """The part of an XCFramework for one platform."""

    name: str
    platform: str
    """What `vtool` calls it."""
    sdk: str
    targets: tuple[Target, ...]


IOS_TARGETS = tuple(target for target in TARGETS if target.platform == "ios")
SLICES = (
    Slice("ios-arm64", "IOS", "iphoneos", IOS_TARGETS[:1]),
    Slice("ios-arm64_x86_64-simulator", "IOSSIMULATOR", "iphonesimulator", IOS_TARGETS[1:]),
)


@dataclass(frozen=True)
class PackageSet:
    """What to create: one framework called `name` for the Python files, and one for each compiled module."""

    name: str
    version: str
    python_series: str
    minimum_ios: str
    selection: Selection = EVERYTHING


def module_framework(module: str) -> str:
    """Name the framework of a compiled module. Xcode doesn't accept dots in it."""
    return f"Py_{module.replace('.', '_')}"


def package(
    packages: PackageSet, wheels: dict[Target, list[Path]], output: Path, staging: Path
) -> list[Path]:
    """Create the XCFrameworks in `output` and return their paths. `staging` is a folder for the steps before."""
    contents: dict[str, list[str]] = {}
    everything: list[SitePackages] = []
    for part in SLICES:
        unpacked = {
            target: site_packages.unpack(
                wheels[target], staging / target.name, packages.selection.exclude
            )
            for target in part.targets
            if target in wheels
        }
        everything += unpacked.values()
        contents[part.name] = _write_slice(packages, part, unpacked, staging / part.name)
    names, *others = contents.values()
    if any(other != names for other in others):
        raise RuntimeError(f"iPhone and simulator would get different modules: {contents}")
    site_packages.warn_about_unused(everything)

    def join(name: str) -> Path:
        xcframework = output / f"{name}.xcframework"
        create_xcframework(
            [staging / part.name / f"{name}.framework" for part in SLICES], xcframework
        )
        return xcframework

    with ThreadPoolExecutor(PARALLEL_TOOLS) as pool:
        return list(pool.map(join, names))


def _write_slice(
    packages: PackageSet, part: Slice, unpacked: dict[Target, SitePackages], output: Path
) -> list[str]:
    modules = _modules(unpacked)
    first = next(iter(unpacked.values()))
    payload = output / f"{packages.name}.framework"
    payload.mkdir(parents=True)

    def write_module(module: str) -> None:
        framework = output / f"{module_framework(module)}.framework"
        _join_module(framework, [content.modules[module] for content in unpacked.values()])
        audit.check_ios(
            framework / framework.stem, platform=part.platform, minimum_os=packages.minimum_ios
        )
        # each file names the other, seen from the app's folder
        pointer = first.modules[module].with_suffix(".fwork")
        inside = pointer.relative_to(first.folder)
        pointer.write_text(f"Frameworks/{framework.name}/{framework.stem}\n", encoding="ascii")
        (framework / f"{framework.stem}.origin").write_text(
            f"Frameworks/{payload.name}/site-packages/{inside}\n", encoding="ascii"
        )
        _finish(packages, framework, part)

    with ThreadPoolExecutor(PARALLEL_TOOLS) as pool:
        list(pool.map(write_module, modules))

    for file in first.modules.values():
        file.unlink()
    compile_bytecode(own_python(packages.python_series), first.folder, "site-packages")
    if not packages.selection.sources:
        remove_sources(first.folder)
    first.folder.rename(payload / "site-packages")
    _compile_stub(packages, payload, part, list(unpacked))
    _finish(packages, payload, part)
    return [packages.name, *map(module_framework, modules)]


def _modules(unpacked: dict[Target, SitePackages]) -> list[str]:
    """Return the names of the compiled modules, which must be the same for every target."""
    contents = list(unpacked.values())
    modules = sorted(contents[0].modules)
    for content in contents:
        if difference := content.modules.keys() ^ set(modules):
            raise RuntimeError(f"These modules exist only for some devices: {sorted(difference)}")
        own_libraries = [*content.libraries, *content.folder.rglob("*.dylib")]
        if own_libraries:
            names = sorted(path.name for path in own_libraries)
            raise RuntimeError(
                f"Packages with libraries of their own aren't supported yet: {names}"
            )
    # the Mac's file system usually ignores upper and lower case
    names = [module_framework(module).lower() for module in modules]
    if len(set(names)) != len(names):
        raise RuntimeError(f"Two of these modules would share a framework: {modules}")
    return modules


def _join_module(framework: Path, parts: list[Path]) -> None:
    framework.mkdir()
    binary = framework / framework.stem
    run(["lipo", "-create", "-output", binary, *parts])
    run(["xcrun", "strip", "-x", binary])
    name = f"@rpath/{framework.name}/{framework.stem}"
    run(["xcrun", "install_name_tool", "-id", name, binary])


def _compile_stub(
    packages: PackageSet, framework: Path, part: Slice, targets: list[Target]
) -> None:
    """Give a framework that has only other files the binary that Xcode insists on."""
    source = framework.with_suffix(".c")
    source.write_text(f"const int {framework.stem}_is_a_folder = 1;\n", encoding="ascii")
    suffix = "-simulator" if part.platform == "IOSSIMULATOR" else ""
    run(
        [
            *("xcrun", "--sdk", part.sdk, "clang", "-dynamiclib"),
            *("-target", f"arm64-apple-ios{packages.minimum_ios}{suffix}"),
            *(option for target in targets for option in ("-arch", target.arch)),
            *("-install_name", f"@rpath/{framework.name}/{framework.stem}"),
            *("-o", framework / framework.stem),
            source,
        ]
    )


def _finish(packages: PackageSet, framework: Path, part: Slice) -> None:
    write_info_plist(
        framework,
        identifier=f"{IDENTIFIER}.{framework.stem.replace('_', '-')}",
        version=packages.version,
        platform=PLATFORMS[part.name],
        python_series=packages.python_series,
    )
    privacy.write_manifest(framework)
    sign(framework)
