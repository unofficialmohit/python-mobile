"""Gives compiled packages the objects of an Android app that they need to reach the system.

Both are pointers for use with JNI, which stay valid as long as the app runs.
"""

import ctypes


def java_vm() -> int:
    """Return the `JavaVM *` of this app."""
    return _call("pm_java_vm")


def connectivity_manager() -> int:
    """Return the `jobject` of the app's android.net.ConnectivityManager, which knows the network's DNS servers."""
    return _call("pm_connectivity_manager")


def _call(name: str) -> int:
    function = getattr(
        ctypes.CDLL("libpython_mobile.so"), name
    )  # already loaded: it started Python
    function.restype = ctypes.c_void_p
    pointer: int | None = function()
    if pointer is None:
        raise RuntimeError(f"{name}: this Python wasn't started by python-mobile")
    return pointer
