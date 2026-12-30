from pathlib import Path

import pytest

from python_mobile_tools.project import Project


def test_versions_describe_downloads_by_hash(repository: Project) -> None:
    versions = repository.versions
    for download in (versions.cpython, *versions.android.values(), *versions.bundled):
        assert download.version in download.url
        assert download.url.startswith("https://")
        assert len(bytes.fromhex(download.sha256)) == 32


def test_python_series_is_the_first_two_numbers(repository: Project) -> None:
    versions = repository.versions
    assert versions.cpython.version.startswith(versions.python_series + ".")
    assert versions.python_series.count(".") == 1


def test_find_walks_up_to_the_repository(project: Project) -> None:
    folder = project.root / "a" / "b"
    folder.mkdir(parents=True)
    assert Project.find(folder) == project


def test_find_outside_a_repository(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match=r"versions\.toml"):
        Project.find(tmp_path)
