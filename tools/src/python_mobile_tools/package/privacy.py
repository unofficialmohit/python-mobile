"""Writes privacy manifests: Apple asks for the reason when an app uses certain system functions.

https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api
"""

import plistlib
from typing import TYPE_CHECKING

from python_mobile_tools.shell import run

if TYPE_CHECKING:
    from pathlib import Path

FILE_TIMESTAMP = "NSPrivacyAccessedAPICategoryFileTimestamp"
SYSTEM_BOOT_TIME = "NSPrivacyAccessedAPICategorySystemBootTime"
DISK_SPACE = "NSPrivacyAccessedAPICategoryDiskSpace"

# What libraries of this project use them for
REASONS = {
    # Python's imports and OpenSSL look at the app's own files (C617.1); os.stat offers it to the app (0A2A.1)
    FILE_TIMESTAMP: ["C617.1", "0A2A.1"],
    # time.monotonic, which measures elapsed time
    SYSTEM_BOOT_TIME: ["35F9.1"],
    # os.statvfs and shutil.disk_usage, for checking whether there is room to write
    DISK_SPACE: ["E174.1"],
}

FUNCTIONS = {
    **dict.fromkeys(
        ("stat", "fstat", "lstat", "fstatat", "getattrlist", "fgetattrlist", "getattrlistat"),
        FILE_TIMESTAMP,
    ),
    "mach_absolute_time": SYSTEM_BOOT_TIME,
    **dict.fromkeys(("statfs", "fstatfs", "statvfs", "fstatvfs"), DISK_SPACE),
}


def write_manifest(framework: Path) -> None:
    """Declare the functions that the framework's binary really uses. Without any it needs no manifest."""
    used = run(["xcrun", "nm", "-u", framework / framework.stem]).split()
    categories = {FUNCTIONS[name] for symbol in used if (name := symbol[1:]) in FUNCTIONS}
    if not categories:
        return
    manifest = {
        "NSPrivacyTracking": False,
        "NSPrivacyTrackingDomains": [],
        "NSPrivacyCollectedDataTypes": [],
        "NSPrivacyAccessedAPITypes": [
            {
                "NSPrivacyAccessedAPIType": category,
                "NSPrivacyAccessedAPITypeReasons": REASONS[category],
            }
            for category in sorted(categories)
        ],
    }
    (framework / "PrivacyInfo.xcprivacy").write_bytes(plistlib.dumps(manifest))
