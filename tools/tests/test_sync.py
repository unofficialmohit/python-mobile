import hashlib
import shutil
import sys
import urllib.error
from pathlib import Path
from typing import Any

import pytest

from python_mobile_tools import lockfile, own_builds
from python_mobile_tools.build import own_packages, wheels
from python_mobile_tools.lockfile import LockedPackage
from python_mobile_tools.own_builds import OwnBuilds
from python_mobile_tools.package import ios_packages
from python_mobile_tools.project import Download, Project
from python_mobile_tools.recipes import Recipe, Target
from python_mobile_tools.shell import CommandError
from python_mobile_tools.sources.download import ChecksumError
from python_mobile_tools.sync import cli, packages, xcode
from python_mobile_tools.sync.packages import Chooser
from python_mobile_tools.sync.settings import Settings

IOS = ios_packages.IOS_TARGETS
PHONE, SIMULATOR, INTEL = IOS


def ios_tag(target: Target, version: str = "13_0") -> str:
    return f"cp315-cp315-ios_{version}_{target.machine}"


def locked(name: str, *tags: str, source: bool = False, marker: str | None = None) -> LockedPackage:
    def download(file: str) -> Download:
        return Download(name, "1.0", f"https://example.com/{file}", hashlib.sha256().hexdigest())

    return LockedPackage(
        name,
        "1.0",
        tuple(download(f"{name}-1.0-{tag}.whl") for tag in tags),
        download(f"{name}-1.0.tar.gz") if source else None,
        marker,
    )


@pytest.fixture
def own(tmp_path: Path) -> OwnBuilds:
    """A published folder with one package, `ours`."""
    folder = tmp_path / "published"
    folder.mkdir()
    lines = ['python = "3.15"', "[packages.ours]", 'version = "2.0"']
    for target in IOS:
        file = folder / f"ours-{target.name}.whl"
        file.write_text(target.name, encoding="utf-8")
        digest = hashlib.sha256(file.read_bytes()).hexdigest()
        lines.append(f'wheels.{target.name} = {{ file = "{file.name}", sha256 = "{digest}" }}')
    (folder / "packages-ios.toml").write_text("\n".join(lines), encoding="utf-8")
    return OwnBuilds.load(str(folder), "ios", "3.15")


