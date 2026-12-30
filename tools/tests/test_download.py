import hashlib
import io
import tarfile
import threading
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from email.message import Message
from pathlib import Path
from urllib.error import HTTPError

import pytest

from python_mobile_tools.project import Download
from python_mobile_tools.sources.download import ATTEMPTS, ChecksumError, extract, fetch, fetch_text

CONTENT = b"content"


def download(url: str = "https://example.com/file.tar", content: bytes = CONTENT) -> Download:
    return Download("file", "1.0", url, hashlib.sha256(content).hexdigest())


@pytest.fixture
def requests(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Answer every request with CONTENT and record its address."""
    seen: list[str] = []

    def urlopen(url: str, timeout: float) -> io.BytesIO:
        seen.append(url)
        return io.BytesIO(CONTENT)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return seen


def test_downloads_once(tmp_path: Path, requests: list[str]) -> None:
    first = fetch(download(), tmp_path / "new")
    assert first.read_bytes() == CONTENT
    assert fetch(download(), tmp_path / "new") == first
    assert len(requests) == 1


def test_downloads_the_same_file_twice_at_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Builds of one package for several processors start together, and all need its source."""
    together = threading.Barrier(3, timeout=10)

    class Response(io.BytesIO):
        def close(self) -> None:
            if not self.closed:
                together.wait()  # everybody has finished writing before anybody goes on
            super().close()

    monkeypatch.setattr(urllib.request, "urlopen", lambda *_, **__: Response(CONTENT))
    with ThreadPoolExecutor(3) as pool:
        files = list(pool.map(lambda _: fetch(download(), tmp_path), range(3)))
    assert files == [tmp_path / "file.tar"] * 3
    assert [path.name for path in tmp_path.iterdir()] == ["file.tar"]
    assert files[0].read_bytes() == CONTENT


def failing(error: Exception, times: int, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Answer with CONTENT only after an error has occurred so many times."""
    seen: list[str] = []

    def urlopen(url: str, timeout: float) -> io.BytesIO:
        seen.append(url)
        if len(seen) <= times:
            raise error
        return io.BytesIO(CONTENT)

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    return seen


def test_tries_again_when_the_connection_breaks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = failing(TimeoutError("timed out"), 2, monkeypatch)
    assert fetch(download(), tmp_path).read_bytes() == CONTENT
    assert len(seen) == 3


@pytest.mark.parametrize(
    ("error", "tries"),
    [
        (TimeoutError("timed out"), ATTEMPTS),
        (HTTPError("u", 503, "busy", Message(), None), ATTEMPTS),
        (HTTPError("u", 404, "not found", Message(), None), 1),
    ],
)
def test_gives_up_with_the_address(
    error: Exception, tries: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = failing(error, ATTEMPTS, monkeypatch)
    with pytest.raises(RuntimeError, match=r"Can't download https://example\.com/file\.tar"):
        fetch(download(), tmp_path)
    assert len(seen) == tries


def test_reads_text_only_over_https(requests: list[str]) -> None:
    assert fetch_text("https://example.com/index") == "content"
    with pytest.raises(ValueError, match="Only https"):
        fetch_text("http://example.com/index")


def test_replaces_a_damaged_file(tmp_path: Path, requests: list[str]) -> None:
    (tmp_path / "file.tar").write_bytes(b"half")
    assert fetch(download(), tmp_path).read_bytes() == CONTENT


def test_wrong_hash_leaves_nothing_behind(tmp_path: Path, requests: list[str]) -> None:
    with pytest.raises(ChecksumError, match=r"file\.tar: expected sha256"):
        fetch(download(content=b"other"), tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_refuses_plain_http(tmp_path: Path, requests: list[str]) -> None:
    with pytest.raises(ValueError, match="only https"):
        fetch(download("http://example.com/file.tar"), tmp_path)
    assert requests == []


def test_extracts_both_archive_kinds(tmp_path: Path) -> None:
    with zipfile.ZipFile(tmp_path / "a.whl", "w") as wheel:
        wheel.writestr("package/module.py", "x = 1")
    with tarfile.open(tmp_path / "b.tar.xz", "w:xz") as tar:
        tar.add(tmp_path / "a.whl", "inside.whl")
    extract(tmp_path / "a.whl", tmp_path / "out")
    extract(tmp_path / "b.tar.xz", tmp_path / "out")
    assert (tmp_path / "out/package/module.py").is_file()
    assert (tmp_path / "out/inside.whl").is_file()


def test_archive_cannot_write_outside(tmp_path: Path) -> None:
    with tarfile.open(tmp_path / "bad.tar", "w") as tar:
        tar.addfile(tarfile.TarInfo("../escaped"))
    with pytest.raises(tarfile.OutsideDestinationError):
        extract(tmp_path / "bad.tar", tmp_path / "out")
