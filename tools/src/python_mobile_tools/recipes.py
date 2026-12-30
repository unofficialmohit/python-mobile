"""Reads packages/<name>/recipe.toml, which says how to compile a package for phones."""

import tomllib
from dataclasses import dataclass
from typing import TYPE_CHECKING

from python_mobile_tools.project import Download

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path


@dataclass(frozen=True)
class Target:
    """One kind of device to compile for."""

    platform: str
    """`ios` or `android`."""
    machine: str
    """The rest of the target's name, as in wheel file names."""
    rust: str

    @property
    def name(self) -> str:
        return f"{self.platform}_{self.machine}"

    @property
    def arch(self) -> str:
        """The processor, in Apple's naming."""
        return self.machine.rsplit("_", 1)[0]

    @property
    def abi(self) -> str:
        """The processor, in Android's naming."""
        return self.machine.replace("arm64_", "arm64-")


TARGETS = (
    Target("ios", "arm64_iphoneos", "aarch64-apple-ios"),
    Target("ios", "arm64_iphonesimulator", "aarch64-apple-ios-sim"),
    Target("ios", "x86_64_iphonesimulator", "x86_64-apple-ios"),
    Target("android", "arm64_v8a", "aarch64-linux-android"),
    Target("android", "x86_64", "x86_64-linux-android"),
)


@dataclass(frozen=True)
class Recipe:
    """How to compile one package.

    Besides what this class reads, the file has a `tool.cibuildwheel` table, which cibuildwheel reads itself.
    """

    name: str
    file: Path
    source: Download
    downloads: tuple[tuple[str | None, Download], ...]
    """Everything else the build needs, each with the target or platform it is for (None for all)."""
    required_symbols: tuple[tuple[str, str], ...]
    """Pairs of a target and a symbol that the compiled code for it must have."""
    platforms: tuple[str, ...] = ("ios", "android")
    """Where our build is used. On the others, PyPI has one."""

    @property
    def folder(self) -> Path:
        return self.file.parent

    def downloads_for(self, target: Target) -> Iterator[Download]:
        for wanted, download in self.downloads:
            if wanted in {None, target.platform, target.name}:
                yield download

    @classmethod
    def load(cls, file: Path) -> Recipe:
        with file.open("rb") as stream:
            data = tomllib.load(stream)
        name = file.parent.name
        package = data["package"]
        downloads = [
            (
                entry.get("target"),
                Download(entry["name"], package["version"], entry["url"], entry["sha256"]),
            )
            for entry in data.get("download", [])
        ]
        symbols = [(entry["target"], entry["name"]) for entry in data.get("required-symbol", [])]
        source = Download(name=name, **package)
        platforms = tuple(data.get("platforms", ("ios", "android")))
        return cls(name, file, source, tuple(downloads), tuple(symbols), platforms)
