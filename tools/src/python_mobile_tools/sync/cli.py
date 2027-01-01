"""Adds Python packages to an app that uses python-mobile."""

import argparse
import logging
import re
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from python_mobile_tools.package import android_packages, slim_python
from python_mobile_tools.package.site_packages import Selection
from python_mobile_tools.sync import android, xcode

if TYPE_CHECKING:
    from argparse import ArgumentParser, Namespace
    from collections.abc import Callable, Sequence


def main(arguments: Sequence[str] | None = None) -> int:
    """Run one command and return its exit code."""
    options = _parser().parse_args(arguments)
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
    if not options.verbose:
        logging.getLogger("python_mobile_tools.shell").setLevel(logging.WARNING)
    try:
        options.run(options)
    except (RuntimeError, OSError) as error:
        # no traceback: the message says what to do. The Gradle plugin shows what arrives here
        sys.stderr.write(f"{error}\n")
        return 1
    return 0


def _parser() -> ArgumentParser:
    parser = argparse.ArgumentParser(prog="python-mobile", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name: str, run: Callable[[Namespace], None], about: str) -> ArgumentParser:
        description = f"{about[0].upper()}{about[1:]}."
        command = commands.add_parser(name, help=about, description=description)
        command.set_defaults(run=run)
        command.add_argument("--verbose", action="store_true", help="show every program that runs")
        command.add_argument("--wheels", help=argparse.SUPPRESS)  # to test builds before a release
        return command

    sync = add("sync", _sync, "for iOS: create or update PythonPackages/ from requirements.txt")
    sync.add_argument(
        "folder",
        nargs="?",
        type=Path,
        default=Path(),
        help="the folder with requirements.txt (default: the current one)",
    )
    sync.add_argument(
        "--output",
        type=Path,
        metavar="FOLDER",
        help="where to create PythonPackages/ (default: next to requirements.txt)",
    )
    sync.add_argument(
        "--lock-file",
        type=Path,
        metavar="FILE",
        help="where to keep the exact versions (default: pylock.toml in PythonPackages/)",
    )
    sync.add_argument("--upgrade", action="store_true", help="choose the newest versions again")
    sync.add_argument(
        "--ios", type=_version, metavar="VERSION", help="the oldest iOS that your app supports"
    )

    _add_selection(sync)

    slim = add("slim-python", _slim_python, "leave parts out of Python itself")
    slim.add_argument(
        "library", type=Path, help="Python.xcframework, or python-mobile's .aar for Android"
    )
    slim.add_argument(
        "--output", type=Path, metavar="PATH", help="where to put the result (default: in place)"
    )
    slim.add_argument(
        "--no-sources", action="store_true", help="only bytecode, without the .py files"
    )
    slim.add_argument(
        "--no-developer-tools",
        action="store_true",
        help=f"without {', '.join((*slim_python.DEVELOPER_TOOLS, *slim_python.DEVELOPER_MODULES))}",
    )

    lock = add("android-lock", _android_lock, "for the Gradle plugin: choose exact versions")
    lock.add_argument("requirements", type=Path)
    lock.add_argument("lock_file", type=Path)
    lock.add_argument("--upgrade", action="store_true")

    package = add("android-package", _android_package, "for the Gradle plugin: prepare packages")
    package.add_argument("lock_file", type=Path)
    package.add_argument("--libraries", type=Path, required=True)
    package.add_argument("--assets", type=Path, required=True)
    package.add_argument("--min-sdk", type=int, required=True)
    package.add_argument("--abi", action="append", required=True)
    _add_selection(package)
    return parser


def _add_selection(command: ArgumentParser) -> None:
    command.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="PATTERN",
        help="leave out files or folders of the packages, such as '**/tests'; can be repeated",
    )
    command.add_argument(
        "--no-sources",
        action="store_true",
        help="only bytecode, without the .py files that some packages read",
    )


def _selection(options: Namespace) -> Selection:
    return Selection(tuple(options.exclude), sources=not options.no_sources)


def _sync(options: Namespace) -> None:
    app = xcode.App(
        options.folder.resolve(),
        parent=options.output and options.output.resolve(),
        lock_file=options.lock_file and options.lock_file.resolve(),
        selection=_selection(options),
    )
    xcode.sync(
        app,
        upgrade=options.upgrade,
        minimum_ios=options.ios,
        wheels=options.wheels,
    )


def _android_lock(options: Namespace) -> None:
    android.lock(
        options.requirements, options.lock_file, upgrade=options.upgrade, wheels=options.wheels
    )


def _android_package(options: Namespace) -> None:
    android.package(
        options.lock_file,
        android.App(options.min_sdk, tuple(options.abi), _selection(options)),
        android_packages.Output(options.libraries, options.assets),
        wheels=options.wheels,
    )


def _slim_python(options: Namespace) -> None:
    parts = slim_python.Parts(
        sources=not options.no_sources, developer_tools=not options.no_developer_tools
    )
    slim_python.slim(options.library, options.output or options.library, parts)


def _version(text: str) -> str:
    """Accept both `17` and `17.0`."""
    if not re.fullmatch(r"\d+(\.\d+)?", text):
        raise argparse.ArgumentTypeError(f"{text!r} is not a version such as 17.0")
    return text if "." in text else f"{text}.0"
