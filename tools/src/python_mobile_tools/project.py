"""Where things are in the repository, and what versions.toml says."""

import tomllib
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(frozen=True)
class Download:
    """A file on the internet and the hash it must have."""

    name: str
    version: str
    url: str
    sha256: str

    @property
    def filename(self) -> str:
        return self.url.rsplit("/", 1)[-1]


@dataclass(frozen=True)
class Versions:
    """The contents of versions.toml."""

    library: str
    repository: str
    ios_deployment_target: str
    cpython: Download
    android: dict[str, Download]
    bundled: tuple[Download, ...]
    uv: dict[str, Download]
    """The program for each kind of computer, such as `macos-aarch64`."""
    artifacts: dict[str, str]
    """The hashes of the published zip files by name. Empty until this version is released."""

    @property
    def python_series(self) -> str:
        """The X.Y part of the CPython version, which names its library folder."""
        major, minor, *_ = self.cpython.version.split(".")
        return f"{major}.{minor}"

    @classmethod
    def load(cls, path: Path) -> Versions:
        with path.open("rb") as file:
            data = tomllib.load(file)
        library = data["library"]
        cpython = Download(name="cpython", **data["cpython"])
        return cls(
            library=library["version"],
            repository=library["repository"],
            ios_deployment_target=library["ios_deployment_target"],
            cpython=cpython,
            android={
                abi: Download(name=f"cpython for Android {abi}", version=cpython.version, **entry)
                for abi, entry in data["android"].items()
            },
            bundled=tuple(Download(**entry) for entry in data.get("bundled", [])),
            uv={
                computer: Download(name="uv", version=data["uv"]["version"], **entry)
                for computer, entry in data["uv"]["files"].items()
            },
            artifacts={name: digest for name, digest in data["artifacts"].items() if digest},
        )


@dataclass(frozen=True)
class Project:
    """The repository checkout the tools work on."""

    root: Path

    @classmethod
    def find(cls, start: Path) -> Project:
        for folder in (start, *start.parents):
            if (folder / "versions.toml").is_file():
                return cls(folder)
        raise FileNotFoundError(f"No versions.toml in {start} or above it.")

    @property
    def versions(self) -> Versions:
        return Versions.load(self.root / "versions.toml")

    @property
    def runtime_package(self) -> Path:
        return self.root / "python" / "src" / "python_mobile"

    @property
    def downloads(self) -> Path:
        return self.root / "build" / "downloads"

    @property
    def packages(self) -> Path:
        return self.root / "packages"

    @property
    def wheels(self) -> Path:
        return self.root / "build" / "wheels"

    @property
    def own_packages(self) -> Path:
        """The compiled packages as a release publishes them."""
        return self.root / "build" / "packages"

    @property
    def ios_build(self) -> Path:
        return self.root / "build" / "ios"

    @property
    def ios_artifacts(self) -> Path:
        return self.ios_build / "artifacts"

    @property
    def release(self) -> Path:
        """Everything that a release publishes."""
        return self.root / "build" / "release"

    @property
    def android_build(self) -> Path:
        return self.root / "build" / "android"

    @property
    def android_library(self) -> Path:
        """What the Gradle project in android/ puts into the AAR besides its own code."""
        return self.android_build / "library"
