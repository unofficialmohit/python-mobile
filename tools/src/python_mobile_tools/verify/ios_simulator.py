"""Builds an example app, runs its device tests on a simulator and reads the results."""

import json
import logging
import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from python_mobile_tools.shell import run
from python_mobile_tools.sync import xcode
from python_mobile_tools.verify.results import Outcome, parse

if TYPE_CHECKING:
    from python_mobile_tools.project import Project

log = logging.getLogger(__name__)

RUN_TIMEOUT = 120.0
STARTED = ("Booting", "Booted")
BOOT_TIMEOUT = 900.0  # a new Mac on GitHub needed more than 5 minutes for its first start


@dataclass(frozen=True)
class Example:
    """One of the apps in examples/."""

    folder: str
    bundle_id: str
    container: tuple[str, str]


EXAMPLES = {
    "spm": Example(
        "ios-spm", "io.github.unofficialmohit.pythonmobile.spm", ("-project", "Example.xcodeproj")
    ),
    "cocoapods": Example(
        "ios-cocoapods",
        "io.github.unofficialmohit.pythonmobile.cocoapods",
        ("-workspace", "Example.xcworkspace"),
    ),
}


def verify(project: Project, manager: str) -> list[Outcome]:
    """Build the example of one package manager, run it and return every result."""
    example = EXAMPLES[manager]
    folder = project.root / "examples" / example.folder
    shared = project.root / "examples" / "ios-shared"
    _remove_packages(shared / xcode.NAME)
    if manager == "cocoapods":
        # the Podfile runs `python-mobile sync`, which is installed next to this Python
        path = os.pathsep.join([str(Path(sys.executable).parent), os.environ["PATH"]])
        run(["pod", "install"], cwd=folder, env={"COCOAPODS_DISABLE_STATS": "1", "PATH": path})
    else:
        xcode.sync(xcode.App(shared), wheels=str(project.own_packages))
    device = booted_simulator()
    app = _build(project, example, folder, device)
    # a leftover app would run in place of one that failed to install
    run(["xcrun", "simctl", "uninstall", device, example.bundle_id])
    run(["xcrun", "simctl", "install", device, app])
    output = run(
        [
            "xcrun",
            "simctl",
            "launch",
            "--console-pty",
            device,
            example.bundle_id,
            "--run-device-tests",
        ],
        timeout=RUN_TIMEOUT,
    )
    return parse(output)


def _remove_packages(folder: Path) -> None:
    """Remove all but the lock file, as in a fresh clone, so that this version of the code makes the packages."""
    for path in folder.iterdir() if folder.is_dir() else ():
        if path.is_dir():
            shutil.rmtree(path)
        elif path.name != xcode.LOCK_FILE:
            path.unlink()


def run_swift_tests(project: Project) -> None:
    """Run the Swift package's own tests on a simulator."""
    destination = f"platform=iOS Simulator,id={booted_simulator()}"
    derived_data = project.ios_build / "derived-data" / "swift-tests"
    options = ["-scheme", "python-mobile", "-destination", destination]
    run(
        ["xcodebuild", "test", *options, "-derivedDataPath", str(derived_data)],
        cwd=project.root,
        env={"PYTHON_MOBILE_LOCAL": "1"},
        log_file=project.ios_build / "logs" / "swift-tests.log",
    )


def start_simulator() -> str:
    """Start an iPhone simulator unless one is running, and return its number without waiting for it."""
    devices = json.loads(run(["xcrun", "simctl", "list", "devices", "available", "--json"]))
    device = choose(devices["devices"])
    if device["state"] not in STARTED:
        run(["xcrun", "simctl", "boot", device["udid"]])
    return str(device["udid"])


def booted_simulator() -> str:
    """Return an iPhone simulator that is ready for use, starting one when there is none."""
    device = start_simulator()
    run(["xcrun", "simctl", "bootstatus", device], timeout=BOOT_TIMEOUT)
    return device


def choose(runtimes: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """Pick an iPhone that is started already, otherwise any iPhone."""
    phones = [
        device
        for runtime, devices in runtimes.items()
        if ".iOS-" in runtime
        for device in devices
        if device["name"].startswith("iPhone")
    ]
    if not phones:
        raise RuntimeError("Xcode has no iPhone simulator: add one in its settings.")
    return next((device for device in phones if device["state"] in STARTED), phones[0])


def _build(project: Project, example: Example, folder: Path, device: str) -> Path:
    derived_data = project.ios_build / "derived-data" / example.folder
    destination = f"platform=iOS Simulator,id={device}"
    options = ["-scheme", "Example", "-configuration", "Release", "-destination", destination]
    paths = ["-derivedDataPath", str(derived_data)]
    run(
        ["xcodebuild", "build", *example.container, *options, *paths],
        cwd=folder,
        env={"PYTHON_MOBILE_LOCAL": "1"},
        log_file=project.ios_build / "logs" / f"{example.folder}.log",
    )
    return derived_data / "Build" / "Products" / "Release-iphonesimulator" / "Example.app"
