"""Chooses the exact versions of Python packages, and the files that fit a phone.

The lock file has the standard format: https://packaging.python.org/en/latest/specifications/pylock-toml/
"""

import os
import shutil
import tomllib
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from packaging.markers import Marker
from packaging.tags import android_platforms, compatible_tags, cpython_tags, ios_platforms
from packaging.utils import parse_wheel_filename

from python_mobile_tools.project import Download
from python_mobile_tools.shell import run

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from packaging.tags import Tag

    from python_mobile_tools.recipes import Target


@dataclass(frozen=True)
class LockedPackage:
    """One package at one version, and every file that the package index has for it."""

    name: str
    version: str
    wheels: tuple[Download, ...]
    source: Download | None = None
    marker: str | None = None
    """When the package is needed, such as `sys_platform == "win32"`. None means always."""


def uv() -> str:
    """Return the path of uv, which chooses the versions."""
    # uv sets UV for the programs it starts, so this also works where it isn't on the PATH
    if path := os.environ.get("UV") or shutil.which("uv"):
        return path
    raise FileNotFoundError("uv is missing: install it from https://docs.astral.sh/uv/")


def lock(
    requirements: Path,
    lock_file: Path,
    *,
    series: str,
    options: Iterable[str | Path],
    cwd: Path,
) -> None:
    """Choose versions for every platform at once. Versions that are already in the lock file stay if they still fit.

    uv also obeys a pyproject.toml in the folder `cwd` or above it.
    """
    run(
        [
            *(uv(), "pip", "compile", "--quiet", "--universal", "--python-version", series),
            *("--format", "pylock.toml", "--output-file", lock_file),
            *options,
            requirements,
        ],
        cwd=cwd,
    )


def read(lock_file: Path) -> list[LockedPackage]:
    """Return every package of a lock file, also those for other platforms."""
    with lock_file.open("rb") as file:
        data = tomllib.load(file)
    return [_package(entry) for entry in data["packages"]]


def _package(entry: dict[str, Any]) -> LockedPackage:
    name = entry["name"]
    if unsupported := entry.keys() & {"vcs", "directory", "archive"}:
        raise RuntimeError(
            f"{name}: packages from a {unsupported.pop()} aren't supported, only those from a package index."
        )
    version = entry["version"]

    def download(file: dict[str, Any]) -> Download:
        return Download(name, version, file["url"], file["hashes"]["sha256"])

    source = download(entry["sdist"]) if "sdist" in entry else None
    wheels = tuple(download(wheel) for wheel in entry.get("wheels", []))
    return LockedPackage(name, version, wheels, source, entry.get("marker"))


def needed_on(platform: str, packages: Iterable[LockedPackage], series: str) -> list[LockedPackage]:
    """Return the packages that a platform (`ios` or `android`) needs."""
    environment = {
        "implementation_name": "cpython",
        "os_name": "posix",
        "platform_machine": "arm64" if platform == "ios" else "aarch64",
        "platform_python_implementation": "CPython",
        "platform_system": "iOS" if platform == "ios" else "Android",
        "python_full_version": f"{series}.0",
        "python_version": series,
        "sys_platform": platform,
    }
    return [
        package
        for package in packages
        if package.marker is None or Marker(package.marker).evaluate(environment)
    ]


def choose(
    package: LockedPackage, targets: Iterable[Target], *, series: str, minimum_os: str
) -> dict[Target, Download] | None:
    """Choose a wheel for every target, or none when they don't fit all of them.

    `minimum_os` is the oldest system that the app supports: a version of iOS, or an API level of Android.

    A compiled one is used only when it exists for every target. Otherwise the package would behave differently from
    device to device, and an iOS framework that lacks one of them doesn't even link.
    """
    targets = tuple(targets)
    compiled = {
        target: _best(package, _compiled_tags(target, series, minimum_os)) for target in targets
    }
    complete = {target: wheel for target, wheel in compiled.items() if wheel is not None}
    if len(complete) == len(targets):
        return complete
    major, minor = _numbers(series)
    pure = _best(package, list(compatible_tags((major, minor), f"cp{major}{minor}", ["any"])))
    return None if pure is None else dict.fromkeys(targets, pure)


def _best(package: LockedPackage, tags: list[Tag]) -> Download | None:
    ranks = {tag: rank for rank, tag in enumerate(tags)}
    found = [
        (min(ranks[tag] for tag in fitting), wheel)
        for wheel in package.wheels
        if (fitting := parse_wheel_filename(wheel.filename)[3] & ranks.keys())
    ]
    return min(found, key=lambda item: item[0])[1] if found else None


def _compiled_tags(target: Target, series: str, minimum_os: str) -> list[Tag]:
    if target.platform == "ios":
        machine = target.machine.replace("_iphone", "-iphone")
        platforms = ios_platforms(_numbers(minimum_os), machine)
    else:
        platforms = android_platforms(int(minimum_os), target.machine)
    names = list(platforms)
    tags = cpython_tags(_numbers(series), platforms=names)
    return [tag for tag in tags if tag.platform != "any"]


def _numbers(version: str) -> tuple[int, int]:
    major, minor = version.split(".")
    return int(major), int(minor)
