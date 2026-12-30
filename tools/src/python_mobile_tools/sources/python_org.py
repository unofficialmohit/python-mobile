"""Finds new Python versions, and checks that their files come from the people who make Python."""

import logging
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from python_mobile_tools.shell import run
from python_mobile_tools.sources.download import TIMEOUT, save, sha256

if TYPE_CHECKING:
    from collections.abc import Iterable

    from python_mobile_tools.project import Versions

log = logging.getLogger(__name__)

REPOSITORY = "https://github.com/python/cpython"
NOT_FOUND = 404

# Who signs the files of a series: https://www.python.org/downloads/metadata/sigstore/
RELEASE_MANAGERS = {"3.15": "hugo@python.org"}
SIGNED_IN_WITH = "https://github.com/login/oauth"


def next_patch(versions: Versions) -> str | None:
    """Return the newest patch release of our series, if it is newer than ours and completely published."""
    current = versions.cpython.version
    series = _numbers(current)[:2]
    newest = max(version for version in _final_versions() if version[:2] == series)
    if newest <= _numbers(current):
        return None
    name = _text(newest)
    missing = [url for url in _files(versions, name).values() if not _exists(f"{url}.sigstore")]
    if missing:
        log.info("Python %s is not completely published yet: %s is missing.", name, missing[0])
        return None
    return name


def next_series(versions: Versions) -> str | None:
    """Return the newest Python of a later series, such as 3.16.0, if there is a final one."""
    newest = max(_final_versions())
    return _text(newest) if newest[:2] > _numbers(versions.cpython.version)[:2] else None


def verified_files(versions: Versions, version: str) -> dict[str, tuple[str, str]]:
    """Return the address and hash of every file of a version, after a check of who signed it."""
    series = version.rpartition(".")[0]
    with TemporaryDirectory() as folder:
        return {
            name: (url, _verified_hash(url, series, Path(folder)))
            for name, url in _files(versions, version).items()
        }


def _verified_hash(url: str, series: str, folder: Path) -> str:
    file = folder / url.rsplit("/", 1)[-1]
    signature = folder / f"{file.name}.sigstore"
    log.info("Downloading %s", url)
    save(url, file)
    save(f"{url}.sigstore", signature)
    run(
        [
            *(sys.executable, "-m", "sigstore", "verify", "identity"),
            *("--bundle", signature),
            *("--cert-identity", RELEASE_MANAGERS[series]),
            *("--cert-oidc-issuer", SIGNED_IN_WITH),
            file,
        ]
    )
    return sha256(file)


def _files(versions: Versions, version: str) -> dict[str, str]:
    """Return the addresses that our files have in another version, by processor type or `source`."""
    ours = {"source": versions.cpython, **versions.android}
    return {
        name: download.url.replace(versions.cpython.version, version)
        for name, download in ours.items()
    }


def _final_versions() -> Iterable[tuple[int, ...]]:
    """Return every version of Python 3 that is neither an alpha, a beta nor a release candidate."""
    tags = run(["git", "ls-remote", "--tags", "--refs", REPOSITORY, "v3.*"])
    return map(_numbers, re.findall(r"refs/tags/v(\d+\.\d+\.\d+)$", tags, re.MULTILINE))


def _exists(url: str) -> bool:
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=TIMEOUT):
            return True
    except urllib.error.HTTPError as error:
        with error:
            if error.code == NOT_FOUND:
                return False
        raise


def _numbers(version: str) -> tuple[int, ...]:
    return tuple(map(int, version.split(".")))


def _text(version: tuple[int, ...]) -> str:
    return ".".join(map(str, version))
