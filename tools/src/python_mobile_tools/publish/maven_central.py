"""Uploads the Android library to Maven Central: https://central.sonatype.org/publish/publish-portal-api/

An upload is only checked at first. Publishing it is a second step, and nobody can undo that one.
"""

import base64
import json
import logging
import os
import time
import urllib.request
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from urllib.error import HTTPError
from urllib.parse import urlencode
from zipfile import ZIP_STORED, ZipFile

from python_mobile_tools.shell import run

if TYPE_CHECKING:
    from pathlib import Path

log = logging.getLogger(__name__)

ADDRESS = "https://central.sonatype.com/api/v1/publisher"
CHECKSUMS = (".md5", ".sha1", ".sha256", ".sha512")
REQUEST_TIMEOUT = 300.0
WAIT_TIMEOUT = 45 * 60.0
WAIT_BETWEEN = 15.0


def bundle(folder: Path) -> Path:
    """Sign every file of a Maven repository with the key that gpg has, and pack all of them."""
    for path in sorted(folder.rglob("*")):
        if path.is_file() and path.suffix not in (*CHECKSUMS, ".asc"):
            run(["gpg", "--batch", "--yes", "--armor", "--detach-sign", path])
    target = folder.with_name("maven-bundle.zip")
    with ZipFile(target, "w", ZIP_STORED) as archive:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(folder))
    return target


@dataclass(frozen=True)
class MavenCentral:
    """An account that may publish our files."""

    token: str

    @classmethod
    def from_environment(cls) -> MavenCentral:
        """Read the user token, which https://central.sonatype.com/usertoken creates."""
        pair = f"{os.environ['MAVEN_CENTRAL_USERNAME']}:{os.environ['MAVEN_CENTRAL_PASSWORD']}"
        return cls(base64.b64encode(pair.encode()).decode())

    def upload(self, file: Path, name: str) -> str:
        """Upload a bundle, wait until Maven Central has checked it, and return the number of the upload."""
        edge = f"python-mobile-{time.time_ns()}"
        head = (
            f'--{edge}\r\nContent-Disposition: form-data; name="bundle"; filename="{file.name}"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n"
        )
        body = b"".join([head.encode(), file.read_bytes(), f"\r\n--{edge}--\r\n".encode()])
        query = urlencode({"name": name, "publishingType": "USER_MANAGED"})
        kind = f"multipart/form-data; boundary={edge}"
        deployment = self._request("POST", f"upload?{query}", body, kind).strip()
        self._wait(deployment, "VALIDATED")
        return deployment

    def publish(self, deployment: str) -> None:
        """Publish an upload that passed its checks, and wait until everybody can download it."""
        self._request("POST", f"deployment/{deployment}")
        self._wait(deployment, "PUBLISHED")

    def drop(self, deployment: str) -> None:
        """Delete an upload that isn't published."""
        self._request("DELETE", f"deployment/{deployment}")

    def _wait(self, deployment: str, wanted: str) -> None:
        deadline = time.monotonic() + WAIT_TIMEOUT
        while True:
            status: dict[str, Any] = json.loads(self._request("POST", f"status?id={deployment}"))
            state = status["deploymentState"]
            log.info("Maven Central: %s", state)
            if state == wanted:
                return
            if state == "FAILED":
                raise RuntimeError(f"Maven Central refused the files: {status.get('errors')}")
            if time.monotonic() > deadline:
                raise TimeoutError(f"Maven Central is still at {state}, not at {wanted}.")
            time.sleep(WAIT_BETWEEN)

    def _request(self, method: str, path: str, body: bytes = b"", kind: str = "") -> str:
        request = urllib.request.Request(f"{ADDRESS}/{path}", data=body, method=method)  # noqa: S310
        request.add_header("Authorization", f"Bearer {self.token}")
        if kind:
            request.add_header("Content-Type", kind)
        try:
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:  # noqa: S310
                answer: str = response.read().decode("utf-8")
        except HTTPError as error:
            with error:
                reason = error.read().decode("utf-8", errors="replace")[:1000]
            raise RuntimeError(f"Maven Central answered {error.code}: {reason}") from error
        return answer