@pytest.fixture
def chooser(own: OwnBuilds, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Chooser:
    monkeypatch.setattr(packages, "fetch", lambda download, _: Path(download.filename))
    return Chooser("ios", "3.15", "15.0", own, tmp_path / "cache")


# lock files


def test_reads_a_lock_file(tmp_path: Path) -> None:
    file = tmp_path / "pylock.toml"
    entry = '[[packages]]\nname = "a"\nversion = "1"\n'
    archive = '{ url = "https://example.com/a", hashes = { sha256 = "0" } }'
    file.write_text(f"{entry}marker = \"os_name == 'nt'\"\nsdist = {archive}\n", encoding="utf-8")
    (package,) = lockfile.read(file)
    assert package.source is not None
    assert package.wheels == ()
    assert lockfile.needed_on("ios", [package], "3.15") == []

    file.write_text(f'{entry}vcs = {{ type = "git" }}\n', encoding="utf-8")
    with pytest.raises(RuntimeError, match="a: packages from a vcs aren't supported"):
        lockfile.read(file)


@pytest.mark.parametrize(
    ("marker", "ios", "android"),
    [
        (None, True, True),
        ("sys_platform == 'win32'", False, False),
        ("sys_platform == 'ios'", True, False),
        ("platform_system == 'Android'", False, True),
        ("python_full_version >= '3.15' and platform_python_implementation != 'PyPy'", True, True),
    ],
)
def test_only_what_the_platform_needs(marker: str | None, ios: bool, android: bool) -> None:
    package = locked("a", marker=marker)
    assert bool(lockfile.needed_on("ios", [package], "3.15")) is ios
    assert bool(lockfile.needed_on("android", [package], "3.15")) is android


def test_finds_uv(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UV", "/from/uvx/uv")
    assert lockfile.uv() == "/from/uvx/uv"
    monkeypatch.delenv("UV")
    monkeypatch.setattr(shutil, "which", lambda _: None)
    with pytest.raises(FileNotFoundError, match="uv is missing"):
        lockfile.uv()


def test_uses_our_versions_and_keeps_the_lock_file_clean(
    chooser: Chooser, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    commands: list[list[str]] = []

    def run(command: list[object], **_: object) -> None:
        words = [str(part) for part in command]
        commands.append(words)
        constraints = Path(words[words.index("--constraint") + 1])
        assert constraints.read_text(encoding="utf-8") == "ours==2.0"
        Path(words[words.index("--output-file") + 1]).write_text("packages = []", encoding="utf-8")

    monkeypatch.setattr(lockfile, "run", run)
    folder = tmp_path / "app"
    folder.mkdir()
    for upgrade in (False, True):
        lock_file = folder / "pylock.toml"
        packages.lock(Path("r.txt"), lock_file, chooser.own, made_by="test", upgrade=upgrade)
        assert chooser.packages(lock_file) == []
        assert ("--upgrade" in commands[-1]) is upgrade
    assert [path.name for path in folder.iterdir()] == ["pylock.toml"]


def test_explains_versions_that_do_not_fit(
    chooser: Chooser, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def run(*_: object, **__: object) -> None:
        raise CommandError("you require ours==1.0")

    monkeypatch.setattr(lockfile, "run", run)
    with pytest.raises(
        RuntimeError, match=r"(?s)you require ours==1\.0.*one version each: ours==2"
    ):
        packages.lock(Path("r.txt"), tmp_path / "x", chooser.own, made_by="test", upgrade=False)


# wheels


def test_prefers_our_build_then_a_compiled_then_a_pure_wheel(chooser: Chooser) -> None:
    compiled = locked("fast", "py3-none-any", *map(ios_tag, IOS))
    pure = locked("half", "py3-none-any", ios_tag(PHONE))
    chosen = chooser.collect([locked("ours"), compiled, pure], IOS)
    assert [path.name for path in chosen[SIMULATOR]] == [
        "ours-ios_arm64_iphonesimulator.whl",
        f"fast-1.0-{ios_tag(SIMULATOR)}.whl",
        "half-1.0-py3-none-any.whl",
    ]


def test_names_every_package_that_cannot_be_added(chooser: Chooser) -> None:
    wanted = [
        locked("desktop", "cp315-cp315-macosx_11_0_arm64", source=True),
        locked("fine", "py3-none-any"),
        locked("newer", *(ios_tag(target, "17_2") for target in (PHONE, SIMULATOR))),
        locked("older", *(ios_tag(target).replace("315", "314") for target in IOS)),
    ]
    with pytest.raises(RuntimeError) as failure:
        chooser.collect(wanted, IOS)
    assert str(failure.value).splitlines()[1:] == [
        "  desktop 1.0 has compiled code, but no version for iPhones.",
        "  newer 1.0 needs iOS 17.2. If your app does too, add --ios 17.2.",
        "  older 1.0 has compiled code, but no version for iPhones.",
    ]


@pytest.mark.parametrize(
    ("tag", "usable"), [("py3-none-any", True), ("cp315-cp315-macosx_11_0_arm64", False)]
)
def test_builds_a_package_that_has_only_its_source(
    tag: str, usable: bool, chooser: Chooser, monkeypatch: pytest.MonkeyPatch
) -> None:
    builds: list[str] = []

    def run(command: list[object], **_: object) -> None:
        output = Path(str(command[command.index("--out-dir") + 1]))
        output.mkdir(parents=True)
        (output / f"old-1.0-{tag}.whl").touch()
        builds.append(str(command[-1]))

    monkeypatch.setattr(packages, "run", run)
    package = locked("old", source=True)
    for _ in range(2):
        if usable:
            (wheel,) = chooser.collect([package], IOS)[PHONE]
            assert wheel.name == "old-1.0-py3-none-any.whl"
        else:
            with pytest.raises(RuntimeError, match=r"old 1\.0 has compiled code"):
                chooser.collect([package], IOS)
    assert builds == ["old-1.0.tar.gz"]  # and not a second time


def test_a_package_with_neither_wheels_nor_source(chooser: Chooser) -> None:
    with pytest.raises(RuntimeError, match="can't be added"):
        chooser.collect([locked("empty")], IOS)


def test_leaves_out_the_intel_simulator_only_when_it_has_to(chooser: Chooser) -> None:
    everywhere = [locked("ours"), locked("a", *map(ios_tag, IOS)), locked("b", "py3-none-any")]
    assert xcode._targets(chooser, everywhere) == list(IOS)
    without = locked("c", *map(ios_tag, (PHONE, SIMULATOR)))
    assert xcode._targets(chooser, [*everywhere, without]) == [PHONE, SIMULATOR]


# the packages we compile


def test_index_of_our_packages(
    repository: Project, project: Project, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("brotli", "pillow"):  # pillow is only for Android
        shutil.copytree(repository.packages / name, project.packages / name)

    def build(_: Project, recipe: Recipe, target: Target) -> Path:
        wheel = tmp_path / f"{recipe.name}-{target.name}.whl"
        wheel.write_text(target.name, encoding="utf-8")
        return wheel

    monkeypatch.setattr(wheels, "build", build)
    folder = own_packages.build(project, "ios").parent
    builds = OwnBuilds.load(str(folder), "ios", "3.15")
    assert builds.versions == {
        "brotli": Recipe.load(project.packages / "brotli" / "recipe.toml").source.version
    }
    assert builds.fetch("brotli", PHONE, tmp_path).read_text(encoding="utf-8") == PHONE.name
    (folder / f"brotli-{PHONE.name}.whl").write_text("changed", encoding="utf-8")
    with pytest.raises(ChecksumError, match="isn't the file"):
        builds.fetch("brotli", PHONE, tmp_path)


def test_our_packages_from_a_release(own: OwnBuilds, monkeypatch: pytest.MonkeyPatch) -> None:
    address = "https://example.com/1.2.0"
    index = (Path(own.location) / "packages-ios.toml").read_text(encoding="utf-8")
    asked: list[str] = []

    def fetch_text(url: str) -> str:
        asked.append(url)
        return index

    monkeypatch.setattr(own_builds, "fetch_text", fetch_text)
    monkeypatch.setattr(own_builds, "fetch", lambda download, _: Path(download.url))
    builds = OwnBuilds.load(address, "ios", "3.15")
    assert asked == [f"{address}/packages-ios.toml"]
    assert builds.fetch("ours", PHONE, Path()) == Path(f"{address}/ours-{PHONE.name}.whl")


def test_explains_a_missing_or_wrong_index(own: OwnBuilds, monkeypatch: pytest.MonkeyPatch) -> None:
    def fetch_text(_: str) -> str:
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(own_builds, "fetch_text", fetch_text)
    for location in ("https://example.com", "/nowhere"):
        with pytest.raises(RuntimeError, match="Can't read the list of compiled packages"):
            OwnBuilds.load(location, "ios", "3.15")
    with pytest.raises(RuntimeError, match=r"is for Python 3\.15, not 3\.16"):
        OwnBuilds.load(own.location, "ios", "3.16")


# the folder for Xcode


@pytest.fixture
def app(tmp_path: Path, own: OwnBuilds, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An app that wants one package, on a computer where uv and Apple's tools always succeed."""
    folder = tmp_path / "app"
    folder.mkdir()
    (folder / "requirements.txt").write_text("ours\n", encoding="utf-8")

    def lock(_: Path, lock_file: Path, **__: object) -> None:
        kept = lock_file.read_text(encoding="utf-8") if lock_file.is_file() else ""
        entry = '[[packages]]\nname = "ours"\nversion = "2.0"\n'
        lock_file.write_text(f"# {len(kept)}\n{entry}", encoding="utf-8")

    def package(_: object, __: object, output: Path, ___: Path) -> list[Path]:
        names = ["PythonPackages", "Py_ours"]
        for name in names:
            (output / f"{name}.xcframework").mkdir(parents=True)
        return [output / f"{name}.xcframework" for name in names]

    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(lockfile, "lock", lock)
    monkeypatch.setattr(ios_packages, "package", package)
    return folder


def sync(app: Path, own: OwnBuilds, *options: str) -> int:
    return cli.main(["sync", str(app), "--wheels", own.location, *options])


def test_creates_a_folder_for_spm_and_cocoapods(app: Path, own: OwnBuilds) -> None:
    assert sync(app, own, "--ios", "17") == 0
    output = app / "PythonPackages"
    assert {path.name for path in output.iterdir()} == {
        "Frameworks",
        "Package.swift",
        "PythonPackages.podspec",
        "pylock.toml",
    }
    manifest = (output / "Package.swift").read_text(encoding="utf-8")
    assert '  "Py_ours",\n' in manifest
    assert '.iOS("17.0")' in manifest
    assert r"Frameworks/\($0).xcframework" in manifest
    podspec = (output / "PythonPackages.podspec").read_text(encoding="utf-8")
    assert "s.platform = :ios, '17.0'" in podspec
    major, minor, _ = Settings.load().version.split(".")
    compatible = f"{major}.0" if major != "0" else f"0.{minor}.0"
    assert f"s.dependency 'python-mobile', '~> {compatible}'" in podspec


def test_a_second_run_starts_from_the_same_versions(app: Path, own: OwnBuilds) -> None:
    lock_file = app / "PythonPackages" / "pylock.toml"
    assert sync(app, own) == 0
    size = len(lock_file.read_text(encoding="utf-8"))
    (app / "PythonPackages" / "Frameworks" / "Py_gone.xcframework").mkdir()
    assert sync(app, own) == 0
    assert lock_file.read_text(encoding="utf-8").startswith(f"# {size}\n")
    assert not (app / "PythonPackages" / "Frameworks" / "Py_gone.xcframework").exists()


def test_does_nothing_until_something_changes(
    app: Path, own: OwnBuilds, monkeypatch: pytest.MonkeyPatch
) -> None:
    runs: list[Path] = []
    package = ios_packages.package

    def count(*arguments: Any) -> list[Path]:
        runs.append(arguments[2])
        return package(*arguments)

    def runs_again(*options: str) -> bool:
        before = len(runs)
        assert sync(app, own, *options) == 0
        return len(runs) > before

    monkeypatch.setattr(ios_packages, "package", count)
    output = app / "PythonPackages"
    assert runs_again()
    assert not runs_again()

    (app / "requirements.txt").write_text("ours\n-r more.txt\n", encoding="utf-8")
    (app / "more.txt").write_text("a\n", encoding="utf-8")
    assert runs_again()
    (app / "more.txt").write_text("b\n", encoding="utf-8")
    assert runs_again()
    assert runs_again("--ios", "17")
    assert not runs_again("--ios", "17.0")
    assert runs_again()
    with (output / "pylock.toml").open("a", encoding="utf-8") as lock_file:
        lock_file.write("# somebody else's versions\n")
    assert runs_again()
    shutil.rmtree(output / "Frameworks" / "Py_ours.xcframework")
    assert runs_again()
    (output / "PythonPackages.podspec").unlink()
    assert runs_again()
    with (Path(own.location) / "packages-ios.toml").open("a", encoding="utf-8") as index:
        index.write("# built again\n")
    assert runs_again()
    assert runs_again("--upgrade")
    assert not runs_again()
    assert runs_again("--exclude", "**/tests")
    assert not runs_again("--exclude", "**/tests")
    assert runs_again("--exclude", "**/tests", "--no-sources")
    assert runs_again("--exclude", "**/tests", "--exclude", "twisted/conch", "--no-sources")
    assert runs_again()


def test_needs_no_internet_when_nothing_changed(
    app: Path, own: OwnBuilds, monkeypatch: pytest.MonkeyPatch
) -> None:
    index = (Path(own.location) / "packages-ios.toml").read_text(encoding="utf-8")
    monkeypatch.setattr(own_builds, "fetch_text", lambda _: index)
    monkeypatch.setattr(OwnBuilds, "fetch", lambda *_: Path("ours.whl"))
    assert cli.main(["sync", str(app)]) == 0

    def fetch_text(_: str) -> str:
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(own_builds, "fetch_text", fetch_text)
    assert cli.main(["sync", str(app)]) == 0
    assert cli.main(["sync", str(app), "--upgrade"]) == 1


def test_starts_from_a_lock_file_alone(app: Path, own: OwnBuilds) -> None:
    """Somebody cloned a project that keeps the packages themselves out of Git."""
    output = app / "PythonPackages"
    assert sync(app, own) == 0
    size = len((output / "pylock.toml").read_text(encoding="utf-8"))
    shutil.rmtree(output / "Frameworks")
    for file in ("Package.swift", "PythonPackages.podspec"):
        (output / file).unlink()
    (output / ".DS_Store").touch()
    assert sync(app, own) == 0
    assert (output / "pylock.toml").read_text(encoding="utf-8").startswith(f"# {size}\n")
    assert (output / "Frameworks").is_dir()


def test_keeps_the_folder_and_the_lock_file_elsewhere(app: Path, own: OwnBuilds) -> None:
    """React Native's package does this, because its own folder disappears with node_modules."""
    generated, lock_file = app / "node_modules" / "new", app / "pylock.ios.toml"
    places = ("--output", str(generated), "--lock-file", str(lock_file))
    output = generated / "PythonPackages"

    def runs_again() -> bool:
        mark = output / "Frameworks" / "mark"
        mark.touch()
        assert sync(app, own, *places) == 0
        return not mark.exists()

    assert sync(app, own, *places) == 0
    assert {path.name for path in app.iterdir()} == {
        "node_modules",
        "pylock.ios.toml",
        "requirements.txt",
    }
    assert not (output / "pylock.toml").exists()
    assert not runs_again()

    lock_file.write_text("# somebody else's versions\n", encoding="utf-8")
    assert runs_again()
    assert lock_file.read_text(encoding="utf-8").startswith("# 27\n")

    shutil.rmtree(generated)
    size = len(lock_file.read_text(encoding="utf-8"))
    assert sync(app, own, *places) == 0
    assert lock_file.read_text(encoding="utf-8").startswith(f"# {size}\n")


def test_follows_included_requirements(tmp_path: Path) -> None:
    def write(name: str, text: str) -> None:
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")

    write("requirements.txt", "flask # -r no.txt\n-r base/all.txt\n--constraint=limits.txt\n")
    write("base/all.txt", "-r more.txt\n-c https://example.com/limits.txt\n")
    write("base/more.txt", "-r ../requirements.txt\n")  # a circle must not run forever
    found = packages.requirement_files(tmp_path / "requirements.txt")
    # the missing limits.txt is part of it too
    assert [path.relative_to(tmp_path).as_posix() for path in found] == [
        "requirements.txt",
        "base/all.txt",
        "base/more.txt",
        "limits.txt",
    ]


def test_a_failed_run_changes_nothing(
    app: Path, own: OwnBuilds, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert sync(app, own) == 0
    before = sorted((app / "PythonPackages").rglob("*"))

    def fail(*_: object) -> None:
        raise RuntimeError("lipo failed")

    monkeypatch.setattr(ios_packages, "package", fail)
    assert sync(app, own, "--upgrade") == 1
    assert "lipo failed" in capsys.readouterr().err
    assert sorted((app / "PythonPackages").rglob("*")) == before


def test_never_replaces_somebody_elses_folder(
    app: Path, own: OwnBuilds, capsys: pytest.CaptureFixture[str]
) -> None:
    (app / "PythonPackages").mkdir()
    (app / "PythonPackages" / "mine.py").touch()
    assert sync(app, own) == 1
    assert "isn't from python-mobile" in capsys.readouterr().err
    assert (app / "PythonPackages" / "mine.py").is_file()


def test_says_what_is_missing(
    app: Path, own: OwnBuilds, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (app / "requirements.txt").unlink()
    assert sync(app, own) == 1
    assert "requirements.txt is missing" in capsys.readouterr().err
    monkeypatch.setattr(sys, "platform", "linux")
    assert sync(app, own) == 1
    assert "only on a Mac" in capsys.readouterr().err


def test_refuses_an_ios_version_that_is_none(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit):
        cli.main(["sync", "--ios", "new"])
    assert "is not a version such as 17.0" in capsys.readouterr().err
