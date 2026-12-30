"""Describes exceptions to the native layer."""

import traceback


def describe(error: BaseException) -> tuple[str, str, str]:
    """Return the type name, the message and the full traceback of an exception."""
    kind = type(error)
    name = (
        kind.__qualname__
        if kind.__module__ == "builtins"
        else f"{kind.__module__}.{kind.__qualname__}"
    )
    return name, _message(error), "".join(traceback.format_exception(error))


def _message(error: BaseException) -> str:
    try:
        return str(error)
    except Exception as nested:  # noqa: BLE001 - a broken __str__ must not hide the original error
        return f"<no message: {type(nested).__name__} in __str__>"
