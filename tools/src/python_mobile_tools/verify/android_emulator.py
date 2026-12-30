"""Builds the Android example app, runs its device tests on an emulator and reads the results."""

import logging
import re
import time
from typing import TYPE_CHECKING

from python_mobile_tools.android_sdk import adb, gradle, running_emulator
from python_mobile_tools.package import android_library
from python_mobile_tools.verify.results import FINISHED, Outcome, parse

if TYPE_CHECKING:
    from pathlib import Path

    from python_mobile_tools.project import Project

log = logging.getLogger(__name__)

APPLICATION = "io.github.unofficialmohit.pythonmobile.example"
KOTLIN_TESTS = "io.github.unofficialmohit.pythonmobile.test"
LOG_TAG = "python-mobile"
RUN_TIMEOUT = 120.0


def verify(project: Project) -> list[Outcome]:
    """Build the release version of the example, run it and return every result."""
    device = running_emulator()
    android_library.create_tools(project)  # the app's build runs them
    folder = project.root / "examples" / "android"
    gradle(folder, ":app:assembleRelease", log_file=project.android_build / "logs" / "example.log")
    outputs = folder / "app" / "build" / "outputs" / "apk"
    _install(device, APPLICATION, outputs / "release" / "app-release.apk")
    adb("-s", device, "logcat", "-c")
    adb("-s", device, "shell", "am", "start", "-W", "-n", f"{APPLICATION}/.MainActivity")
    return parse(_wait_for_results(device))


def run_kotlin_tests(project: Project) -> None:
    """Run the tests of the library and its Gradle plugin, on this computer and on an emulator."""
    device = running_emulator()
    folder = project.root / "android"
    gradle(
        folder,
        ":python-mobile-gradle-plugin:test",
        ":runtime:testDebugUnitTest",
        ":runtime:assembleDebugAndroidTest",
        log_file=project.android_build / "logs" / "kotlin-tests.log",
    )
    outputs = folder / "runtime" / "build" / "outputs" / "apk" / "androidTest"
    _install(device, KOTLIN_TESTS, outputs / "debug" / "runtime-debug-androidTest.apk")
    runner = f"{KOTLIN_TESTS}/androidx.test.runner.AndroidJUnitRunner"
    output = adb("-s", device, "shell", "am", "instrument", "-w", runner)
    # a failed test doesn't change the exit code
    if not re.search(r"^OK \([1-9]", output, re.MULTILINE):
        raise RuntimeError(f"The Kotlin tests failed on the emulator:\n{output}")


def _install(device: str, application: str, package: Path) -> None:
    """Install an app in place of the one that an earlier run left behind.

    Android 7's emulator can lose a byte of a streamed app, and then waits for it forever. Gradle always streams.
    """
    if f"package:{application}\n" in adb("-s", device, "shell", "pm", "list", "packages"):
        adb("-s", device, "uninstall", application)
    adb("-s", device, "install", "--no-streaming", package)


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
