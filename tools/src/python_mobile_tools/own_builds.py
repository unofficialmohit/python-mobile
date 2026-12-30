"""Finds the packages that python-mobile compiles itself, because PyPI has no builds of them for phones.

They are files of a release, next to an index that lists them. The index names their hashes too.
"""

import tomllib
import urllib.error
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from python_mobile_tools.project import Download
from python_mobile_tools.sources.download import ChecksumError, fetch, fetch_text, sha256

if TYPE_CHECKING:
    from python_mobile_tools.recipes import Target


def index_name(platform: str) -> str:
    return f"packages-{platform}.toml"


@dataclass(frozen=True)
class OwnBuilds:
    """The compiled packages for one platform."""

    location: str
    """The folder or web address with the files."""
    python_series: str
    versions: dict[str, str]
    files: dict[tuple[str, str], tuple[str, str]]
    """File name and hash by package and target."""

    @classmethod
    def load(cls, location: str, platform: str, series: str) -> OwnBuilds:
        """Read the index in a folder or at a web address."""
        address = f"{location}/{index_name(platform)}"
        try:
            text = (
                fetch_text(address)
                if _is_web_address(location)
                else Path(address).read_text(encoding="utf-8")
            )
        except (urllib.error.URLError, FileNotFoundError) as error:
            raise RuntimeError(
                f"Can't read the list of compiled packages, {address}: {error}"
            ) from error
        data = tomllib.loads(text)
        if data["python"] != series:
            raise RuntimeError(f"{address} is for Python {data['python']}, not {series}.")
        packages = data["packages"]
        return cls(
            location,
            series,
            {name: entry["version"] for name, entry in packages.items()},
            {
                (name, target): (wheel["file"], wheel["sha256"])
                for name, entry in packages.items()
                for target, wheel in entry["wheels"].items()
            },
        )

    def fetch(self, name: str, target: Target, cache: Path) -> Path:
        """Return the wheel of a package for one target."""
        file, digest = self.files[name, target.name]
        if _is_web_address(self.location):
            download = Download(name, self.versions[name], f"{self.location}/{file}", digest)
            return fetch(download, cache)
        path = Path(self.location) / file
        if sha256(path) != digest:
            raise ChecksumError(f"{path} isn't the file that the index describes.")
        return path


def _is_web_address(location: str) -> bool:
    return location.startswith("https://")
