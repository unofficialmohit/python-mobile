"""Command line of the build tools: `uv run python-mobile-tools --help`."""

import argparse
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from python_mobile_tools.build import cpython_android, cpython_ios, own_packages
from python_mobile_tools.package import (
    android_library,
    python_android,
    python_framework,
)
from python_mobile_tools.project import Project
from python_mobile_tools.publish import assets, manifests, release
from python_mobile_tools.publish.maven_central import MavenCentral, bundle
from python_mobile_tools.sources import python_org
from python_mobile_tools.verify import android_emulator, ios_simulator

if TYPE_CHECKING:
    from argparse import ArgumentParser, Namespace
    from collections.abc import Callable, Sequence

    from python_mobile_tools.verify.results import Outcome

    type Command = Callable[[Project, Namespace], int]

log = logging.getLogger("python-mobile-tools")

PARTS = {"ios": assets.pack_ios, "android": assets.pack_android, "tools": assets.pack_tools}


def main(arguments: Sequence[str] | None = None) -> int:
    """Run one command and return its exit code."""
    options = _parser().parse_args(arguments)
    logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stderr)
    code: int = options.run(Project.find(Path.cwd()), options)
    return code


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python-mobile-tools", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name: str, run: Command, about: str) -> ArgumentParser:
        command = commands.add_parser(name, help=about)
        command.set_defaults(run=run)
        return command

    add("build-ios", _build_ios, "compile CPython and create Python.xcframework")
    add(
        "build-android",
        _build_android,
        "create the Android library and its Gradle plugin in build/maven",
    )
    packages = add("build-packages", _build_packages, "compile the packages that have a recipe")
    packages.add_argument("platform", choices=["ios", "android"])
    add("start-simulator", _start_simulator, "start an iPhone simulator without waiting for it")
    add("test-swift", _test_swift, "run the tests of the Swift package on a simulator")
    add("test-kotlin", _test_kotlin, "run the tests of the Android library on an emulator")
    add("verify-android", _verify_android, "run the device tests of the Android example app")
    verify_ios = add("verify-ios", _verify_ios, "run the device tests of an iOS example app")
    verify_ios.add_argument("manager", choices=sorted(ios_simulator.EXAMPLES))
    render = add("render", _render, "update the generated files from versions.toml")
    render.add_argument("--check", action="store_true", help="only report outdated files")
    _add_release_commands(add)
    return parser


def _add_release_commands(add: Callable[[str, Command, str], ArgumentParser]) -> None:
    newer = add("next-python", _next_python, "print the Python version to update to, if any")
    newer.add_argument(
        "--series", action="store_true", help="look for a later series, such as 3.16"
    )
    prepare = add("prepare-release", _prepare_release, "raise the version, and print it")
    prepare.add_argument("version", help="major, minor, patch or an exact version")
    prepare.add_argument("--python", help="also update to this version of Python")
    pack = add("pack-release", _pack_release, "collect finished files in build/release")
    pack.add_argument("part", choices=sorted(PARTS))
    add("finish-release", _finish_release, "put the hashes of the packed files into the manifests")
    maven = add("maven-central", _maven_central, "upload the Android library, or publish an upload")
    maven.add_argument("step", choices=["upload", "publish", "drop"])
    maven.add_argument("deployment", nargs="?", help="what `upload` printed, for the other steps")


def _build_ios(project: Project, _: Namespace) -> int:
    python_framework.package(project, cpython_ios.build(project))
    return 0


def _build_android(project: Project, _: Namespace) -> int:
    python_android.package(project, cpython_android.prefixes(project))
    android_library.create(project)
    return 0


def _build_packages(project: Project, options: Namespace) -> int:
    own_packages.build(project, options.platform)
    return 0


def _start_simulator(_: Project, __: Namespace) -> int:
    ios_simulator.start_simulator()
    return 0


def _test_swift(project: Project, _: Namespace) -> int:
    ios_simulator.run_swift_tests(project)
    return 0


def _test_kotlin(project: Project, _: Namespace) -> int:
    android_emulator.run_kotlin_tests(project)
    return 0


def _verify_android(project: Project, _: Namespace) -> int:
    return _report("android", android_emulator.verify(project))


def _verify_ios(project: Project, options: Namespace) -> int:
    return _report(options.manager, ios_simulator.verify(project, options.manager))


def _render(project: Project, options: Namespace) -> int:
    if not options.check:
        for path in manifests.write(project):
            log.info("Updated %s", path.relative_to(project.root))
        return 0
    stale = manifests.outdated(project)
    for path in stale:
        log.error(
            "%s is out of date: run `uv run python-mobile-tools render`.",
            path.relative_to(project.root),
        )
    return 1 if stale else 0


def _next_python(project: Project, options: Namespace) -> int:
    find = python_org.next_series if options.series else python_org.next_patch
    return _print(find(project.versions) or "")


def _prepare_release(project: Project, options: Namespace) -> int:
    today = datetime.now(tz=UTC).date()
    return _print(release.prepare(project, options.version, options.python, today))


def _pack_release(project: Project, options: Namespace) -> int:
    PARTS[options.part](project)
    return 0


def _finish_release(project: Project, _: Namespace) -> int:
    log.info("The release is complete. Its text is in %s", release.finish(project))
    return 0


def _maven_central(project: Project, options: Namespace) -> int:
    account = MavenCentral.from_environment()
    if options.step == "upload":
        name = f"python-mobile {project.versions.library}"
        return _print(account.upload(bundle(project.release / "maven"), name))
    (account.publish if options.step == "publish" else account.drop)(options.deployment)
    return 0


def _print(result: str) -> int:
    """Write a result for the workflow that started this. Everything else goes to the error output."""
    sys.stdout.write(f"{result}\n")
    return 0


def _report(name: str, results: list[Outcome]) -> int:
    for result in results:
        log.info("%s %s: %s", "PASS" if result.ok else "FAIL", result.name, result.detail)
    failed = sum(not result.ok for result in results)
    log.info("%s: %d passed, %d failed", name, len(results) - failed, failed)
    return 1 if failed or not results else 0
