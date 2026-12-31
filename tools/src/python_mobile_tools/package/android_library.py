"""Builds everything that an Android app uses, and puts it where a release takes it from."""

import json
import shutil
from typing import TYPE_CHECKING

from python_mobile_tools.android_sdk import gradle
from python_mobile_tools.lockfile import uv
from python_mobile_tools.shell import run

if TYPE_CHECKING:
    from pathlib import Path

    from python_mobile_tools.project import Project

# Apps build with JDK 17, and Gradle refuses a plugin that was compiled for a newer JVM
NEWEST_JVM = 17


def create(project: Project) -> None:
    """Build the library around the packaged Python, and the Gradle plugin that adds it to an app."""
    gradle(
        project.root / "android",
        ":runtime:publishReleasePublicationToBuildRepository",
        ":python-mobile-gradle-plugin:publishAllPublicationsToBuildRepository",
        log_file=project.android_build / "logs" / "library.log",
    )
    version = project.versions.library
    plugin = project.root / "build" / "maven" / "io" / "github" / "unofficialmohit"
    check_jvm(
        plugin
        / "python-mobile-gradle-plugin"
        / version
        / f"python-mobile-gradle-plugin-{version}.module"
    )
    create_tools(project)


def check_jvm(module: Path, *, newest: int = NEWEST_JVM) -> None:
    """Refuse a Gradle module file that names a newer JVM than apps build with, because Gradle then refuses it too."""
    data = json.loads(module.read_text(encoding="utf-8"))
    for variant in data.get("variants", []):
        version = variant.get("attributes", {}).get("org.gradle.jvm.version")
        if version is not None and version > newest:
            raise RuntimeError(
                f"{module} says that its variant {variant.get('name')} needs JVM {version}, "
                f"but apps build with JDK {newest}. Set the target of the Gradle plugin to {newest}."
            )


def create_tools(project: Project) -> Path:
    """Build the Python package that the Gradle plugin starts, and return its folder."""
    output = project.root / "build" / "tools"
    shutil.rmtree(output, ignore_errors=True)
    run([uv(), "build", "--quiet", "--wheel", "--out-dir", output, project.root / "tools"])
    (output / ".gitignore").unlink(missing_ok=True)
    return output
