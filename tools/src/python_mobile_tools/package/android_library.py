"""Builds everything that an Android app uses, and puts it where a release takes it from."""

import shutil
from typing import TYPE_CHECKING

from python_mobile_tools.android_sdk import gradle
from python_mobile_tools.lockfile import uv
from python_mobile_tools.shell import run

if TYPE_CHECKING:
    from pathlib import Path

    from python_mobile_tools.project import Project


def create(project: Project) -> None:
    """Build the library around the packaged Python, and the Gradle plugin that adds it to an app."""
    gradle(
        project.root / "android",
        ":runtime:publishReleasePublicationToBuildRepository",
        ":python-mobile-gradle-plugin:publishAllPublicationsToBuildRepository",
        log_file=project.android_build / "logs" / "library.log",
    )
    create_tools(project)


def create_tools(project: Project) -> Path:
    """Build the Python package that the Gradle plugin starts, and return its folder."""
    output = project.root / "build" / "tools"
    shutil.rmtree(output, ignore_errors=True)
    run([uv(), "build", "--quiet", "--wheel", "--out-dir", output, project.root / "tools"])
    (output / ".gitignore").unlink(missing_ok=True)
    return output
