import plistlib
import struct
import zipfile
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest

from python_mobile_tools.package import (
    android_packages,
    audit,
    framework,
    ios_packages,
    library,
    privacy,
    site_packages,
)
from python_mobile_tools.package.site_packages import EVERYTHING, Selection
from python_mobile_tools.recipes import Target

ANDROID = tuple(android_packages.ABIS.values())


def elf(*needed: str, alignment: int = 0x4000) -> bytes:
    """The smallest shared library that names the libraries it needs."""
    strings = b"\0" + b"".join(name.encode() + b"\0" for name in needed)
    dynamic, position = b"", 1
    for name in needed:
        dynamic += struct.pack("<QQ", 1, position)  # DT_NEEDED
        position += len(name) + 1
    dynamic += struct.pack("<QQ", 0, 0)
    names = b"\0.dynstr\0.dynamic\0"
    offsets = [64 + 56]
    for part in (strings, dynamic, names):
        offsets.append(offsets[-1] + len(part))
    header = struct.pack(
        "<16sHHIQQQIHHHHHH",
        b"\x7fELF\x02\x01\x01",
        *(3, 183, 1, 0, 64, offsets[3], 0, 64, 56, 1, 64, 4, 3),
    )
    load = struct.pack("<IIQQQQQQ", 1, 5, 0, 0, 0, offsets[3], offsets[3], alignment)
    sections = bytes(64)
    for label, kind, start, size, link, entry in (
        (1, 3, offsets[0], len(strings), 0, 0),
        (9, 6, offsets[1], len(dynamic), 1, 16),
        (0, 3, offsets[2], len(names), 0, 0),
    ):
        sections += struct.pack("<IIQQQQIIQQ", label, kind, 0, 0, start, size, link, 0, 1, entry)
    return header + load + strings + dynamic + names + sections


def add_metadata(wheel: zipfile.ZipFile, name: str, *files: str) -> None:
    folder = f"{name}-1.dist-info"
    wheel.writestr(f"{folder}/METADATA", f"Name: {name}\nVersion: 1\n")
    lines = [f"{file},,\n" for file in (*files, f"{folder}/METADATA", f"{folder}/RECORD")]
    wheel.writestr(f"{folder}/RECORD", "".join(lines))


def make_wheels(folder: Path, targets: tuple[Target, ...]) -> dict[Target, list[Path]]:
    """Two wheels per target: one with compiled modules, and one with a command line program."""
    result = {}
    for target in targets:
        suffix = target.machine.replace("_iphone", "-iphone")
        compiled = folder / f"example-{target.name}.whl"
        with zipfile.ZipFile(compiled, "w") as wheel:
            wheel.writestr("example/__init__.py", "")
            wheel.writestr("example/data.txt", "data")
            wheel.writestr("example/tests/test_it.py", "")
            wheel.writestr(f"example/sub/fast.cpython-315-{suffix}.so", elf("libhelp-1.so"))
            wheel.writestr("_top.abi3.so", elf("libpython3.15.so"))
            add_metadata(wheel, "example", "example/__init__.py", "_top.abi3.so")
            if target.platform == "android":
                wheel.writestr("example.libs/libhelp-1.so", elf("libc.so"))
        program = folder / f"program-{target.name}.whl"
        with zipfile.ZipFile(program, "w") as wheel:
            wheel.writestr("program.py", "")
            wheel.writestr("program-1.data/scripts/run", "")
            add_metadata(wheel, "program", "program.py", "program-1.data/scripts/run")
        result[target] = [compiled, program]
    return result


