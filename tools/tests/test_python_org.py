import dataclasses
import urllib.request
from email.message import Message
from pathlib import Path
from urllib.error import HTTPError

import pytest

from python_mobile_tools.project import Download, Project, Versions
from python_mobile_tools.sources import python_org
from python_mobile_tools.sources.download import sha256


@pytest.fixture
def versions(repository: Project) -> Versions:
    """What versions.toml would say with Python 3.15.2."""
    now = repository.versions

    def older(download: Download) -> Download:
        url = download.url.replace(now.cpython.version, "3.15.2")
        return dataclasses.replace(download, version="3.15.2", url=url)

    android = {abi: older(download) for abi, download in now.android.items()}
    return dataclasses.replace(now, cpython=older(now.cpython), android=android)


def publish(monkeypatch: pytest.MonkeyPatch, tags: list[str], *, missing: str = "nothing") -> None:
    """Let the internet have these tags, and every file but the missing one."""

    def urlopen(request: urllib.request.Request, timeout: float) -> object:
        if missing in request.full_url:
            raise HTTPError(request.full_url, 404, "not found", Message(), None)
        return memoryview(b"")

    listing = "".join(f"0123\trefs/tags/{tag}\n" for tag in tags)
    monkeypatch.setattr(python_org, "run", lambda _: listing)
    monkeypatch.setattr(urllib.request, "urlopen", urlopen)


def test_finds_the_newest_final_patch(versions: Versions, monkeypatch: pytest.MonkeyPatch) -> None:
    publish(monkeypatch, ["v3.15.2", "v3.15.10", "v3.15.9", "v3.15.11rc1", "v3.14.99", "v3.16.0a3"])
    assert python_org.next_patch(versions) == "3.15.10"
    assert python_org.next_series(versions) is None


def test_ignores_what_we_already_have(versions: Versions, monkeypatch: pytest.MonkeyPatch) -> None:
    publish(monkeypatch, ["v3.15.1", "v3.15.2"])
    assert python_org.next_patch(versions) is None


def test_waits_until_every_file_is_published(
    versions: Versions, monkeypatch: pytest.MonkeyPatch
) -> None:
    publish(monkeypatch, ["v3.15.2", "v3.15.3"], missing="x86_64-linux-android.tar.gz.sigstore")
    assert python_org.next_patch(versions) is None


def test_reports_a_later_series(versions: Versions, monkeypatch: pytest.MonkeyPatch) -> None:
    publish(monkeypatch, ["v3.15.2", "v3.16.0"])
    assert python_org.next_series(versions) == "3.16.0"
    assert python_org.next_patch(versions) is None


def test_checks_who_signed_every_file(
    versions: Versions, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    checked: list[str] = []

    def run(command: list[object]) -> str:
        words = [str(word) for word in command]
        assert words[words.index("--cert-identity") + 1] == "hugo@python.org"
        assert words[words.index("--bundle") + 1] == f"{words[-1]}.sigstore"
        checked.append(Path(words[-1]).name)
        return ""

    monkeypatch.setattr(python_org, "run", run)
    monkeypatch.setattr(python_org, "save", lambda url, path: path.write_text(url))
    files = python_org.verified_files(versions, "3.15.3")
    assert set(files) == {"source", "arm64-v8a", "x86_64"}
    assert checked[0] == "Python-3.15.3.tar.xz"
    assert len(checked) == 3
    url, digest = files["x86_64"]
    (tmp_path / "file").write_text(url)
    assert url.endswith("/3.15.3/python-3.15.3-x86_64-linux-android.tar.gz")
    assert digest == sha256(tmp_path / "file")
