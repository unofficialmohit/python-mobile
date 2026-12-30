import os
import sys

import certifi
import pytest

from python_mobile.paths import MODULES_VARIABLE, activate
from python_mobile.startup import configure


@pytest.fixture(autouse=True)
def clean_state(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", ["/stdlib"])
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.setenv(MODULES_VARIABLE, "")


def test_app_modules_come_first_and_only_once() -> None:
    configure(["/app", "/more"], {})
    configure(["/app"], {})
    assert sys.path == ["/app", "/more", "/stdlib"]


def test_later_interpreters_get_the_app_modules_too(monkeypatch: pytest.MonkeyPatch) -> None:
    configure(["/app", "/more"], {})
    monkeypatch.setattr(sys, "path", ["/stdlib"])  # what a new interpreter starts with
    activate()
    assert sys.path == ["/app", "/more", "/stdlib"]


def test_bundled_certificates_are_the_default() -> None:
    configure([], {})
    assert os.environ["SSL_CERT_FILE"] == certifi.where()


def test_app_can_choose_its_certificates(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PM_OTHER", "")
    monkeypatch.setattr(certifi, "where", lambda: pytest.fail("reads the bundled certificates"))
    configure([], {"SSL_CERT_FILE": "/own.pem", "PM_OTHER": "1"})
    assert os.environ["SSL_CERT_FILE"] == "/own.pem"
    assert os.environ["PM_OTHER"] == "1"
