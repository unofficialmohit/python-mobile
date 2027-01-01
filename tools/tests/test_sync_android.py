import hashlib
import sys
import zipfile
from collections.abc import Iterable
from pathlib import Path

import pytest

from python_mobile_tools import lockfile
from python_mobile_tools.lockfile import LockedPackage
from python_mobile_tools.own_builds import OwnBuilds
from python_mobile_tools.package import android_packages
from python_mobile_tools.project import Download
from python_mobile_tools.recipes import Target
from python_mobile_tools.sync import android, cli
from python_mobile_tools.sync.packages import Chooser
from python_mobile_tools.sync.settings import cache_folder

TARGETS = tuple(android_packages.ABIS.values())

LOCK_FILE = """
[[packages]]
name = "ours"
version = "2.0"

[[packages]]
name = "windows-only"
version = "1.0"
marker = 'sys_platform == "win32"'
"""


@pytest.fixture
def published(tmp_path: Path) -> str:
    """A folder with our own builds, as a release has it. They contain one package, `ours`."""
    folder = tmp_path / "published"
    folder.mkdir()
    lines = ['python = "3.15"', "[packages.ours]", 'version = "2.0"']
    for target in TARGETS:
        file = folder / f"ours-{target.name}.whl"
        with zipfile.ZipFile(file, "w") as wheel:
            wheel.writestr("ours.py", "")
        digest = hashlib.sha256(file.read_bytes()).hexdigest()
        lines.append(f'wheels.{target.name} = {{ file = "{file.name}", sha256 = "{digest}" }}')
    (folder / "packages-android.toml").write_text("\n".join(lines), encoding="utf-8")
    return str(folder)


def package(folder: Path, published: str, *abis: str, options: Iterable[str] = ()) -> int:
    lock_file = folder / "pylock.toml"
    lock_file.write_text(LOCK_FILE, encoding="utf-8")
    return cli.main(
        [
            *("android-package", str(lock_file), "--wheels", published, "--min-sdk", "24"),
            *("--libraries", str(folder / "libraries"), "--assets", str(folder / "assets")),
            *(word for abi in abis for word in ("--abi", abi)),
            *options,
        ]
    )


def test_locks_with_our_versions(
    tmp_path: Path, published: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[tuple[object, ...]] = []

    def lock(*files: Path, series: str, options: list[str | Path], cwd: Path) -> None:
        assert tmp_path not in cwd.parents  # uv would obey a pyproject.toml next to the app
        constraints = Path(options[options.index("--constraint") + 1])
        seen.append((*files, constraints.read_text(encoding="utf-8"), "--upgrade" in options))

    monkeypatch.setattr(lockfile, "lock", lock)
    files = tmp_path / "requirements.txt", tmp_path / "pylock.toml"
    command = ["android-lock", *map(str, files), "--wheels", published]
    assert cli.main(command) == 0
    assert cli.main([*command, "--upgrade"]) == 0
    assert seen == [(*files, "ours==2.0", False), (*files, "ours==2.0", True)]


def test_prepares_the_packages_that_android_needs(tmp_path: Path, published: str) -> None:
    assert package(tmp_path, published, "arm64-v8a", "armeabi-v7a") == 0
    parts = (tmp_path / "assets/python-mobile-packages").glob("site-packages-*.zip")
    assert "ours.py" in {name for part in parts for name in zipfile.ZipFile(part).namelist()}
    # nothing for the 32-bit phones that the app also supports: Python doesn't run there
    assert [path.name for path in (tmp_path / "libraries").iterdir()] == ["arm64-v8a"]


def test_leaves_out_what_the_app_does_not_want(
    tmp_path: Path, published: str, capsys: pytest.CaptureFixture[str]
) -> None:
    options = ["--exclude=our*", "--exclude=-typo", "--no-sources"]
    assert package(tmp_path, published, "x86_64", options=options) == 0
    parts = (tmp_path / "assets/python-mobile-packages").glob("site-packages-*.zip")
    assert [name for part in parts for name in zipfile.ZipFile(part).namelist()] == [
        "native-modules.txt"
    ]
    assert package(tmp_path, published, "x86_64", options=["--exclude=../app"]) == 1
    assert "'../app' can't be excluded" in capsys.readouterr().err


def test_refuses_an_app_without_a_processor_for_python(
    tmp_path: Path, published: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert package(tmp_path, published, "armeabi-v7a") == 1
    assert "Python runs on arm64-v8a and x86_64" in capsys.readouterr().err


def locked(name: str, *tags: str) -> LockedPackage:
    files = [
        Download(name, "1.0", f"https://example.com/{name}-1.0-cp315-cp315-{tag}.whl", "0")
        for tag in tags
    ]
    return LockedPackage(name, "1.0", tuple(files))


def tag(target: Target, level: int) -> str:
    return f"android_{level}_{target.machine}"


@pytest.mark.parametrize(
    ("level", "tags", "message"),
    [
        (26, [tag(target, 26) for target in TARGETS], None),
        (
            24,
            [tag(target, 26) for target in TARGETS],
            "needs Android API level 26.*set minSdk to 26",
        ),
        (24, [tag(TARGETS[0], 24)], "no version for Android"),
    ],
)
def test_explains_what_an_app_would_have_to_change(
    level: int, tags: list[str], message: str | None, tmp_path: Path, published: str
) -> None:
    own = OwnBuilds.load(published, "android", "3.15")
    chooser = Chooser("android", "3.15", str(level), own, tmp_path)
    wanted = locked("fast", *tags)
    if message is None:
        assert chooser._choose(wanted, list(TARGETS)) is not None
    else:
        with pytest.raises(RuntimeError, match=message):
            chooser.collect([wanted], TARGETS)


@pytest.mark.parametrize(
    ("system", "variable", "expected"),
    [
        ("darwin", None, "home/Library/Caches/python-mobile"),
        ("linux", None, "home/.cache/python-mobile"),
        ("linux", "XDG_CACHE_HOME", "elsewhere/python-mobile"),
        ("win32", "LOCALAPPDATA", "elsewhere/python-mobile"),
    ],
)
def test_keeps_downloads_where_the_system_wants_them(
    system: str,
    variable: str | None,
    expected: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "platform", system)
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    if variable:
        monkeypatch.setenv(variable, str(tmp_path / "elsewhere"))
    assert cache_folder() == tmp_path / expected


def test_uses_the_files_of_the_release(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[str] = []

    def load(location: str, *_: str) -> None:
        seen.append(location)
        raise RuntimeError

    monkeypatch.setattr(OwnBuilds, "load", load)
    with pytest.raises(RuntimeError):
        android.lock(Path("r.txt"), Path("pylock.toml"))
    assert seen[0].startswith("https://github.com/unofficialmohit/python-mobile/releases/download/")
