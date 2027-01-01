"""Changes the repository for a release: first the version numbers, and the hashes when its files exist."""

import re
import shutil
from typing import TYPE_CHECKING

from python_mobile_tools.lockfile import uv
from python_mobile_tools.publish import info, manifests
from python_mobile_tools.publish.assets import ZIP_FILES, check_complete, zip_hashes
from python_mobile_tools.shell import run
from python_mobile_tools.sources import python_org

if TYPE_CHECKING:
    from collections.abc import Callable
    from datetime import date
    from pathlib import Path

    from python_mobile_tools.project import Project

UNRELEASED = "## [Unreleased]\n"
STEPS = ("major", "minor", "patch")


def prepare(project: Project, wanted: str, python: str | None, today: date) -> str:
    """Give the repository its next version, with another Python if one is named, and return that version.

    `wanted` is `major`, `minor`, `patch` or an exact version.
    """
    versions = project.versions
    version = next_version(versions.library, wanted)
    if version == versions.library and versions.artifacts:
        raise ValueError(f"{version} is released already.")
    changes = {("library", "version"): version}
    changes |= {("artifacts", name): "" for name in ZIP_FILES}
    if python:
        changes["cpython", "version"] = python
        for name, (url, digest) in python_org.verified_files(versions, python).items():
            table = "cpython" if name == "source" else f"android.{name}"
            changes |= {(table, "url"): url, (table, "sha256"): digest}

    # the changelog comes first, because without any news there's no release, and then nothing may have changed
    news = f"- CPython {python}, up from {versions.cpython.version}." if python else ""
    _edit(project.root / "CHANGELOG.md", lambda text: add_to_changelog(text, version, news, today))
    _edit(project.root / "README.md", lambda text: show_in_readme(text, version))
    _edit(project.root / "versions.toml", lambda text: set_values(text, changes))
    run([uv(), "version", "--quiet", "--no-sync", "--package", "python-mobile-tools", version])
    manifests.write(project)
    return version


def finish(project: Project) -> Path:
    """Put the hashes of the finished files into the manifests, and return the text for the release's page."""
    check_complete(project)
    changes = {("artifacts", name): digest for name, digest in zip_hashes(project).items()}
    _edit(project.root / "versions.toml", lambda text: set_values(text, changes))
    manifests.write(project)
    info.write(project)
    # CocoaPods uses the folder Specs as its index. A version's file is written only here, so it never changes later
    index = project.root / "Specs" / "python-mobile" / project.versions.library
    index.mkdir(parents=True, exist_ok=True)
    shutil.copy(project.root / manifests.PODSPEC, index)
    notes = project.release / "notes.md"
    changelog = (project.root / "CHANGELOG.md").read_text(encoding="utf-8")
    notes.write_text(notes_of(changelog, project.versions.library), encoding="utf-8")
    return notes


def next_version(current: str, wanted: str) -> str:
    """Return the version that follows, for a step such as `minor`. An exact version has to be newer."""
    numbers = _numbers(current)
    if wanted in STEPS:
        step = STEPS.index(wanted)
        numbers = (*numbers[:step], numbers[step] + 1, *[0] * (len(STEPS) - step - 1))
        return ".".join(map(str, numbers))
    if not re.fullmatch(r"\d+\.\d+\.\d+", wanted) or _numbers(wanted) < numbers:
        raise ValueError(f"{wanted!r} is no version after {current}, nor major, minor or patch.")
    return wanted


def set_values(text: str, changes: dict[tuple[str, str], str]) -> str:
    """Replace values in a TOML file by table and key. The comments stay, which a TOML library would drop."""
    lines = text.splitlines(keepends=True)
    missing = dict(changes)
    table = ""
    for number, line in enumerate(lines):
        if header := re.match(r"\[+([^\[\]]+)\]", line):
            table = header[1]
        elif entry := re.match(r'"?([\w.-]+)"? = ', line):
            value = missing.pop((table, entry[1]), None)
            if value is not None:
                lines[number] = f'{entry[0]}"{value}"\n'
    if missing:
        raise KeyError(f"versions.toml has no {', '.join('.'.join(key) for key in missing)}")
    return "".join(lines)


def add_to_changelog(text: str, version: str, news: str, today: date) -> str:
    """Turn what is unreleased into the entry of a version, together with one more line of news."""
    before, unreleased, after = text.partition(UNRELEASED)
    entry, older_heading, older = after.partition("\n## [")
    changed = "### Changed\n\n"
    if news and changed in entry:
        entry = entry.replace(changed, f"{changed}{news}\n", 1)
    elif news:
        entry = f"{entry.rstrip()}\n\n{changed}{news}\n"
    if not unreleased or not entry.strip():
        raise RuntimeError(
            "CHANGELOG.md says nothing under [Unreleased], so there's no release to make."
        )
    heading = f"\n## [{version}] - {today.isoformat()}\n"
    return f"{before}{unreleased}{heading}\n{entry.lstrip()}{older_heading}{older}"


def notes_of(changelog: str, version: str) -> str:
    """Return what the changelog says about one version."""
    _, _, after = changelog.partition(f"\n## [{version}]")
    entry = after.partition("\n## [")[0]
    return entry.partition("\n")[2].strip() + "\n"


def show_in_readme(text: str, version: str) -> str:
    """Let the installation instructions name the newest version."""
    major, minor, _ = version.split(".")
    text = re.sub(r'(\.python-mobile"\) version ")[^"]+', rf"\g<1>{version}", text)
    return re.sub(r"(pod 'python-mobile', '~> )[^']+", rf"\g<1>{major}.{minor}", text)


def _edit(path: Path, change: Callable[[str], str]) -> None:
    path.write_text(change(path.read_text(encoding="utf-8")), encoding="utf-8")


def _numbers(version: str) -> tuple[int, ...]:
    return tuple(map(int, version.split(".")))
