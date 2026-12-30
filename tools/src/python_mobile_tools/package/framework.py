"""Creates iOS frameworks and XCFrameworks."""

import plistlib
import shutil
from operator import itemgetter
from typing import TYPE_CHECKING

from python_mobile_tools.shell import run

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

PLATFORMS = {"ios-arm64": "iPhoneOS", "ios-arm64_x86_64-simulator": "iPhoneSimulator"}


def write_info_plist(
    framework: Path,
    *,
    identifier: str,
    version: str,
    platform: str,
    python_series: str | None = None,
) -> None:
    """Write the Info.plist; the App Store refuses a minimum OS other than the one in the binary.

    `python_series` is for packages: the library refuses to start with those for another Python.
    """
    name = framework.stem
    values = {
        "CFBundleDevelopmentRegion": "en",
        "CFBundleExecutable": name,
        "CFBundleIdentifier": identifier,
        "CFBundleInfoDictionaryVersion": "6.0",
        "CFBundleName": name,
        "CFBundlePackageType": "FMWK",
        "CFBundleShortVersionString": version,
        "CFBundleSupportedPlatforms": [platform],
        "CFBundleVersion": version,
        "MinimumOSVersion": minimum_os(framework / name),
    }
    if python_series is not None:
        values["PythonMobileSeries"] = python_series
    (framework / "Info.plist").write_bytes(plistlib.dumps(values))


def sign(framework: Path) -> None:
    """Seal the framework with an ad hoc signature; Xcode replaces it with the app's own."""
    run(["codesign", "--force", "--sign", "-", "--timestamp=none", framework])


def create_xcframework(frameworks: Iterable[Path], output: Path) -> None:
    shutil.rmtree(output, ignore_errors=True)
    arguments = [part for framework in frameworks for part in ("-framework", framework)]
    run(["xcodebuild", "-create-xcframework", *arguments, "-output", output])
    # xcodebuild lists the parts in random order, which would look like a change in an app's repository
    index = output / "Info.plist"
    values = plistlib.loads(index.read_bytes())
    values["AvailableLibraries"].sort(key=itemgetter("LibraryIdentifier"))
    index.write_bytes(plistlib.dumps(values))


def minimum_os(binary: Path) -> str:
    """Read the lowest iOS version a binary was compiled for."""
    for line in run(["xcrun", "vtool", "-show-build", binary]).splitlines():
        words = line.split()
        if words[:1] == ["minos"]:
            return words[1]
    raise ValueError(f"{binary} does not say which iOS version it needs.")
