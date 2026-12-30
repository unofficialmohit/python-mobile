"""Checks compiled files for what would only fail later: on somebody's phone, or in a store's review."""

from typing import TYPE_CHECKING

from elftools.elf.dynamic import DynamicSection
from elftools.elf.elffile import ELFFile

from python_mobile_tools.shell import run

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable
    from pathlib import Path

PYTHON_FRAMEWORK = "@rpath/Python.framework/Python"

# https://developer.android.com/ndk/guides/stable_apis
ANDROID_SYSTEM_LIBRARIES = frozenset({"libc.so", "libdl.so", "liblog.so", "libm.so", "libz.so"})
# Phones with 16 KB memory pages refuse libraries that are aligned for smaller ones.
ANDROID_PAGE_SIZE = 16 * 1024


def android_python_libraries(series: str) -> frozenset[str]:
    """Name the libraries that compiled modules find in every app that has Python: itself, OpenSSL and SQLite."""
    versions = (series, series.partition(".")[0])
    return frozenset(
        {
            *(f"libpython{version}.so" for version in versions),
            *(f"lib{name}_python.so" for name in ("crypto", "ssl", "sqlite3")),
        }
    )


class AuditError(RuntimeError):
    """A compiled file can't be shipped."""


def check_ios(binary: Path, *, platform: str, minimum_os: str) -> None:
    """Check that a dylib runs on `platform` (as `vtool` names it) from `minimum_os` on, with nothing else installed."""
    builds = [line.split() for line in run(["xcrun", "vtool", "-show-build", binary]).splitlines()]
    platforms = {words[1] for words in builds if words[:1] == ["platform"]}
    if platforms != {platform}:
        raise AuditError(f"{binary} is for {sorted(platforms)}, not {platform}.")
    for needed in (words[1] for words in builds if words[:1] == ["minos"]):
        if _version(needed) > _version(minimum_os):
            raise AuditError(f"{binary} needs iOS {needed}, but apps may start at {minimum_os}.")

    lines = run(["xcrun", "otool", "-L", binary]).splitlines()
    linked = {line.split()[0] for line in lines if line.startswith("\t")}
    own_name = run(["xcrun", "otool", "-D", binary]).splitlines()[-1]
    _refuse(
        binary,
        (
            library
            for library in linked - {own_name, PYTHON_FRAMEWORK}
            if not library.startswith(("/usr/lib/", "/System/Library/"))
        ),
    )


def check_android(library: Path, *, shipped: Collection[str]) -> None:
    """Check that Android can load a library with only the `shipped` ones beside it."""
    with library.open("rb") as file:
        elf = ELFFile(file)
        for segment in elf.iter_segments("PT_LOAD"):
            if segment["p_align"] < ANDROID_PAGE_SIZE:
                raise AuditError(f"{library} is not aligned for memory pages of 16 KB.")
        needed = {
            str(tag.needed)  # type: ignore[attr-defined]
            for section in elf.iter_sections()
            if isinstance(section, DynamicSection)
            for tag in section.iter_tags("DT_NEEDED")
        }
    _refuse(library, needed - ANDROID_SYSTEM_LIBRARIES - set(shipped))


def _refuse(file: Path, libraries: Iterable[str]) -> None:
    if missing := sorted(libraries):
        raise AuditError(f"{file} needs libraries that phones don't have: {', '.join(missing)}")


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))
