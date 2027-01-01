"""Downloads files and refuses the ones whose hash is not the expected one."""

import hashlib
import http.client
import logging
import shutil
import tarfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from python_mobile_tools.project import Download

log = logging.getLogger(__name__)

ATTEMPTS = 4
TIMEOUT = 20.0  # seconds without any data
SERVER_ERROR = 500
ZIP_SUFFIXES = (".aar", ".whl", ".zip")


class ChecksumError(RuntimeError):
    """A downloaded file is not the one versions.toml describes."""


def sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def fetch(download: Download, folder: Path) -> Path:
    """Return the verified local copy of a download, fetching it when it is missing."""
    target = folder / download.filename
    if target.is_file() and sha256(target) == download.sha256:
        return target

    log.info("Downloading %s %s", download.name, download.version)
    folder.mkdir(parents=True, exist_ok=True)
    # a place of its own, because builds that run at the same time may download the same file
    with TemporaryDirectory(prefix=".download-", dir=folder) as temporary:
        partial = Path(temporary) / target.name
        save(download.url, partial)
        actual = sha256(partial)
        if actual != download.sha256:
            raise ChecksumError(
                f"{download.filename}: expected sha256 {download.sha256}, got {actual}."
            )
        return partial.replace(target)


def save(url: str, target: Path) -> None:
    """Download a file, and start over when the connection breaks. A wrong address fails at once.

    Nothing here checks the contents: `fetch` does, for files whose hash is known.
    """
    if not url.startswith("https://"):
        raise ValueError(f"Only https downloads are allowed, not {url}")
    for remaining in reversed(range(ATTEMPTS)):
        try:
            with (
                urllib.request.urlopen(url, timeout=TIMEOUT) as response,
                target.open("wb") as file,
            ):
                shutil.copyfileobj(response, file)
        except urllib.error.HTTPError as error:
            if error.code < SERVER_ERROR or not remaining:
                raise RuntimeError(f"Can't download {url}: {error}") from error
        except (OSError, http.client.HTTPException) as error:
            if not remaining:
                raise RuntimeError(f"Can't download {url}: {error}") from error
        else:
            return
        log.info("Trying again: %s", url)


def fetch_text(url: str) -> str:
    """Return a text file from the internet, one whose contents nothing here knows in advance."""
    if not url.startswith("https://"):
        raise ValueError(f"Only https downloads are allowed, not {url}")
    with urllib.request.urlopen(url, timeout=TIMEOUT) as response:
        text: str = response.read().decode("utf-8")
    return text


def extract(archive: Path, folder: Path) -> None:
    """Unpack an archive, a .tar.* or any kind of zip file; nothing can be written outside `folder`."""
    folder.mkdir(parents=True, exist_ok=True)
    if archive.suffix in ZIP_SUFFIXES:
        with zipfile.ZipFile(archive) as content:
            content.extractall(folder)  # noqa: S202 - zipfile drops ".." and absolute paths itself
    else:
        with tarfile.open(archive) as tar:
            tar.extractall(folder, filter="data")
