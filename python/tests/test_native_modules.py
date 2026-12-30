import sys
from importlib.machinery import ExtensionFileLoader

import pytest

from python_mobile.native_modules import FOLDER_VARIABLE, NativeModuleFinder, install


def test_finds_only_the_modules_it_was_given() -> None:
    finder = NativeModuleFinder("/app/base.apk!/lib/arm64-v8a", ["_ssl"])
    spec = finder.find_spec("_ssl")
    assert spec is not None
    assert spec.origin == "/app/base.apk!/lib/arm64-v8a/libpy__ssl.so"
    assert isinstance(spec.loader, ExtensionFileLoader)
    assert finder.find_spec("_other") is None


def test_install_reads_the_folder_of_this_app(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "meta_path", ["Python's own finder"])
    monkeypatch.setenv(FOLDER_VARIABLE, "/app/lib")
    install(["zlib"])
    _, finder = sys.meta_path  # behind Python's own finder, so that an app's own modules win
    assert isinstance(finder, NativeModuleFinder)
    spec = finder.find_spec("zlib")
    assert spec is not None
    assert spec.origin == "/app/lib/libpy_zlib.so"
