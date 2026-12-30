"""Checks that run inside an app, the same ones on iOS and Android.

`run` calls every function whose name starts with `check_`. A check returns a short description of what it saw and
raises when something is wrong.
"""

import asyncio
import ctypes
import hashlib
import importlib
import json
import os
import socket
import sqlite3
import ssl
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
import xml.etree.ElementTree as ET
import zoneinfo
from concurrent import interpreters
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, cast

TYPE_CHECKING = False
if TYPE_CHECKING:
    from collections.abc import Callable


def run() -> list[dict[str, object]]:
    """Run all checks, in this file and in the two for packages."""
    checks = [globals(), _checks_in("scrapy_checks"), _checks_in("package_checks")]
    return [result for names in checks for result in _run_checks(names)]


def _run_checks(names: dict[str, Any]) -> list[dict[str, object]]:
    return [_outcome(value) for name, value in names.items() if name.startswith("check_")]


def _checks_in(module: str) -> dict[str, Any]:
    try:
        return vars(importlib.import_module(module))
    except BaseException as error:  # noqa: BLE001 - becomes a failed check
        failure = error

    def check_imports() -> str:
        raise failure

    check_imports.__name__ = f"check_{module}_can_be_imported"
    return {check_imports.__name__: check_imports}


def _outcome(check: Callable[[], str]) -> dict[str, object]:
    name = check.__name__.removeprefix("check_")
    try:
        return {"name": name, "ok": True, "detail": check()}
    except BaseException:  # noqa: BLE001 - one broken check must not hide the results of the others
        return {"name": name, "ok": False, "detail": traceback.format_exc()}


def check_version() -> str:
    return f"{sys.version.split()[0]} on {sys.platform}"


def check_every_compiled_module_imports() -> str:
    names = set(sys.builtin_module_names)
    for finder in sys.meta_path:  # on Android most modules are files of their own
        names |= getattr(finder, "compiled_modules", frozenset())
    for folder in map(Path, sys.path):
        for file in folder.rglob("*.fwork"):  # iOS: where the module of a package would be
            names.add(".".join((*file.relative_to(folder).parent.parts, file.name.split(".")[0])))
        for file in folder.glob("native-modules.txt"):  # Android
            names.update(file.read_text(encoding="utf-8").split())
    for name in names:
        try:
            importlib.import_module(name)
        except ModuleNotFoundError as error:
            # Pillow has a module for desktop windows, which no phone has
            if error.name != "tkinter":
                raise
    missing = {"_ssl", "_ctypes", "_sqlite3", "_zstd", "_lzma", "_bz2", "pyexpat"} - names
    assert not missing, f"not in this app: {missing}"
    return f"{len(names)} modules"


def check_https_with_bundled_certificates() -> str:
    # a simulator can read the Mac's certificates; a phone has only the bundled ones
    path = ssl.get_default_verify_paths().cafile
    assert path is not None
    assert path.endswith("cacert.pem"), path
    with urllib.request.urlopen("https://pypi.org/simple/certifi/", timeout=20) as response:
        assert response.status == 200
    return ssl.OPENSSL_VERSION


def check_time_zones_without_system_data() -> str:
    original = zoneinfo.TZPATH
    zoneinfo.reset_tzpath([])  # phones may not let an app read theirs
    try:
        zone = zoneinfo.ZoneInfo.no_cache("Asia/Kolkata")
    finally:
        zoneinfo.reset_tzpath(original)
    offset = datetime(2026, 1, 1, tzinfo=UTC).astimezone(zone).strftime("%z")
    assert offset == "+0530", offset
    return f"Asia/Kolkata {offset}"


def check_closed_connection_raises() -> str:
    left, right = socket.socketpair()
    right.close()
    try:
        # without Python's SIGPIPE handling this ends the whole app
        for _ in range(3):
            left.sendall(b"x" * 1024)
    except (BrokenPipeError, ConnectionResetError) as error:
        return type(error).__name__
    finally:
        left.close()
    raise AssertionError("writing to a closed connection succeeded")


def check_ctypes_callback() -> str:
    # iOS forbids writing code at run time, so this shows that libffi uses its ready-made callbacks
    prototype = ctypes.CFUNCTYPE(
        ctypes.c_int, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int)
    )
    values = (ctypes.c_int * 4)(3, 1, 4, 2)
    libc = ctypes.CDLL(None)
    size = ctypes.sizeof(ctypes.c_int)
    libc.qsort(
        values, ctypes.c_size_t(4), ctypes.c_size_t(size), prototype(lambda a, b: a[0] - b[0])
    )
    assert list(values) == [1, 2, 3, 4], list(values)
    return str(list(values))


def check_sqlite() -> str:
    with tempfile.TemporaryDirectory() as folder:
        connection = sqlite3.connect(Path(folder) / "test.db")
        with connection:
            connection.execute("create table t (value text)")
            connection.execute("insert into t values ('ü')")
        row = connection.execute("select value from t").fetchone()
        connection.close()
    assert row == ("ü",), row
    return sqlite3.sqlite_version


def check_compression() -> str:
    names = ["zlib", "bz2", "lzma", "compression.zstd"]
    data = b"python-mobile " * 1000
    for name in names:
        module = importlib.import_module(name)
        assert module.decompress(module.compress(data)) == data, name
    return ", ".join(names)


def check_hashes() -> str:
    for name in hashlib.algorithms_guaranteed:
        hashlib.new(name, b"x")
    assert hashlib.blake2b(b"x", key=b"k", digest_size=8).digest_size == 8
    return f"{len(hashlib.algorithms_guaranteed)} algorithms"


def check_asyncio_and_threads() -> str:
    async def main() -> list[int]:
        return await asyncio.gather(*(asyncio.to_thread(threading.get_ident) for _ in range(4)))

    assert threading.current_thread() is threading.main_thread()
    identifiers = asyncio.run(main())
    assert threading.get_ident() not in identifiers
    return f"{len(identifiers)} calls on worker threads"


def check_subinterpreter() -> str:
    interpreter = interpreters.create()
    try:
        interpreter.exec("import _ssl, _sqlite3, json; json.dumps({})")
    finally:
        interpreter.close()
    return "created, used and closed"


def check_deep_c_recursion() -> str:
    depth = 900
    value = json.loads("[" * depth + "]" * depth)
    assert repr(value) == "[" * depth + "]" * depth
    return f"{depth} levels"


def check_text_and_numbers() -> str:
    assert sys.flags.utf8_mode == 1
    assert Decimal("0.1") + Decimal("0.2") == Decimal("0.3")
    root = ET.fromstring("<a><b>ü</b></a>")  # noqa: S314 - the text is a constant
    assert root.findtext("b") == "ü"
    return sys.getfilesystemencoding()


def check_import_speed() -> str:
    # bytecode that Python does not accept would be compiled again at every start of the app
    spec = importlib.import_module("email.message").__spec__
    assert spec is not None
    bytecode = spec.cached or spec.origin  # a zip has no cache: there the bytecode is the origin
    assert str(bytecode).endswith(".pyc"), bytecode
    assert cast("Any", spec.loader).get_data(bytecode), bytecode
    start = time.perf_counter()
    for name in ("http.server", "unittest.mock", "pydoc"):
        importlib.import_module(name)
    return f"3 large modules in {(time.perf_counter() - start) * 1000:.0f} ms"


def check_app_folder_is_writable() -> str:
    folder = Path(os.environ["HOME"]) / "Documents"
    folder.mkdir(exist_ok=True)
    file = folder / "device-check.txt"
    file.write_text("ok", encoding="utf-8")
    file.unlink()
    return "Documents"
