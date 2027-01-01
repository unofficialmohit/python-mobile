import json
import shutil
import tomllib
import zipfile
from datetime import date
from pathlib import Path

import pytest

from python_mobile_tools.own_builds import index_name
from python_mobile_tools.project import Project
from python_mobile_tools.publish import assets, info, manifests, release
from python_mobile_tools.publish.release import (
    add_to_changelog,
    next_version,
    notes_of,
    set_values,
    show_in_readme,
)
from python_mobile_tools.sources import python_org
from python_mobile_tools.sources.download import sha256

TODAY = date(2027, 2, 3)


def variant(category: str, usage: str, *needs: str) -> dict[str, object]:
    return {
        "attributes": {"org.gradle.category": category, "org.gradle.usage": usage},
        "dependencies": [
            {"group": group, "module": module, "version": {"requires": version}}
            for group, module, version in (need.split(":") for need in needs)
        ],
    }


# the parts of Gradle's file about the library that matter here
MODULE = {
    "variants": [
        variant("library", "java-api", "org.example:one:1.0"),
        variant("library", "java-runtime", "org.example:two:2.0", "org.example:one:1.0"),
        variant("documentation", "java-runtime"),
    ]
}
CHANGELOG = """# Changelog

## [Unreleased]

### Added

- Something.

## [1.2.0] - 2027-01-01

- Older.
"""


@pytest.mark.parametrize(
    ("wanted", "expected"),
    [
        ("major", "2.0.0"),
        ("minor", "1.3.0"),
        ("patch", "1.2.4"),
        ("1.2.3", "1.2.3"),
        ("1.10.0", "1.10.0"),
    ],
)
def test_next_version(wanted: str, expected: str) -> None:
    assert next_version("1.2.3", wanted) == expected


@pytest.mark.parametrize("wanted", ["1.2.2", "1.3", "v1.3.0", "newest"])
def test_refuses_a_wrong_version(wanted: str) -> None:
    with pytest.raises(ValueError, match="no version after"):
        next_version("1.2.3", wanted)


def test_changes_values_and_keeps_comments() -> None:
    text = '# about\n[a]\nx = "1" \n[[list]]\nx = "1"\n[b.c]\n"x.y" = ""\n'
    changed = set_values(text, {("a", "x"): "2", ("b.c", "x.y"): "3"})
    assert changed == '# about\n[a]\nx = "2"\n[[list]]\nx = "1"\n[b.c]\n"x.y" = "3"\n'
    with pytest.raises(KeyError, match=r"no a\.z"):
        set_values(text, {("a", "z"): "2"})


def test_changelog_entry_of_a_new_python() -> None:
    text = add_to_changelog(CHANGELOG, "1.3.0", "- CPython 3.15.4.", TODAY)
    assert "## [Unreleased]\n\n## [1.3.0] - 2027-02-03\n\n### Added\n" in text
    assert (
        notes_of(text, "1.3.0") == "### Added\n\n- Something.\n\n### Changed\n\n- CPython 3.15.4.\n"
    )
    assert notes_of(text, "1.2.0") == "- Older.\n"
    # the next one has nothing else to report
    text = add_to_changelog(text, "1.4.0", "- CPython 3.15.5.", TODAY)
    assert notes_of(text, "1.4.0") == "### Changed\n\n- CPython 3.15.5.\n"
    with pytest.raises(RuntimeError, match="no release to make"):
        add_to_changelog(text, "1.4.1", "", TODAY)


def test_changelog_joins_other_changes() -> None:
    text = "## [Unreleased]\n\n### Changed\n\n- Faster.\n"
    text = add_to_changelog(text, "1.3.0", "- CPython 3.15.4.", TODAY)
    assert notes_of(text, "1.3.0") == "### Changed\n\n- CPython 3.15.4.\n- Faster.\n"


def test_readme_names_the_version(repository: Project) -> None:
    text = show_in_readme((repository.root / "README.md").read_text(encoding="utf-8"), "7.8.9")
    assert 'id("io.github.unofficialmohit.python-mobile") version "7.8.9"' in text
    assert "pod 'python-mobile', '~> 7.8'" in text


@pytest.fixture
def built(repository: Project, project: Project, monkeypatch: pytest.MonkeyPatch) -> Project:
    """A repository in which everything for version 9.1.0 is prepared and built."""
    root = project.root
    for name in ("CHANGELOG.md", "README.md", "LICENSE"):
        shutil.copy(repository.root / name, root)
    changelog = root / "CHANGELOG.md"
    text = changelog.read_text(encoding="utf-8")
    changelog.write_text(f"## [Unreleased]\n\n- News.\n\n{text.partition('## [Unreleased]')[2]}")
    monkeypatch.setattr(
        python_org,
        "verified_files",
        lambda versions, python: {
            name: (f"https://example.com/{python}/{name}", f"hash of {name}")
            for name in ("source", *versions.android)
        },
    )
    commands: list[list[object]] = []
    monkeypatch.setattr(release, "run", commands.append)
    assert release.prepare(project, "9.1.0", "3.15.99", TODAY) == "9.1.0"
    assert commands[0][-2:] == ["python-mobile-tools", "9.1.0"]

    (root / "native" / "CPythonRuntime").mkdir(parents=True)
    (root / "ios" / "Sources" / "PythonMobile").mkdir(parents=True)
    (root / "ios" / "Sources" / "PythonMobile" / "Python.swift").touch()
    (project.ios_artifacts / "Python.xcframework").mkdir(parents=True)
    (project.ios_artifacts / "Python.xcframework" / "Info.plist").touch()
    for name in assets.MAVEN_FILES:
        file = root / "build" / "maven" / assets.MAVEN_GROUP / name.format(version="9.1.0")
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(MODULE) if file.suffix == ".module" else "")
    project.own_packages.mkdir(parents=True)
    for platform in ("ios", "android"):
        wheel = project.own_packages / f"a-{platform}.whl"
        wheel.write_text(platform)
        (project.own_packages / index_name(platform)).write_text(
            f'python = "{project.versions.python_series}"\n[packages.a]\nversion = "1"\n'
            f'wheels.x = {{ file = "{wheel.name}", sha256 = "{sha256(wheel)}" }}\n'
        )

    def build(command: list[object]) -> None:
        for end in ("-py3-none-any.whl", ".tar.gz"):
            path = project.release / "pypi" / f"python_mobile_tools-9.1.0{end}"
            path.parent.mkdir(exist_ok=True)
            path.touch()

    monkeypatch.setattr(assets, "run", build)
    return project


