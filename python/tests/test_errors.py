import json

from python_mobile.errors import describe


def raised(error: Exception) -> Exception:
    try:
        raise error  # noqa: TRY301
    except Exception as caught:  # noqa: BLE001
        return caught


def test_builtin_exception() -> None:
    kind, message, trace = describe(raised(ValueError("bad")))
    assert (kind, message) == ("ValueError", "bad")
    assert "test_errors.py" in trace


def test_other_exceptions_name_their_module() -> None:
    assert describe(json.JSONDecodeError("m", "d", 0))[0] == "json.decoder.JSONDecodeError"


def test_exception_that_cannot_be_printed() -> None:
    class BrokenError(Exception):
        def __str__(self) -> str:
            raise RuntimeError

    assert describe(BrokenError())[1] == "<no message: RuntimeError in __str__>"
