import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest

from python_mobile_tools import android_sdk
from python_mobile_tools.package import android_library
from python_mobile_tools.project import Project
from python_mobile_tools.sync import xcode
from python_mobile_tools.verify import android_emulator, ios_simulator
from python_mobile_tools.verify.ios_simulator import choose, verify
from python_mobile_tools.verify.results import Outcome, parse

LOG = """\
DEVICE_TEST {"name": "ssl", "ok": true, "detail": "3.5"}
DEVICE_TESTS_FINISHED
"""


def device(name: str, state: str = "Shutdown") -> dict[str, Any]:
    return {"name": name, "state": state, "udid": name.replace(" ", "-")}


@pytest.mark.parametrize("state", ["Booting", "Booted"])
def test_prefers_a_started_iphone(state: str) -> None:
    runtimes = {
        "com.apple.CoreSimulator.SimRuntime.watchOS-27-0": [device("iPhone impostor", "Booted")],
        "com.apple.CoreSimulator.SimRuntime.iOS-27-0": [
            device("iPad Air", "Booted"),
            device("iPhone 17"),
            device("iPhone Air", state),
        ],
    }
    assert choose(runtimes)["name"] == "iPhone Air"
    runtimes["com.apple.CoreSimulator.SimRuntime.iOS-27-0"].pop()
    assert choose(runtimes)["name"] == "iPhone 17"


def test_no_simulator() -> None:
    with pytest.raises(RuntimeError, match="no iPhone simulator"):
        choose({})


def test_reads_results_between_other_output() -> None:
    output = "noise\n" + LOG + "more\n"
    assert parse(output.replace("\n", "\r\n")) == [Outcome("ssl", ok=True, detail="3.5")]


def test_app_that_stopped_early_is_an_error() -> None:
    first_result = LOG.splitlines()[0]
    with pytest.raises(RuntimeError, match=r"did not finish[^\n]*\nDEVICE_TEST .*\ncrashed"):
        parse(f"{first_result}\ncrashed")


