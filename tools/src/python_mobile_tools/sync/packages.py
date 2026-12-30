"""Turns requirements.txt into exact versions, and those into wheels that run on a phone."""

import logging
import os
import re
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from packaging.utils import parse_wheel_filename

from python_mobile_tools import lockfile
from python_mobile_tools.shell import CommandError, run
from python_mobile_tools.sources.download import fetch

if TYPE_CHECKING:
    from collections.abc import Iterable

    from python_mobile_tools.lockfile import LockedPackage
    from python_mobile_tools.own_builds import OwnBuilds
    from python_mobile_tools.project import Download
    from python_mobile_tools.recipes import Target

log = logging.getLogger(__name__)

# Newer than any real version: finds out whether a package would work if only the app needed a newer system
ANY_OS = {"ios": "99.0", "android": "99"}
PARALLEL_DOWNLOADS = 8

INCLUDE = re.compile(r"\s*(?:-r|-c|--requirement|--constraint)[\s=]*(\S+)")


@dataclass(frozen=True)
class Chooser:
    """Finds the wheels for one platform."""

    platform: str
    python_series: str
    minimum_os: str
    """The oldest system that the app supports: a version of iOS, or an API level of Android."""
    own: OwnBuilds
    cache: Path
    """The folder that keeps downloads between runs."""

    def packages(self, lock_file: Path) -> list[LockedPackage]:
        """Return the packages of a lock file that this platform needs."""
        return lockfile.needed_on(self.platform, lockfile.read(lock_file), self.python_series)

    def collect(
        self, packages: list[LockedPackage], targets: Iterable[Target]
    ) -> dict[Target, list[Path]]:
        """Return the wheels of all packages for each target."""
        chosen: dict[Target, list[Path]] = {target: [] for target in targets}
        problems = []
        with ThreadPoolExecutor(PARALLEL_DOWNLOADS) as pool:
            found = list(pool.map(lambda package: self._wheels(package, list(chosen)), packages))
        for package, wheels in zip(packages, found, strict=True):
            if wheels is None:
                problems.append(self._problem(package, list(chosen)))
                continue
            for target, wheel in wheels.items():
                chosen[target].append(wheel)
        if problems:
            raise RuntimeError("These packages can't be added:\n" + "\n".join(problems))
        return chosen

    def lacks(self, package: LockedPackage, target: Target, others: list[Target]) -> bool:
        """Whether a package works on the `others`, but not on `target`."""
        if package.name in self.own.versions:
            return False
        return (
            self._choose(package, [*others, target]) is None
            and self._choose(package, others) is not None
        )

    def _choose(
        self, package: LockedPackage, targets: list[Target], minimum_os: str | None = None
    ) -> dict[Target, Download] | None:
        return lockfile.choose(
            package,
            targets,
            series=self.python_series,
            minimum_os=minimum_os or self.minimum_os,
        )

    def _wheels(self, package: LockedPackage, targets: list[Target]) -> dict[Target, Path] | None:
        if package.name in self.own.versions:
            return {target: self.own.fetch(package.name, target, self.cache) for target in targets}
        if downloads := self._choose(package, targets):
            return {target: fetch(wheel, self.cache) for target, wheel in downloads.items()}
        if not package.wheels and (built := self._build(package)):
            return dict.fromkeys(targets, built)
        return None

    def _build(self, package: LockedPackage) -> Path | None:
        """Make a wheel from the source of a package that has nothing else, if it's written only in Python."""
        if package.source is None:
            return None
        output = self.cache / "built" / package.source.sha256[:16]
        if not output.is_dir():
            log.info("Building %s %s from its source", package.name, package.version)
            source = fetch(package.source, self.cache)
            unfinished = output.with_suffix(".unfinished")
            shutil.rmtree(unfinished, ignore_errors=True)
            run(
                [
                    lockfile.uv(),
                    "build",
                    "--wheel",
                    "--python",
                    sys.executable,
                    "--out-dir",
                    unfinished,
                    source,
                ],
                cwd=self.cache,
            )
            unfinished.rename(output)
        (wheel,) = output.glob("*.whl")
        tags = parse_wheel_filename(wheel.name)[3]
        return wheel if all(tag.platform == "any" for tag in tags) else None

    def _problem(self, package: LockedPackage, targets: list[Target]) -> str:
        title = f"  {package.name} {package.version}"
        if self.platform == "ios":
            # Intel simulators don't count: the app can do without them
            targets = [target for target in targets if target.arch == "arm64"]
        if not self._choose(package, targets, ANY_OS[self.platform]):
            device = "iPhones" if self.platform == "ios" else "Android"
            return f"{title} has compiled code, but no version for {device}."
        if self.platform == "ios":
            newest = ".".join(map(str, _newest_os(package, "ios", length=2)))
            return f"{title} needs iOS {newest}. If your app does too, add --ios {newest}."
        (level,) = _newest_os(package, "android", length=1)
        return (
            f"{title} needs Android API level {level}. If your app does too, set minSdk to {level}."
        )


def requirement_files(file: Path) -> list[Path]:
    """Return a requirements file and all files that it includes, so that a change in any of them is noticed.

    The Gradle plugin does the same in RequirementFiles.kt.
    """
    found: list[Path] = []

    def add(path: Path) -> None:
        if path in found:
            return
        found.append(path)
        if not path.is_file():
            return
        for line in path.read_text(encoding="utf-8").splitlines():
            if (include := INCLUDE.match(line)) and "://" not in include[1]:
                add(Path(os.path.normpath(path.parent / include[1])))

    add(file)
    return found


def lock(
    requirements: Path, lock_file: Path, own: OwnBuilds, *, made_by: str, upgrade: bool
) -> None:
    """Choose exact versions that fit together and to our own builds."""
    pins = [f"{name}=={version}" for name, version in own.versions.items()]
    with TemporaryDirectory(prefix="python-mobile-") as temporary:
        constraints = Path(temporary) / "constraints.txt"
        constraints.write_text("\n".join(pins), encoding="utf-8")
        options: list[str | Path] = [
            *("--python", sys.executable, "--constraint", constraints),
            *("--custom-compile-command", made_by),
        ]
        if upgrade:
            options.append("--upgrade")
        try:
            lockfile.lock(
                requirements,
                lock_file,
                series=own.python_series,
                options=options,
                cwd=Path(temporary),  # the app may be next to a Python project with other rules
            )
        except CommandError as error:
            raise RuntimeError(
                f"No versions fit together:\n{error}\n\n"
                f"python-mobile has these packages in one version each: {', '.join(pins)}"
            ) from error


def _newest_os(package: LockedPackage, platform: str, *, length: int) -> tuple[int, ...]:
    """Return the highest system version, of `length` numbers, that one of a package's wheels names."""
    return max(
        tuple(int(number) for number in words[1 : 1 + length])
        for wheel in package.wheels
        for tag in parse_wheel_filename(wheel.filename)[3]
        if (words := tag.platform.split("_"))[0] == platform
    )
