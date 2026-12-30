import io
import json
import shutil
import tempfile
import urllib.request
import zipfile
from collections.abc import Iterator
from email.message import Message
from pathlib import Path
from urllib.error import HTTPError

import pytest

from python_mobile_tools.publish import maven_central
from python_mobile_tools.publish.maven_central import MavenCentral, bundle
from python_mobile_tools.shell import run


class Server:
    """Answers like Maven Central, with one state after the other."""

    def __init__(self, *states: str) -> None:
        self.states = list(states)
        self.requests: list[tuple[str, str]] = []
        self.uploaded = b""

    def urlopen(self, request: urllib.request.Request, **_: object) -> io.BytesIO:
        path = request.full_url.removeprefix(maven_central.ADDRESS)
        self.requests.append((request.get_method(), path))
        assert request.get_header("Authorization") == "Bearer YWRhOnNlY3JldA=="
        if path.startswith("/upload"):
            assert isinstance(request.data, bytes)
            self.uploaded = request.data
            return io.BytesIO(b"id-1\n")
        if path.startswith("/status"):
            return io.BytesIO(
                json.dumps({"deploymentState": self.states.pop(0), "errors": "why"}).encode()
            )
        return io.BytesIO()


@pytest.fixture
def account(monkeypatch: pytest.MonkeyPatch) -> MavenCentral:
    monkeypatch.setenv("MAVEN_CENTRAL_USERNAME", "ada")
    monkeypatch.setenv("MAVEN_CENTRAL_PASSWORD", "secret")
    monkeypatch.setattr("time.sleep", lambda _: None)
    return MavenCentral.from_environment()


def test_an_upload_is_only_checked(
    account: MavenCentral, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = Server("PENDING", "VALIDATING", "VALIDATED")
    monkeypatch.setattr(urllib.request, "urlopen", server.urlopen)
    (tmp_path / "bundle.zip").write_bytes(b"contents")
    assert account.upload(tmp_path / "bundle.zip", "python-mobile 1.0.0") == "id-1"
    assert server.requests[0] == (
        "POST",
        "/upload?name=python-mobile+1.0.0&publishingType=USER_MANAGED",
    )
    assert b'name="bundle"; filename="bundle.zip"\r\n' in server.uploaded
    assert b"\r\n\r\ncontents\r\n--" in server.uploaded
    assert not any("deployment" in path for _, path in server.requests)


def test_publishes_and_drops(account: MavenCentral, monkeypatch: pytest.MonkeyPatch) -> None:
    server = Server("PUBLISHING", "PUBLISHED")
    monkeypatch.setattr(urllib.request, "urlopen", server.urlopen)
    account.publish("id-1")
    account.drop("id-2")
    assert server.requests[0] == ("POST", "/deployment/id-1")
    assert server.requests[-1] == ("DELETE", "/deployment/id-2")


def test_says_why_an_upload_failed(account: MavenCentral, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(urllib.request, "urlopen", Server("FAILED").urlopen)
    with pytest.raises(RuntimeError, match="refused the files: why"):
        account.publish("id-1")
    monkeypatch.setattr(maven_central, "WAIT_TIMEOUT", -1.0)
    monkeypatch.setattr(urllib.request, "urlopen", Server("PUBLISHING").urlopen)
    with pytest.raises(TimeoutError, match="still at PUBLISHING"):
        account.publish("id-1")

    def refuse(request: urllib.request.Request, timeout: float) -> object:
        raise HTTPError(request.full_url, 401, "no", Message(), io.BytesIO(b"wrong token"))

    monkeypatch.setattr(urllib.request, "urlopen", refuse)
    with pytest.raises(RuntimeError, match="answered 401: wrong token"):
        account.drop("id-1")


def test_signs_the_files_but_not_their_checksums(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = tmp_path / "maven" / "io"
    folder.mkdir(parents=True)
    for name in ("a.pom", "a.pom.sha1", "a.aar", "a.aar.md5"):
        (folder / name).write_text(name)
    monkeypatch.setattr(
        maven_central, "run", lambda command: Path(f"{command[-1]}.asc").write_text("signature")
    )
    archive = zipfile.ZipFile(bundle(tmp_path / "maven"))
    assert archive.namelist() == [
        f"io/{name}"
        for name in ("a.aar", "a.aar.asc", "a.aar.md5", "a.pom", "a.pom.asc", "a.pom.sha1")
    ]


@pytest.fixture
def key_folders() -> Iterator[Path]:
    """Return a folder for gpg's keys, with a short path, because gpg can't work with a long one."""
    with tempfile.TemporaryDirectory() as folder:
        yield Path(folder)
        for home in Path(folder).iterdir():
            run(["gpgconf", "--homedir", home, "--kill", "all"])


@pytest.mark.skipif(shutil.which("gpg") is None, reason="gpg isn't installed")
def test_gpg_accepts_the_signatures(
    key_folders: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("owner", "github"):
        (key_folders / name).mkdir(mode=0o700)
    gpg = ["gpg", "--batch", "--passphrase", ""]
    key = tmp_path / "key.asc"
    monkeypatch.setenv("GNUPGHOME", str(key_folders / "owner"))
    run([*gpg, "--quick-generate-key", "python-mobile", "rsa4096", "sign", "never"])
    run([*gpg, "--armor", "--output", key, "--export-secret-keys", "python-mobile"])

    monkeypatch.setenv("GNUPGHOME", str(key_folders / "github"))
    run(["gpg", "--batch", "--quiet", "--import", key])
    file = tmp_path / "maven" / "a.pom"
    file.parent.mkdir()
    file.write_text("contents")
    bundle(file.parent)
    run(["gpg", "--batch", "--verify", f"{file}.asc", file])