@pytest.mark.parametrize("manager", ["spm", "cocoapods"])
def test_replaces_the_installed_app(
    manager: str, project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    steps: list[str] = []

    def run(command: list[object], **_: object) -> str:
        words = [str(word) for word in command]
        steps.append(words[2] if words[0] == "xcrun" else words[0])
        if steps[-1] == "list":
            return json.dumps({"devices": {"x.iOS-27": [device("iPhone 17")]}})
        return LOG if steps[-1] == "launch" else ""

    kept = project.root / "examples" / "ios-shared" / "PythonPackages"
    (kept / "Frameworks").mkdir(parents=True)
    for file in ("Package.swift", "pylock.toml"):
        (kept / file).touch()
    synced: list[Path] = []
    monkeypatch.setattr(xcode, "sync", lambda folder, **_: synced.append(folder))
    monkeypatch.setattr(ios_simulator, "run", run)
    assert verify(project, manager)[0].ok
    assert [path.name for path in kept.iterdir()] == ["pylock.toml"]
    # the example for CocoaPods does it in its Podfile
    assert [folder.name for folder in synced] == ([] if manager == "cocoapods" else ["ios-shared"])
    expected = ["list", "boot", "bootstatus", "xcodebuild", "uninstall", "install", "launch"]
    assert steps == (["pod", *expected] if manager == "cocoapods" else expected)


class FakeDevice:
    """Answers adb like an emulator with one connected phone beside it."""

    def __init__(self, *, installed: bool) -> None:
        self.installed = installed
        self.logs = iter(["", LOG])
        self.commands: list[str] = []

    def adb(self, *arguments: object) -> str:
        words = [str(word) for word in arguments]
        if words == ["devices"]:
            return "List of devices attached\nadb-PHONE\tdevice\nemulator-5554\tdevice\n"
        assert words[:2] == ["-s", "emulator-5554"]
        self.commands.append(words[2])
        assert words[2] != "install" or "--no-streaming" in words
        if "packages" in words:
            return f"package:{android_emulator.APPLICATION}\n" if self.installed else ""
        return next(self.logs) if "-d" in words else ""


@pytest.mark.parametrize("installed", [True, False])
def test_android_example_runs_only_on_the_emulator(
    installed: bool, project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    device = FakeDevice(installed=installed)
    for module in (android_sdk, android_emulator):
        monkeypatch.setattr(module, "adb", device.adb)
    built: list[str] = []
    monkeypatch.setattr(android_library, "create_tools", lambda _: built.append("tools"))
    monkeypatch.setattr(android_emulator, "gradle", lambda *_, **__: built.append("app"))
    monkeypatch.setattr("time.sleep", lambda _: None)

    assert android_emulator.verify(project) == [Outcome("ssl", ok=True, detail="3.5")]
    assert built == ["tools", "app"]
    removal = ["uninstall"] if installed else []
    assert device.commands == [
        *["shell", *removal, "install", "logcat", "shell"],
        *["logcat", "logcat"],
    ]


def test_android_app_that_never_finishes(project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(android_emulator, "RUN_TIMEOUT", -1.0)
    monkeypatch.setattr(android_emulator, "adb", lambda *words: "crash" if "crash" in words else "")
    with pytest.raises(RuntimeError, match="crash"):
        parse(android_emulator._wait_for_results("emulator-5554"))


def test_phones_are_not_emulators(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(android_sdk, "adb", lambda _: "adb-PHONE\tdevice\nemulator-1\toffline\n")
    with pytest.raises(RuntimeError, match="No Android emulator"):
        android_sdk.running_emulator()


def test_kotlin_tests_run_only_on_the_emulator(
    project: Project, monkeypatch: pytest.MonkeyPatch
) -> None:
    device = FakeDevice(installed=False)
    outputs = ["\nTime: 0.4\n\nOK (13 tests)\n", "FAILURES!!!\nTests run: 13\n", "OK (0 tests)\n"]

    def adb(*arguments: object) -> str:
        answer = device.adb(*arguments)
        return outputs.pop(0) if "instrument" in arguments else answer

    for module in (android_sdk, android_emulator):
        monkeypatch.setattr(module, "adb", adb)
    monkeypatch.setattr(android_emulator, "gradle", lambda *_, **__: None)
    android_emulator.run_kotlin_tests(project)
    assert device.commands == ["shell", "install", "shell"]

    while outputs:
        with pytest.raises(RuntimeError, match="Kotlin tests failed"):
            android_emulator.run_kotlin_tests(project)


def test_missing_android_sdk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANDROID_HOME", str(tmp_path / "missing"))
    with pytest.raises(FileNotFoundError, match="set ANDROID_HOME"):
        android_sdk.sdk_folder()


def test_says_what_the_ndk_needs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANDROID_HOME", str(tmp_path))
    with pytest.raises(FileNotFoundError, match="Command-line Tools"):
        android_sdk.install_ndk()


def test_parallel_builds_install_the_ndk_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ANDROID_HOME", str(tmp_path))
    manager = tmp_path / "cmdline-tools" / "latest" / "bin" / "sdkmanager"
    manager.parent.mkdir(parents=True)
    manager.write_text(
        '#!/bin/sh\nread answer && echo "$answer $*" >>"$0.log"\n'
        f'mkdir -p "{tmp_path}/ndk/{android_sdk.PACKAGES_NDK}"\nsleep 0.1\n'
        f'touch "{tmp_path}/ndk/{android_sdk.PACKAGES_NDK}/package.xml"\n',
        encoding="utf-8",
    )
    manager.chmod(0o755)
    with ThreadPoolExecutor(3) as pool:
        for build in [pool.submit(android_sdk.install_ndk) for _ in range(3)]:
            build.result()
    calls = Path(f"{manager}.log").read_text(encoding="utf-8").splitlines()
    assert calls == [f"y --sdk_root={tmp_path} ndk;{android_sdk.PACKAGES_NDK}"]


def test_gradle_finds_the_sdk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[list[object], dict[str, Any]]] = []
    monkeypatch.setenv("ANDROID_HOME", str(tmp_path))
    monkeypatch.setattr(
        android_sdk, "run", lambda command, **options: calls.append((command, options))
    )
    android_sdk.gradle(tmp_path, ":a", log_file=tmp_path / "log")
    command, options = calls[0]
    assert command == [tmp_path / "gradlew", "--console=plain", ":a"]
    sdk = str(tmp_path)
    assert options["env"] == {"ANDROID_HOME": sdk, "ANDROID_SDK_ROOT": sdk}
