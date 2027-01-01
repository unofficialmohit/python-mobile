import io
import shutil
import sys
import zipfile
from pathlib import Path

import pytest

from python_mobile_tools.package import library, slim_python
from python_mobile_tools.package.python_android import customize
from python_mobile_tools.shell import run
from python_mobile_tools.sync import cli

MODULES = ["_remote_debugging", "_ssl"]
SOURCES = {
    "os.py": "import sys\n",
    "pdb.py": "",
    "pydoc.py": "",
    "pydoc_data/topics.py": "",
    "unittest/__init__.py": "",
    "unittest/mock.py": "",
    "xmlrpc/client.py": "",
    "certifi/cacert.pem": "certificates",
    "sitecustomize.py": customize(MODULES),
}


def standard_library(folder: Path, *, beside_source: bool) -> Path:
    for name, text in SOURCES.items():
        file = folder / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
    python = library.own_python("3.15")
    library.compile_bytecode(python, folder, "python3.15", beside_source=beside_source)
    return folder


@pytest.fixture
def aar(tmp_path: Path) -> Path:
    content = tmp_path / "content"
    assets = content / "assets" / "python-mobile"
    library.write_zip(
        standard_library(tmp_path / "python", beside_source=True), assets / "python315.zip"
    )
    (assets / "cacert.pem").write_text("certificates", encoding="utf-8")
    (assets / "build-id").write_text("old", encoding="utf-8")
    for abi in ("arm64-v8a", "x86_64"):
        for name in ("libpython3.15", *(f"libpy_{module}" for module in MODULES)):
            file = content / "jni" / abi / f"{name}.so"
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(abi, encoding="utf-8")
    (content / "classes.jar").write_text("classes", encoding="utf-8")
    result = tmp_path / "python-mobile-1.0.0.aar"
    library.write_zip(content, result)
    return result


def python_files(aar: Path) -> zipfile.ZipFile:
    with zipfile.ZipFile(aar) as content:
        return zipfile.ZipFile(io.BytesIO(content.read("assets/python-mobile/python315.zip")))


def test_android_without_sources_and_developer_tools(aar: Path, tmp_path: Path) -> None:
    before = aar.read_bytes()
    output = tmp_path / "new" / "small.aar"
    options = ["--output", str(output), "--no-sources", "--no-developer-tools"]
    assert cli.main(["slim-python", str(aar), *options]) == 0
    assert aar.read_bytes() == before
    assert [path.name for path in output.parent.iterdir()] == ["small.aar"]

    with zipfile.ZipFile(output) as content:
        names = content.namelist()
        assert len(content.read("assets/python-mobile/build-id")) == 16
        assert content.read("classes.jar") == b"classes"
    assert "jni/x86_64/libpy__ssl.so" in names
    assert not any("_remote_debugging" in name for name in names)
    with python_files(output) as files:
        # Python can read a compressed zip only with a module that it would have to find first
        assert all(info.compress_type == zipfile.ZIP_STORED for info in files.infolist())
        assert set(files.namelist()) == {
            "os.pyc",
            "pydoc.pyc",
            "xmlrpc/client.pyc",
            "certifi/cacert.pem",
            "sitecustomize.pyc",
        }
        customized = files.read("sitecustomize.pyc")
    assert b"_ssl" in customized
    assert b"_remote_debugging" not in customized


def test_android_keeps_what_nobody_wants_to_lose(aar: Path) -> None:
    with python_files(aar) as files:
        everything = set(files.namelist())
    assert cli.main(["slim-python", str(aar)]) == 0  # in place
    with python_files(aar) as files:
        assert set(files.namelist()) == everything
    assert cli.main(["slim-python", str(aar), "--no-sources"]) == 0
    with python_files(aar) as files:
        assert {"unittest/mock.pyc", "pdb.pyc"} <= set(files.namelist())
    with zipfile.ZipFile(aar) as content:
        assert "jni/arm64-v8a/libpy__remote_debugging.so" in content.namelist()


def test_ios_is_signed_after_the_change(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    signed: dict[str, set[str]] = {}

    def sign(framework: Path) -> None:
        files = framework.rglob("*")
        signed[framework.parent.name] = {path.name for path in files if path.is_file()}

    monkeypatch.setattr(slim_python, "sign", sign)
    xcframework = tmp_path / "Python.xcframework"
    for name in ("ios-arm64", "ios-arm64_x86_64-simulator"):
        folder = xcframework / name / "Python.framework" / "lib" / "python3.15"
        standard_library(folder, beside_source=False)
    (xcframework / "Info.plist").touch()
    options = ["--no-sources", "--no-developer-tools"]
    for _ in range(2):  # a second time changes nothing
        assert cli.main(["slim-python", str(xcframework), *options]) == 0
        assert [path.name for path in tmp_path.iterdir()] == ["Python.xcframework"]
        assert set(signed) == {"ios-arm64", "ios-arm64_x86_64-simulator"}
        for files in signed.values():
            assert files == {
                "os.pyc",
                "pydoc.pyc",
                "client.pyc",
                "cacert.pem",
                "sitecustomize.pyc",
            }


def test_refuses_other_files(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    other = tmp_path / "other.aar"
    with zipfile.ZipFile(other, "w") as content:
        content.writestr("classes.jar", "")
    (tmp_path / "Other.xcframework").mkdir()
    (tmp_path / "Other.xcframework" / "Info.plist").touch()
    for name in ("other.aar", "Other.xcframework", "missing.xcframework", "text.txt"):
        assert cli.main(["slim-python", str(tmp_path / name)]) == 1
        assert name in capsys.readouterr().err
    assert zipfile.is_zipfile(other)


def test_python_runs_without_sources(tmp_path: Path) -> None:
    """Bytecode in a zip and in a folder, as both platforms have it."""
    folder = standard_library(tmp_path / "python", beside_source=True)
    (folder / "xmlrpc" / "client.py").unlink()
    (folder / "xmlrpc" / "client.pyc").unlink()
    (folder / "greeting.py").write_text("text = 'hello'\n", encoding="utf-8")
    library.compile_bytecode(library.own_python("3.15"), folder, "x", beside_source=True)
    library.remove_sources(folder)
    library.write_zip(folder, tmp_path / "python.zip")
    shutil.rmtree(folder / "unittest")
    for place in (folder, tmp_path / "python.zip"):
        code = (
            f"import sys; sys.path.insert(0, {str(place)!r}); import greeting; print(greeting.text)"
        )
        assert run([sys.executable, "-I", "-c", code]).strip() == "hello"
