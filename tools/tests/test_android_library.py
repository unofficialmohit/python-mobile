import json
from pathlib import Path

import pytest

from python_mobile_tools.package import android_library


def module_with_jvm(tmp_path: Path, *versions: int | None) -> Path:
    """Write a Gradle module file whose variants name these JVM versions, and None for no attribute."""
    variants = []
    for number, version in enumerate(versions):
        attributes: dict[str, object] = {"org.gradle.usage": "java-api"}
        if version is not None:
            attributes["org.gradle.jvm.version"] = version
        variants.append({"name": f"variant{number}", "attributes": attributes})
    path = tmp_path / "library.module"
    path.write_text(json.dumps({"formatVersion": "1.1", "variants": variants}), encoding="utf-8")
    return path


def test_accepts_a_module_for_jdk_17(tmp_path: Path) -> None:
    android_library.check_jvm(module_with_jvm(tmp_path, 17, 17))


def test_accepts_a_module_without_a_jvm(tmp_path: Path) -> None:
    android_library.check_jvm(module_with_jvm(tmp_path, None, 17))


def test_refuses_a_module_for_a_newer_jvm(tmp_path: Path) -> None:
    module = module_with_jvm(tmp_path, 17, 21)
    with pytest.raises(RuntimeError, match="variant1 needs JVM 21, but apps build with JDK 17"):
        android_library.check_jvm(module)
