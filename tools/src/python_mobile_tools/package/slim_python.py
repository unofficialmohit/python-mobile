"""Leaves parts out of the finished Python of a release, for apps that want to be smaller.

It changes the Android library (.aar) or Python.xcframework that an app uses, because a release has each only once.
"""

import logging
import py_compile
import shutil
import zipfile
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from python_mobile_tools.package.framework import sign
from python_mobile_tools.package.library import own_python, remove_sources, write_zip
from python_mobile_tools.package.python_android import customize, write_build_id
from python_mobile_tools.sources.download import extract

log = logging.getLogger(__name__)

# Nothing else in Python needs them but doctest, cProfile and the command line tools of asyncio. `pydoc` isn't here,
# because xmlrpc.server imports it, and so does Scrapy. It works without its texts in pydoc_data
DEVELOPER_TOOLS = ("_pyrepl", "pdb", "profiling", "pydoc_data", "unittest")
# On iOS it's a part of Python's only binary, so it stays there
DEVELOPER_MODULES = ("_remote_debugging",)


@dataclass(frozen=True)
class Parts:
    """What to keep."""

    sources: bool = True
    developer_tools: bool = True


def slim(library: Path, output: Path, parts: Parts) -> None:
    """Write a smaller copy of `library` to `output`, which can be the same place."""
    if library.suffix == ".aar":
        change = _slim_android
    elif (library / "Info.plist").is_file() and library.suffix == ".xcframework":
        change = _slim_ios
    else:
        raise RuntimeError(f"{library} is neither python-mobile's .aar nor a Python.xcframework.")
    output.parent.mkdir(parents=True, exist_ok=True)
    # next to the result, so that only a complete one gets its name
    with TemporaryDirectory(prefix=".python-mobile-", dir=output.parent) as temporary:
        finished = Path(temporary) / output.name
        change(library, finished, parts)
        if output.is_dir():
            output.rename(Path(temporary) / "replaced")
        finished.replace(output)
    log.info("Created %s", output)


def _slim_android(library: Path, output: Path, parts: Parts) -> None:
    with TemporaryDirectory(prefix="python-mobile-") as temporary:
        content = Path(temporary) / "library"
        extract(library, content)
        assets = content / "assets" / "python-mobile"
        archives = list(assets.glob("python*.zip"))
        if len(archives) != 1:
            raise RuntimeError(f"{library} isn't the Android library of python-mobile.")
        (archive,) = archives
        standard_library = Path(temporary) / "python"
        extract(archive, standard_library)
        if not parts.developer_tools:
            for module in DEVELOPER_MODULES:
                for file in content.glob(f"jni/*/libpy_{module}.so"):
                    file.unlink()
            _customize_again(content / "jni", standard_library, archive)
        _slim_library(standard_library, parts)
        write_zip(standard_library, archive)
        write_build_id(assets)
        write_zip(content, output, compression=zipfile.ZIP_DEFLATED)


def _customize_again(libraries: Path, standard_library: Path, archive: Path) -> None:
    """Update the list of the compiled modules, so that Python knows that one is missing."""
    names = sorted({path.stem.removeprefix("libpy_") for path in libraries.glob("*/libpy_*.so")})
    source = standard_library / "sitecustomize.py"
    source.write_text(customize(names), encoding="utf-8")
    digits = archive.stem.removeprefix("python")
    series = f"{digits[0]}.{digits[1:]}"
    own_python(series)
    py_compile.compile(
        str(source),
        cfile=str(source.with_suffix(".pyc")),
        dfile=f"python{series}/{source.name}",
        doraise=True,
        invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH,
    )


def _slim_ios(library: Path, output: Path, parts: Parts) -> None:
    shutil.copytree(library, output, symlinks=True)
    frameworks = sorted(output.glob("*/Python.framework"))
    if not frameworks:
        raise RuntimeError(f"{library} isn't the Python.xcframework of python-mobile.")
    for framework in frameworks:
        (standard_library,) = (framework / "lib").glob("python*")
        _slim_library(standard_library, parts)
        # the signature that the framework came with names every file
        sign(framework)


def _slim_library(folder: Path, parts: Parts) -> None:
    if not parts.developer_tools:
        for name in DEVELOPER_TOOLS:
            shutil.rmtree(folder / name, ignore_errors=True)
            for file in (*folder.glob(f"{name}.py*"), *folder.glob(f"__pycache__/{name}.*")):
                file.unlink()
    if not parts.sources:
        remove_sources(folder)