@pytest.fixture
def apple_tools(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """Record the Apple tools instead of running them."""
    seen: list[list[str]] = []

    def run(command: list[object]) -> str:
        arguments = [str(part) for part in command]
        seen.append(arguments)
        for option in ("-output", "-o"):
            if option in arguments and arguments[0] != "xcodebuild":
                Path(arguments[arguments.index(option) + 1]).touch()
        path = Path(arguments[-1])
        if arguments[0] == "xcodebuild":
            path.mkdir(parents=True)
            parts = [{"LibraryIdentifier": "ios-b"}, {"LibraryIdentifier": "ios-a"}]
            (path / "Info.plist").write_bytes(plistlib.dumps({"AvailableLibraries": parts}))
        if "vtool" in arguments:
            simulator = "SIMULATOR" if "simulator" in str(path) else ""
            return f" platform IOS{simulator}\n    minos 13.0\n"
        if "-D" in arguments:
            return f"{path}:\nown-name\n"
        if "otool" in arguments:
            return f"{path}:\n\town-name (x)\n\t{audit.PYTHON_FRAMEWORK} (x)\n\t/usr/lib/libz.dylib (x)\n"
        return "  _stat\n" if "nm" in arguments and "Py__top" in str(path) else ""

    for module in (audit, framework, ios_packages, privacy):
        monkeypatch.setattr(module, "run", run)
    return seen


def package_for_android(
    wheels: dict[Target, list[Path]],
    folder: Path,
    selection: Selection = EVERYTHING,
) -> tuple[Path, Path]:
    output = android_packages.Output(folder / "libraries", folder / "assets")
    android_packages.package(wheels, selection, output, folder / "staging", "3.15")
    return output.libraries, output.assets


def files_in(assets: Path) -> dict[str, bytes]:
    """All files that a phone unpacks, from every part."""
    files: dict[str, bytes] = {}
    for part in (assets / "python-mobile-packages").glob("*.zip"):
        with zipfile.ZipFile(part) as archive:
            names = archive.namelist()
            assert not files.keys() & names
            files |= {name: archive.read(name) for name in names}
    return files


def test_android_libraries_and_assets(tmp_path: Path) -> None:
    libraries, assets = package_for_android(make_wheels(tmp_path, ANDROID), tmp_path)
    for abi in ("arm64-v8a", "x86_64"):
        assert {path.name for path in (libraries / abi).iterdir()} == {
            "libpy_example.sub.fast.so",
            "libpy__top.so",
            "libhelp-1.so",
        }
    folder = assets / "python-mobile-packages"
    assert len((folder / "build-id").read_text(encoding="ascii")) == 16
    names = files_in(assets)
    assert names["native-modules.txt"].split() == [b"_top", b"example.sub.fast"]
    assert {"example/data.txt", "example/__pycache__/__init__.cpython-315.pyc"} <= set(names)
    assert not any(name.endswith(".so") or ".data" in name for name in names)


def test_android_refuses_a_second_copy_of_pythons_libraries(tmp_path: Path) -> None:
    wheels = make_wheels(tmp_path, ANDROID)
    for files in wheels.values():
        add_file(files[0], "example.libs/libssl_python.so")
    with pytest.raises(RuntimeError, match=r"already has: \['libssl_python\.so'\]"):
        package_for_android(wheels, tmp_path)


def test_android_refuses_modules_that_only_some_devices_have(tmp_path: Path) -> None:
    wheels = make_wheels(tmp_path, ANDROID)
    add_file(wheels[ANDROID[1]][0], "example/more.abi3.so")
    with pytest.raises(RuntimeError, match=r"only for some devices: \['example\.more'\]"):
        package_for_android(wheels, tmp_path)


def test_android_leaves_out_what_is_excluded(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    everything = make_wheels(tmp_path, ANDROID)
    _, full = package_for_android(everything, tmp_path / "full")
    patterns = (
        "**/tests",
        "example/sub/fast*.so",
        "program.py",
        "**/METADATA",
        "Example",
        "exampl",
    )
    libraries, assets = package_for_android(everything, tmp_path / "small", Selection(patterns))

    assert {path.name for path in (libraries / "arm64-v8a").iterdir()} == {
        "libpy__top.so",
        "libhelp-1.so",
    }
    left_out = files_in(full).keys() - files_in(assets).keys()
    assert {name for name in left_out if "__pycache__" not in name} == {
        "example/tests/test_it.py",
        "program.py",
        # nothing is left of this package, so nobody should take it for installed
        "program-1.dist-info/METADATA",
        "program-1.dist-info/RECORD",
    }
    assert files_in(assets)["native-modules.txt"] == b"_top"
    ids = {(path / "python-mobile-packages/build-id").read_text("ascii") for path in (full, assets)}
    assert len(ids) == 2
    # upper and lower case count, also on a Mac. The metadata of a package that stays can't be left out
    assert [record.getMessage().split("'")[1] for record in caplog.records] == [
        "**/METADATA",
        "Example",
        "exampl",
    ]


def test_pattern_inside_of_another_is_no_mistake(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    wheels = make_wheels(tmp_path, ANDROID)
    selection = Selection(("example/tests/test_it.py", "example", "example/tests", "example.libs"))
    libraries, assets = package_for_android(wheels, tmp_path, selection)
    assert not caplog.records
    assert "example-1.dist-info/METADATA" in files_in(assets)  # its module _top is still there
    assert [path.name for path in (libraries / "x86_64").iterdir()] == ["libpy__top.so"]


@pytest.mark.parametrize("pattern", ["", ".", "/", "/etc", "..", "../app", "a/../../b", "a\\b"])
def test_refuses_patterns_outside_of_the_packages(pattern: str) -> None:
    with pytest.raises(RuntimeError, match="can't be excluded"):
        Selection((pattern,))


def test_parts_take_about_the_same_time(tmp_path: Path) -> None:
    sizes = {"a/large.bin": 900_000, **{f"b/{number:03}.py": 100 for number in range(200)}}
    for name, size in sizes.items():
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_bytes(bytes(size))
    parts = android_packages._parts(tmp_path)
    assert len(parts) == android_packages.PARTS
    assert [path for part in parts for path in part] == sorted(tmp_path / name for name in sizes)
    first, *others = (len(part) for part in parts)
    assert first < 15  # the large file counts like many small ones
    assert max(others) - min(others) <= 1
    (tmp_path / "one").mkdir()
    (tmp_path / "one" / "file.py").touch()
    assert android_packages._parts(tmp_path / "one") == [[tmp_path / "one" / "file.py"]]


def test_android_ships_only_bytecode(tmp_path: Path) -> None:
    _, assets = package_for_android(
        make_wheels(tmp_path, ANDROID), tmp_path, Selection(sources=False)
    )
    names = set(files_in(assets))
    assert {"example/__init__.pyc", "example/tests/test_it.pyc", "program.pyc"} <= names
    assert "example/data.txt" in names
    assert not any(name.endswith(".py") or "__pycache__" in name for name in names)


def test_source_without_bytecode_stays(tmp_path: Path) -> None:
    (tmp_path / "template.py").write_text("{{ name }} = 1", encoding="utf-8")
    library.remove_sources(tmp_path)
    assert [path.name for path in tmp_path.iterdir()] == ["template.py"]


PACKAGES = ios_packages.PackageSet("PythonPackages", "1.2.0", "3.15", "15.0")


def test_ios_frameworks(tmp_path: Path, apple_tools: list[list[str]]) -> None:
    wheels = make_wheels(tmp_path, ios_packages.IOS_TARGETS)
    created = ios_packages.package(PACKAGES, wheels, tmp_path / "output", tmp_path / "staging")
    assert [path.stem for path in created] == ["PythonPackages", "Py__top", "Py_example_sub_fast"]
    index = plistlib.loads((created[0] / "Info.plist").read_bytes())
    assert [part["LibraryIdentifier"] for part in index["AvailableLibraries"]] == ["ios-a", "ios-b"]

    for part in ios_packages.SLICES:
        folder = tmp_path / "staging" / part.name
        packages = folder / "PythonPackages.framework" / "site-packages"
        module = folder / "Py_example_sub_fast.framework"
        (pointer,) = (packages / "example" / "sub").glob("*.fwork")
        # each names the other, seen from the app's folder
        frameworks = "Frameworks"
        assert pointer.read_text(encoding="ascii").strip() == (
            f"{frameworks}/{module.name}/Py_example_sub_fast"
        )
        origin = (module / "Py_example_sub_fast.origin").read_text(encoding="ascii").strip()
        assert folder / origin.removeprefix(f"{frameworks}/") == pointer
        assert not list(packages.rglob("*.so"))
        assert (packages / "example" / "data.txt").is_file()
        assert (packages / "example" / "tests" / "test_it.py").is_file()  # some packages use them

        info = plistlib.loads((module / "Info.plist").read_bytes())
        assert info["CFBundleIdentifier"].endswith(".Py-example-sub-fast")
        assert info["PythonMobileSeries"] == "3.15"
        assert (folder / "Py__top.framework" / "PrivacyInfo.xcprivacy").is_file()
        assert not (module / "PrivacyInfo.xcprivacy").exists()  # uses nothing that needs a reason


def test_ios_leaves_out_frameworks_and_sources(
    tmp_path: Path, apple_tools: list[list[str]], caplog: pytest.LogCaptureFixture
) -> None:
    wheels = make_wheels(tmp_path, ios_packages.IOS_TARGETS)
    # the second pattern matches only on an iPhone, which is enough
    patterns = ("example/sub/fast*.so", "example/sub/*iphoneos.so", "nothing")
    packages = replace(PACKAGES, selection=Selection(patterns, sources=False))
    created = ios_packages.package(packages, wheels, tmp_path / "output", tmp_path / "staging")
    assert [path.stem for path in created] == ["PythonPackages", "Py__top"]
    assert len(caplog.records) == 1
    assert "'nothing'" in caplog.text
    for part in ios_packages.SLICES:
        framework = tmp_path / "staging" / part.name / "PythonPackages.framework"
        files = {path.name for path in (framework / "site-packages").rglob("*") if path.is_file()}
        assert {"__init__.pyc", "program.pyc", "data.txt"} <= files
        assert not any(name.endswith(".py") or name.startswith("fast") for name in files)
    # a signature names every file, so it has to come after the last change
    signed = [command[-1] for command in apple_tools if command[0] == "codesign"]
    assert len(signed) == len(set(signed)) == 4


def test_ios_frameworks_without_the_intel_simulator(
    tmp_path: Path, apple_tools: list[list[str]]
) -> None:
    wheels = make_wheels(tmp_path, ios_packages.IOS_TARGETS[:2])
    ios_packages.package(PACKAGES, wheels, tmp_path / "output", tmp_path / "staging")
    stubs = [command for command in apple_tools if "clang" in command]
    assert not any("x86_64" in command for command in stubs)


def add_file(wheel: Path, name: str) -> None:
    with zipfile.ZipFile(wheel, "a") as archive:
        archive.writestr(name, "")


@pytest.mark.parametrize(
    ("changed", "file", "message"),
    [
        (1, "example/more.cpython-315-iphonesimulator.so", r"only for some devices: \['example.mo"),
        (0, "example/more.cpython-315-iphoneos.so", "would get different modules"),
        (0, "example/.dylibs/libhelp.dylib", r"libraries of their own.*libhelp\.dylib"),
    ],
)
def test_ios_refuses_what_would_not_work_everywhere(
    changed: int, file: str, message: str, tmp_path: Path, apple_tools: list[list[str]]
) -> None:
    wheels = make_wheels(tmp_path, ios_packages.IOS_TARGETS)
    add_file(wheels[ios_packages.IOS_TARGETS[changed]][0], file)
    with pytest.raises(RuntimeError, match=message):
        ios_packages.package(PACKAGES, wheels, tmp_path / "output", tmp_path / "staging")


def test_two_modules_cannot_share_a_framework(tmp_path: Path, apple_tools: list[list[str]]) -> None:
    wheels = make_wheels(tmp_path, ios_packages.IOS_TARGETS)
    for target in ios_packages.IOS_TARGETS:
        add_file(wheels[target][0], "example_sub/FAST.abi3.so")
    with pytest.raises(RuntimeError, match="would share a framework"):
        ios_packages.package(PACKAGES, wheels, tmp_path / "output", tmp_path / "staging")


def test_installs_modules_from_a_wheels_data_folder(tmp_path: Path) -> None:
    wheel = tmp_path / "example.whl"
    add_file(wheel, "example-1.data/purelib/example.py")
    add_file(wheel, "example-1.data/scripts/example")
    add_file(wheel, "example/lib/libexample.a")
    unpacked = site_packages.unpack([wheel], tmp_path / "unpacked")
    assert [path.name for path in unpacked.folder.rglob("*") if path.is_file()] == ["example.py"]


def test_android_audit(tmp_path: Path) -> None:
    library = tmp_path / "lib.so"
    library.write_bytes(elf("libc.so", "libother.so"))
    audit.check_android(library, shipped=["libother.so"])
    with pytest.raises(audit.AuditError, match=r"phones don't have: libother\.so"):
        audit.check_android(library, shipped=[])
    library.write_bytes(elf("libc.so", alignment=0x1000))
    with pytest.raises(audit.AuditError, match="16 KB"):
        audit.check_android(library, shipped=[])


@pytest.mark.parametrize(
    ("platform", "minimum", "linked", "message"),
    [
        ("IOS", "15.0", "/usr/lib/libz.dylib", None),
        ("IOSSIMULATOR", "15.0", "/usr/lib/libz.dylib", r"is for \['IOS'\], not IOSSIMULATOR"),
        ("IOS", "9.0", "/usr/lib/libz.dylib", r"needs iOS 13\.0"),
        ("IOS", "15.0", "/opt/homebrew/lib/libz.dylib", r"phones don't have: /opt/homebrew"),
    ],
)
def test_ios_audit(
    platform: str,
    minimum: str,
    linked: str,
    message: str | None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    answers: dict[str, Callable[[], str]] = {
        "-show-build": lambda: " platform IOS\n    minos 13.0\n",
        "-L": lambda: f"x:\n\tx (1)\n\t{linked} (1)\n",
        "-D": lambda: "x:\nx\n",
    }
    monkeypatch.setattr(audit, "run", lambda command: answers[command[2]]())
    if message is None:
        audit.check_ios(Path("x"), platform=platform, minimum_os=minimum)
    else:
        with pytest.raises(audit.AuditError, match=message):
            audit.check_ios(Path("x"), platform=platform, minimum_os=minimum)
