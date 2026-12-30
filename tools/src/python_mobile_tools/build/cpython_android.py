"""Fetches CPython for Android. python.org compiles it, so there is nothing to build here."""

from typing import TYPE_CHECKING

from python_mobile_tools.sources.download import extract, fetch

if TYPE_CHECKING:
    from pathlib import Path

    from python_mobile_tools.project import Project


def prefixes(project: Project) -> dict[str, Path]:
    """Return the folder with CPython's include/ and lib/ for every ABI."""
    versions = project.versions
    result = {}
    for abi, download in versions.android.items():
        # android/runtime/src/main/cpp/CMakeLists.txt compiles against these folders
        folder = project.android_build / f"Python-{versions.cpython.version}" / abi
        archive = fetch(download, project.downloads)
        prefix = folder / "prefix"
        if not (prefix / "lib" / f"libpython{versions.python_series}.so").is_file():
            extract(archive, folder)
        result[abi] = prefix
    return result
