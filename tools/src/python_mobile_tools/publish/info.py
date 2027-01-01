"""Describes a release in one file, for programs that build on it, such as python-mobile-react-native."""

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

from python_mobile_tools.publish.assets import ANDROID_LIBRARY, ZIP_FILES

if TYPE_CHECKING:
    from python_mobile_tools.project import Project

INFO = "release.json"


def write(project: Project) -> None:
    """Add the file to the ones for GitHub. The hashes have to be in versions.toml already."""
    versions = project.versions
    description = {
        "version": versions.library,
        "repository": versions.repository,
        "python": versions.cpython.version,
        "pythonSeries": versions.python_series,
        "android": {"dependencies": _dependencies(project)},
        "ios": {name: versions.artifacts[name] for name in ZIP_FILES},
        "uv": {
            "version": next(iter(versions.uv.values())).version,
            "files": {
                computer: {"url": file.url, "sha256": file.sha256}
                for computer, file in versions.uv.items()
            },
        },
    }
    text = json.dumps(description, indent=2)
    (project.release / "files" / INFO).write_text(f"{text}\n", encoding="utf-8")


def _dependencies(project: Project) -> list[str]:
    """Return what the Android library needs while an app runs, from the file that says it to Gradle."""
    name = Path(ANDROID_LIBRARY.format(version=project.versions.library)).name
    module = project.release / "files" / f"{name}.module"
    variants: list[dict[str, Any]] = json.loads(module.read_text(encoding="utf-8"))["variants"]
    (library,) = [
        variant
        for variant in variants
        if variant["attributes"]["org.gradle.category"] == "library"
        and variant["attributes"]["org.gradle.usage"] == "java-runtime"
    ]
    return sorted(
        f"{needed['group']}:{needed['module']}:{needed['version']['requires']}"
        for needed in library["dependencies"]
    )
