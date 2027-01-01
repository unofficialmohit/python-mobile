"""Does the work of the Gradle plugin in android/gradle-plugin, which starts these functions during an app's build."""

import logging
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from python_mobile_tools.own_builds import OwnBuilds
from python_mobile_tools.package import android_packages
from python_mobile_tools.package.site_packages import EVERYTHING, Selection
from python_mobile_tools.sync import packages
from python_mobile_tools.sync.packages import Chooser
from python_mobile_tools.sync.settings import Settings, cache_folder

log = logging.getLogger(__name__)

PLATFORM = "android"


@dataclass(frozen=True)
class App:
    """What the app's Gradle files say."""

    minimum_api: int
    abis: tuple[str, ...]
    selection: Selection = EVERYTHING


def lock(
    requirements: Path, lock_file: Path, *, upgrade: bool = False, wheels: str | None = None
) -> None:
    """Choose exact versions for a requirements.txt and write them to the lock file."""
    settings = Settings.load()
    log.info("Choosing versions for %s", requirements)
    packages.lock(
        requirements.resolve(),
        lock_file.resolve(),
        _own_builds(settings, wheels),
        made_by="gradlew lockPythonPackages",
        upgrade=upgrade,
    )


def package(
    lock_file: Path, app: App, output: android_packages.Output, *, wheels: str | None = None
) -> None:
    """Fill two empty folders with what the packages of a lock file add to an app."""
    targets = [target for abi, target in android_packages.ABIS.items() if abi in app.abis]
    if not targets:
        known = " and ".join(android_packages.ABIS)
        raise RuntimeError(f"Python runs on {known}, but this app is only for other processors.")
    settings = Settings.load()
    series = settings.python_series
    own = _own_builds(settings, wheels)
    chooser = Chooser(PLATFORM, series, str(app.minimum_api), own, cache_folder())
    needed = chooser.packages(lock_file)
    log.info("Adding %d Python packages", len(needed))
    collected = chooser.collect(needed, targets)
    with TemporaryDirectory(prefix="python-mobile-") as staging:
        android_packages.package(collected, app.selection, output, Path(staging), series)


def _own_builds(settings: Settings, wheels: str | None) -> OwnBuilds:
    return OwnBuilds.load(wheels or settings.release, PLATFORM, settings.python_series)
