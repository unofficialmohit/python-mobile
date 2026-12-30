"""What this version of python-mobile is made for. The values come from versions.toml, which only the repository has."""

import os
import sys
import tomllib
from dataclasses import dataclass
from importlib import resources
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    """The contents of settings.toml."""

    version: str
    repository: str
    python_series: str
    ios_deployment_target: str

    @property
    def release(self) -> str:
        """The web address of this version's files."""
        return f"{self.repository}/releases/download/{self.version}"

    @classmethod
    def load(cls) -> Settings:
        text = (resources.files("python_mobile_tools.sync") / "settings.toml").read_text("utf-8")
        return cls(**tomllib.loads(text))


def cache_folder() -> Path:
    """Return where this computer's programs keep files that they can download again."""
    if sys.platform == "darwin":
        caches = Path.home() / "Library" / "Caches"
    elif sys.platform == "win32":
        caches = Path(os.environ["LOCALAPPDATA"])
    else:
        caches = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return caches / "python-mobile"
