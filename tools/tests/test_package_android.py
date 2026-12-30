import sys
import zipfile
from pathlib import Path

import pytest

from python_mobile_tools.build import cpython_android
from python_mobile_tools.package import library, python_android
from python_mobile_tools.project import Download, Project

ABIS = {"arm64-v8a": "aarch64", "x86_64": "x86_64"}
LIBRARIES = (
    "libpython3.so",
    "libpython3.15.so",
    "libcrypto_python.so",
    "libssl_python.so",
    "libsqlite3_python.so",
)


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def prefixes(project: Project, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    """An unpacked CPython for both ABIs, and a small wheel for every download."""
    result = {}
    for abi, processor in ABIS.items():
        lib = project.root / abi / "lib"
        for name in (*LIBRARIES, "libssl.so"):
            write(lib / name, abi)
        for module in ("_ssl", "zlib", "_testcapi", "_ctypes_test", "xxlimited"):
            write(lib / f"python3.15/lib-dynload/{module}.cpython-315-{processor}.so", "")
        write(lib / "python3.15" / "os.py", "import sys\n")
        write(lib / "python3.15" / "test" / "test_os.py", "")
        write(lib / "python3.15" / f"_sysconfigdata__android_{processor}.py", "")
        result[abi] = lib.parent

    def fetch(download: Download, folder: Path) -> Path:
        path = folder / f"{download.name}.whl"
        folder.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(path, "w") as wheel:
            wheel.writestr(f"{download.name}/__init__.py", "")
            wheel.writestr(f"{download.name}/cacert.pem", "certificates")
        return path

    write(project.runtime_package / "startup.py", "")
    monkeypatch.setattr(library, "fetch", fetch)
    return result


def test_native_code_goes_where_android_loads_it(
    project: Project, prefixes: dict[str, Path]
) -> None:
    output = python_android.package(project, prefixes)
    for abi in ABIS:
        assert {path.name for path in (output / "jniLibs" / abi).iterdir()} == {
            *LIBRARIES,
            "libpy__ssl.so",
            "libpy_zlib.so",
        }


def test_zip_holds_everything_written_in_python(
    project: Project, prefixes: dict[str, Path]
) -> None:
    assets = python_android.package(project, prefixes) / "assets" / "python-mobile"
    assert (assets / "cacert.pem").read_text(encoding="utf-8") == "certificates"
    with zipfile.ZipFile(assets / "python315.zip") as archive:
        names = set(archive.namelist())
        assert all(info.compress_type == zipfile.ZIP_STORED for info in archive.infolist())
        customize = archive.read("sitecustomize.py").decode()
    assert {"os.py", "os.pyc", "certifi/__init__.pyc", "python_mobile/startup.py"} <= names
    assert {f"_sysconfigdata__android_{processor}.py" for processor in ABIS.values()} <= names
    assert not any(name.startswith("test/") for name in names)
    assert "native_modules.install(['_ssl', 'zlib'])" in customize
    assert "paths.activate()" in customize


def test_build_id_changes_only_with_the_content(
    project: Project, prefixes: dict[str, Path]
) -> None:
    def build_id() -> str:
        output = python_android.package(project, prefixes)
        return (output / "assets" / "python-mobile" / "build-id").read_text(encoding="ascii")

    first = build_id()
    assert build_id() == first
    write(prefixes["x86_64"] / "lib" / "python3.15" / "os.py", "import sys, time\n")
    assert build_id() != first


def test_refuses_abis_with_different_modules(project: Project, prefixes: dict[str, Path]) -> None:
    write(prefixes["x86_64"] / "lib/python3.15/lib-dynload/_extra.cpython-315-x86_64.so", "")
    with pytest.raises(RuntimeError, match=r"x86_64 has other compiled modules: \['_extra'\]"):
        python_android.package(project, prefixes)


def test_notices_a_new_library_of_python(project: Project, prefixes: dict[str, Path]) -> None:
    # the packages of an app are checked against the same list
    write(prefixes["x86_64"] / "lib" / "libnew_python.so", "")
    with pytest.raises(RuntimeError, match=r"than expected: \['libnew_python\.so'\]"):
        python_android.package(project, prefixes)


def test_refuses_to_write_bytecode_of_another_python() -> None:
    with pytest.raises(RuntimeError, match=r"Packaging Python 3\.99 needs Python 3\.99"):
        library.own_python("3.99")
    assert library.own_python("3.15") == Path(sys.executable)


def test_unpacks_each_abi_once(project: Project, monkeypatch: pytest.MonkeyPatch) -> None:
    unpacked: list[str] = []

    def extract(archive: Path, folder: Path) -> None:
        unpacked.append(archive.name)
        write(folder / "prefix" / "lib" / "libpython3.15.so", "")

    monkeypatch.setattr(cpython_android, "fetch", lambda download, _: Path(download.filename))
    monkeypatch.setattr(cpython_android, "extract", extract)
    first = cpython_android.prefixes(project)
    assert cpython_android.prefixes(project) == first
    assert len(unpacked) == 2
    assert set(first) == set(ABIS)
