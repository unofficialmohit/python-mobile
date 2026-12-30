"""Builds the Android example app, runs its device tests on an emulator and reads the results."""

import logging
import time
from typing import TYPE_CHECKING

from python_mobile_tools.android_sdk import adb, gradle, running_emulator
from python_mobile_tools.package import android_library
from python_mobile_tools.verify.results import FINISHED, Outcome, parse

if TYPE_CHECKING:
    from python_mobile_tools.project import Project

log = logging.getLogger(__name__)

APPLICATION = "io.github.unofficialmohit.pythonmobile.example"
LOG_TAG = "python-mobile"
RUN_TIMEOUT = 120.0


def verify(project: Project) -> list[Outcome]:
    """Build the release version of the example, run it and return every result."""
    device = running_emulator()
    android_library.create_tools(project)  # the app's build runs them
    folder = project.root / "examples" / "android"
    gradle(folder, ":app:assembleRelease", log_file=project.android_build / "logs" / "example.log")
    # a leftover app would run in place of one that failed to install
    if f"package:{APPLICATION}\n" in adb("-s", device, "shell", "pm", "list", "packages"):
        adb("-s", device, "uninstall", APPLICATION)
    package = folder / "app" / "build" / "outputs" / "apk" / "release" / "app-release.apk"
    adb("-s", device, "install", package)
    adb("-s", device, "logcat", "-c")
    adb("-s", device, "shell", "am", "start", "-W", "-n", f"{APPLICATION}/.MainActivity")
    return parse(_wait_for_results(device))


def run_kotlin_tests(project: Project) -> None:
    """Run the tests of the library and its Gradle plugin, on this computer and on an emulator."""
    gradle(
        project.root / "android",
        ":python-mobile-gradle-plugin:test",
        ":runtime:testDebugUnitTest",
        ":runtime:connectedDebugAndroidTest",
        env={"ANDROID_SERIAL": running_emulator()},  # otherwise every connected phone is used too
        log_file=project.android_build / "logs" / "kotlin-tests.log",
    )


def _wait_for_results(device: str) -> str:
    """Return the app's log, as soon as it is complete or when the time is up."""
    deadline = time.monotonic() + RUN_TIMEOUT
    while True:
        output = adb("-s", device, "logcat", "-d", "-v", "raw", "-s", f"{LOG_TAG}:I")
        if FINISHED in output:
            return output
        if time.monotonic() > deadline:
            return output + adb("-s", device, "logcat", "-d", "-b", "crash")
        time.sleep(1)
