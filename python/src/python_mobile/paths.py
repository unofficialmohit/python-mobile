"""Makes the app's own modules and its ready-made packages importable.

`sitecustomize` runs this at the start of every interpreter, subinterpreters included. On Android no compiled module can
be imported before it, so it may only use what is built into Python itself.
"""

import os
import sys

from python_mobile import native_modules

# Lists of folders. They are environment variables because every interpreter of the process can read those.
MODULES_VARIABLE = "PYTHON_MOBILE_MODULES"
PACKAGES_VARIABLE = "PYTHON_MOBILE_PACKAGES"

# Names the compiled modules that belong to a package folder but had to go to Android's library folder.
MODULE_LIST = "native-modules.txt"


def activate() -> None:
    """Search the app's own modules before everything else, and packages after it."""
    sys.path[:0] = _new_folders(MODULES_VARIABLE)
    for folder in _new_folders(PACKAGES_VARIABLE):
        try:
            # not pathlib, which would make every start slower
            with open(f"{folder}/{MODULE_LIST}", encoding="utf-8") as file:  # noqa: PTH123
                native_modules.install_packages(folder, file.read().split())
        except FileNotFoundError:
            pass  # on iOS, Python finds the compiled modules itself
        sys.path.append(folder)


def _new_folders(variable: str) -> list[str]:
    folders = os.environ.get(variable, "").split(os.pathsep)
    return [folder for folder in folders if folder and folder not in sys.path]
