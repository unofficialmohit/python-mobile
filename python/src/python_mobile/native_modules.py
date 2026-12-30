"""Imports compiled modules from an Android app's library folder.

This runs before any compiled module can be imported, so it may only use what is built into Python itself.
"""

import os
import sys
from importlib.machinery import (
    BYTECODE_SUFFIXES,
    EXTENSION_SUFFIXES,
    SOURCE_SUFFIXES,
    ExtensionFileLoader,
    FileFinder,
    SourceFileLoader,
    SourcelessFileLoader,
)
from importlib.util import spec_from_file_location

TYPE_CHECKING = False
if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence
    from importlib.machinery import ModuleSpec
    from types import ModuleType

# Set by the Kotlin layer. Often a path inside the APK, which Android's loader accepts but Python can't list.
FOLDER_VARIABLE = "PYTHON_MOBILE_LIBRARIES"


class NativeModuleFinder:
    """Finds the module `x` as the library `libpy_x.so`."""

    def __init__(self, folder: str, names: Iterable[str]) -> None:
        self._folder = folder
        self.compiled_modules = frozenset(names)

    def find_spec(
        self, name: str, _path: Sequence[str] | None = None, _target: ModuleType | None = None
    ) -> ModuleSpec | None:
        """Part of Python's import protocol."""
        if name not in self.compiled_modules:
            return None
        location = f"{self._folder}/libpy_{name}.so"
        return spec_from_file_location(name, location)


class PackageFolderFinder(FileFinder):
    """Searches one folder as Python does, as if the compiled modules that belong there still were in it.

    A module can also have a version written in Python or a folder with type hints. As everywhere, the compiled one wins.
    """

    def __init__(self, path: str, native: NativeModuleFinder, packages: str) -> None:
        super().__init__(
            path,
            (ExtensionFileLoader, EXTENSION_SUFFIXES),
            (SourceFileLoader, SOURCE_SUFFIXES),
            (SourcelessFileLoader, BYTECODE_SUFFIXES),
        )
        self._native = native
        self._packages = packages

    def find_spec(self, fullname: str, target: ModuleType | None = None) -> ModuleSpec | None:
        """Part of Python's import protocol."""
        parents = fullname.split(".")[:-1]
        if self.path == "/".join((self._packages, *parents)) and (
            spec := self._native.find_spec(fullname)
        ):
            return spec
        return super().find_spec(fullname, target)


def install(names: Iterable[str]) -> None:
    """Make the named modules of the standard library importable in this interpreter."""
    sys.meta_path.append(NativeModuleFinder(os.environ[FOLDER_VARIABLE], names))


def install_packages(folder: str, names: Iterable[str]) -> None:
    """Make the named modules importable as part of the packages in a folder."""
    native = NativeModuleFinder(os.environ[FOLDER_VARIABLE], names)

    def open_folder(path: str) -> PackageFolderFinder:
        if path == folder or path.startswith(f"{folder}/"):
            return PackageFolderFinder(path, native, folder)
        raise ImportError(path)  # the import protocol's way to leave a path to others

    sys.path_hooks.insert(0, open_folder)
