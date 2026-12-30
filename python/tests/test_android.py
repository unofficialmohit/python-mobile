import ctypes
from collections.abc import Callable

import pytest

from python_mobile import android


def serve(monkeypatch: pytest.MonkeyPatch, answer: int | None) -> None:
    class Library:
        def __init__(self, name: str) -> None:
            assert name == "libpython_mobile.so"

        def __getattr__(self, name: str) -> Callable[[], int | None]:
            def function() -> int | None:
                return answer

            return function

    monkeypatch.setattr(ctypes, "CDLL", Library)


def test_returns_the_pointers_of_the_app(monkeypatch: pytest.MonkeyPatch) -> None:
    serve(monkeypatch, 0x7F00)
    assert android.java_vm() == 0x7F00
    assert android.connectivity_manager() == 0x7F00


def test_refuses_an_interpreter_without_app(monkeypatch: pytest.MonkeyPatch) -> None:
    serve(monkeypatch, None)
    with pytest.raises(RuntimeError, match="pm_java_vm"):
        android.java_vm()
