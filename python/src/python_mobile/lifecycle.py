"""Tells the app's Python code when the app goes to the background, and when it comes back.

The functions run one after another on a thread that exists only for them. So they don't wait for a call that is still
running, and the interface doesn't wait for them.
"""

import traceback

TYPE_CHECKING = False
if TYPE_CHECKING:
    from collections.abc import Callable

_functions: dict[str, list[Callable[[], object]]] = {"pause": [], "resume": []}


def on_pause[Function: Callable[[], object]](function: Function) -> Function:
    """Call a function whenever the app goes to the background. Also works as a decorator.

    Keep it short: iOS stops the whole app about 30 seconds later, and often sooner.
    """
    return _add("pause", function)


def on_resume[Function: Callable[[], object]](function: Function) -> Function:
    """Call a function whenever the app comes back. Also works as a decorator.

    On iOS that can include the moment in which the app opens for the first time.
    """
    return _add("resume", function)


def notify(event: str) -> None:
    """Call the functions for an event. Only the Swift and Kotlin layers use this."""
    for function in tuple(_functions[event]):
        try:
            function()
        except BaseException:  # noqa: BLE001 - also SystemExit: the other functions have to run
            traceback.print_exc()


def _add[Function: Callable[[], object]](event: str, function: Function) -> Function:
    if function not in _functions[event]:
        _functions[event].append(function)
    return function