def test_a_refused_release_changes_nothing(built: Project) -> None:
    before = (built.root / "versions.toml").read_text()
    with pytest.raises(RuntimeError, match="no release to make"):
        release.prepare(built, "patch", None, TODAY)
    assert (built.root / "versions.toml").read_text() == before


def test_prepares_another_python(built: Project) -> None:
    versions = built.versions
    assert (versions.library, versions.cpython.version) == ("9.1.0", "3.15.99")
    assert versions.cpython.sha256 == "hash of source"
    assert versions.android["x86_64"].url == "https://example.com/3.15.99/x86_64"
    assert versions.artifacts == {}
    assert "s.version = '9.1.0'" in (built.root / "python-mobile.podspec").read_text()
    assert not (built.root / "Specs").exists()  # the files don't exist yet
    changelog = (built.root / "CHANGELOG.md").read_text()
    assert "- CPython 3.15.99, up from 3.15." in changelog


def test_finishes_a_complete_release(built: Project) -> None:
    for pack in (assets.pack_ios, assets.pack_android, assets.pack_tools):
        pack(built)
    notes = release.finish(built)
    assert "CPython 3.15.99" in notes.read_text()

    files = built.release / "files"
    spm, pod = sha256(files / assets.FOR_SPM), sha256(files / assets.FOR_COCOAPODS)
    assert f'"Python": "{spm}"' in (built.root / "Package.swift").read_text()
    published = built.root / "Specs" / "python-mobile" / "9.1.0" / "python-mobile.podspec"
    address = f"{built.versions.repository}/releases/download/9.1.0/{assets.FOR_COCOAPODS}"
    assert f"{{ :http => '{address}', :sha256 => '{pod}' }}" in published.read_text()

    published.write_text("what everybody has")
    manifests.write(built)
    assert published.read_text() == "what everybody has"  # only a release may write there

    assert zipfile.ZipFile(files / assets.FOR_SPM).namelist() == ["Python.xcframework/Info.plist"]
    assert zipfile.ZipFile(files / assets.FOR_COCOAPODS).namelist() == [
        "LICENSE",
        "ios/Sources/PythonMobile/Python.swift",
        "build/ios/artifacts/Python.xcframework/Info.plist",
    ]
    assert tomllib.loads((files / index_name("ios")).read_text())["packages"]["a"]
    assert (files / "a-android.whl").is_file()
    for name in ("python-mobile-9.1.0.aar", "python-mobile-gradle-plugin-9.1.0.jar"):
        assert (files / name).is_file()
        assert (files / name).with_suffix(".module").is_file()

    described = json.loads((files / info.INFO).read_text())
    computers = described.pop("uv")["files"]
    assert computers["linux-x86_64"]["sha256"] == built.versions.uv["linux-x86_64"].sha256
    assert described == {
        "version": "9.1.0",
        "repository": built.versions.repository,
        "python": "3.15.99",
        "pythonSeries": "3.15",
        "android": {"dependencies": ["org.example:one:1.0", "org.example:two:2.0"]},
        "ios": {assets.FOR_SPM: spm, assets.FOR_COCOAPODS: pod},
    }


def test_releases_a_version_only_once(built: Project) -> None:
    for pack in (assets.pack_ios, assets.pack_android, assets.pack_tools):
        pack(built)
    release.finish(built)
    with pytest.raises(ValueError, match="released already"):
        release.prepare(built, "9.1.0", None, TODAY)


@pytest.mark.parametrize("left_out", ["ios", "android", "tools"])
def test_refuses_an_incomplete_release(built: Project, left_out: str) -> None:
    packs = {"ios": assets.pack_ios, "android": assets.pack_android, "tools": assets.pack_tools}
    for name, pack in packs.items():
        if name != left_out:
            pack(built)
    with pytest.raises(FileNotFoundError, match="The release has no"):
        release.finish(built)
    assert built.versions.artifacts == {}


def test_refuses_a_changed_package(built: Project) -> None:
    for pack in (assets.pack_ios, assets.pack_android, assets.pack_tools):
        pack(built)
    (built.release / "files" / "a-android.whl").write_text("something else")
    with pytest.raises(RuntimeError, match="isn't the file"):
        release.finish(built)


def test_refuses_links(built: Project) -> None:
    (built.ios_artifacts / "Python.xcframework" / "link").symlink_to(Path("Info.plist"))
    with pytest.raises(RuntimeError, match="is a link"):
        assets.pack_ios(built)
