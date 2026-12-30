import dataclasses

from python_mobile_tools.project import Project
from python_mobile_tools.publish.manifests import GRADLE_PLUGIN, outdated, render, write
from python_mobile_tools.sync.settings import Settings


def test_committed_manifests_are_current(repository: Project) -> None:
    assert outdated(repository) == []


def test_write_changes_only_what_is_outdated(project: Project) -> None:
    assert {path.relative_to(project.root).as_posix() for path in write(project)} == {
        "Package.swift",
        "python-mobile.podspec",
        "android/gradle.properties",
        f"{GRADLE_PLUGIN}/versions.properties",
        "examples/android/gradle.properties",
        "tools/src/python_mobile_tools/sync/settings.toml",
    }
    assert write(project) == []
    (project.root / "Package.swift").write_text("edited by hand", encoding="utf-8")
    assert [path.name for path in write(project)] == ["Package.swift"]


def test_unreleased_version_uses_the_local_binaries(repository: Project) -> None:
    versions = dataclasses.replace(repository.versions, artifacts={})
    assert "checksums: [String: String] = [:]\n" in render(versions)["Package.swift"]


def test_released_version_points_to_its_own_files(repository: Project) -> None:
    versions = dataclasses.replace(
        repository.versions, library="1.2.0", artifacts={"Python.xcframework.zip": "abc"}
    )
    files = render(versions)
    assert '[String: String] = ["Python": "abc"]\n' in files["Package.swift"]
    assert "/releases/download/1.2.0" in files["Package.swift"]
    assert "s.version = '1.2.0'" in files["python-mobile.podspec"]
    assert "libraryVersion=1.2.0\n" in files["android/gradle.properties"]


def test_gradle_plugin_knows_uv_for_every_computer(repository: Project) -> None:
    files = render(repository.versions)
    lines = files[f"{GRADLE_PLUGIN}/versions.properties"].splitlines()
    values = dict(line.split("=", 1) for line in lines if "=" in line)
    for computer, download in repository.versions.uv.items():
        assert values[f"uv.{computer}.sha256"] == download.sha256
        assert f"-{values['uv']}-" in values[f"uv.{computer}.url"]


def test_sync_knows_the_versions(repository: Project) -> None:
    settings, versions = Settings.load(), repository.versions
    assert settings.release == f"{versions.repository}/releases/download/{versions.library}"
    assert settings.python_series == versions.python_series


def test_swift_interpolation_survives_the_template(repository: Project) -> None:
    assert r"\(releases)/\(name).xcframework.zip" in render(repository.versions)["Package.swift"]
