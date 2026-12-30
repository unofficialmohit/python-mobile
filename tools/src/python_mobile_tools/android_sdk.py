"""Runs the programs of the Android SDK."""

import logging
import os
import sys
import threading
from pathlib import Path
from typing import TYPE_CHECKING

from python_mobile_tools.shell import run

if TYPE_CHECKING:
    from collections.abc import Mapping


log = logging.getLogger(__name__)

PACKAGES_NDK = "27.3.13750724"  # the one in the android-env.sh of the official Python build
_INSTALLING = threading.Lock()


def sdk_folder() -> Path:
    """Return the SDK named by ANDROID_HOME, otherwise the one Android Studio installs."""
    default = "Library/Android/sdk" if sys.platform == "darwin" else "Android/Sdk"
    folder = Path(os.environ.get("ANDROID_HOME") or Path.home() / default)
    if not folder.is_dir():
        raise FileNotFoundError(f"No Android SDK in {folder}: install it or set ANDROID_HOME.")
    return folder


def install_ndk() -> None:
    """Install the NDK for packages unless it's there.

    Python's build script does that too, but builds that run at the same time would all install it at once.
    """
    sdk = sdk_folder()
    with _INSTALLING:
        if (sdk / "ndk" / PACKAGES_NDK / "package.xml").is_file():
            return
        manager = sdk / "cmdline-tools" / "latest" / "bin" / "sdkmanager"
        if not manager.is_file():
            raise FileNotFoundError(
                f"{manager} is missing. In Android Studio's SDK Manager, under SDK Tools, install "
                "'Android SDK Command-line Tools (latest)'."
            )
        log.info("Installing the NDK %s, which takes several minutes", PACKAGES_NDK)
        # accepts the licence, as Python's build script does; a linked manager would choose the SDK it's linked to
        script = 'yes | "$0" --sdk_root="$1" "$2"'
        run(["sh", "-c", script, manager, sdk, f"ndk;{PACKAGES_NDK}"])


def gradle(
    project: Path, *tasks: str, log_file: Path, env: Mapping[str, str] | None = None
) -> None:
    """Run tasks of the Gradle project in a folder."""
    folder = str(sdk_folder())
    run(
        [project / "gradlew", "--console=plain", *tasks],
        cwd=project,
        # Gradle refuses to start when the older variable names another SDK
        env={"ANDROID_HOME": folder, "ANDROID_SDK_ROOT": folder, **(env or {})},
        log_file=log_file,
    )


def adb(*arguments: str | Path) -> str:
    """Run one adb command."""
    return run([sdk_folder() / "platform-tools" / "adb", *arguments])


def running_emulator() -> str:
    """Return the serial number of a started emulator.

    Connected phones are never used: they belong to somebody, and these tools install and remove apps.
    """
    for line in adb("devices").splitlines():
        serial, _, state = line.partition("\t")
        if serial.startswith("emulator-") and state.strip() == "device":
            return serial
    raise RuntimeError("No Android emulator is running: start one in Android Studio.")
