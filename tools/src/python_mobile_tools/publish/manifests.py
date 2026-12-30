"""Renders the files that repeat what versions.toml says."""

from importlib import resources
from string import Template
from typing import TYPE_CHECKING

from python_mobile_tools.publish.assets import FOR_COCOAPODS

if TYPE_CHECKING:
    from pathlib import Path

    from python_mobile_tools.project import Project, Versions

PODSPEC = "python-mobile.podspec"
XCFRAMEWORK = ".xcframework.zip"
GRADLE_PLUGIN = (
    "android/gradle-plugin/src/main/resources/io/github/unofficialmohit/pythonmobile/gradle"
)


def render(versions: Versions) -> dict[str, str]:
    """Return the text of every generated file by its path in the repository."""
    values = {
        "version": versions.library,
        "repository": versions.repository,
        "python_version": versions.cpython.version,
        "ios_target": versions.ios_deployment_target,
        "ios_major": versions.ios_deployment_target.split(".", 1)[0],
        "android_abis": ",".join(versions.android),
        "checksums": _swift_dictionary(
            {
                name.removesuffix(XCFRAMEWORK): digest
                for name, digest in versions.artifacts.items()
                if name.endswith(XCFRAMEWORK)
            }
        ),
        "pod_source": _pod_source(versions),
        "python_series": versions.python_series,
        "uv_version": next(iter(versions.uv.values())).version,
        "uv_files": "\n".join(
            f"uv.{computer}.{name}={value}"
            for computer, file in versions.uv.items()
            for name, value in (("url", file.url), ("sha256", file.sha256))
        ),
    }
    return {
        "Package.swift": _fill("Package.swift.template", values),
        PODSPEC: _fill("podspec.template", values),
        "android/gradle.properties": _fill("gradle.properties.template", values),
        f"{GRADLE_PLUGIN}/versions.properties": _fill("versions.properties.template", values),
        "examples/android/gradle.properties": _fill("example-gradle.properties.template", values),
        "tools/src/python_mobile_tools/sync/settings.toml": _fill("settings.toml.template", values),
    }


def write(project: Project) -> list[Path]:
    """Update the generated files and return the ones that changed."""
    contents = _contents(project)
    changed = outdated(project)
    for path in changed:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents[path.relative_to(project.root).as_posix()], encoding="utf-8")
    return changed


def outdated(project: Project) -> list[Path]:
    """Return the generated files that do not match versions.toml."""
    return [
        project.root / name
        for name, text in _contents(project).items()
        if not (project.root / name).is_file()
        or (project.root / name).read_text(encoding="utf-8") != text
    ]


def _contents(project: Project) -> dict[str, str]:
    return render(project.versions)


def _swift_dictionary(values: dict[str, str]) -> str:
    # in one line, because swift-format wants that for as long as it fits
    entries = ", ".join(f'"{key}": "{value}"' for key, value in values.items())
    return f"[{entries or ':'}]"


def _pod_source(versions: Versions) -> str:
    url = f"{versions.repository}/releases/download/{versions.library}/{FOR_COCOAPODS}"
    digest = versions.artifacts.get(FOR_COCOAPODS)
    return f"{{ :http => '{url}'" + (f", :sha256 => '{digest}' }}" if digest else " }")


def _fill(template: str, values: dict[str, str]) -> str:
    source = resources.files("python_mobile_tools.publish") / "templates" / template
    return Template(source.read_text(encoding="utf-8")).substitute(values)
