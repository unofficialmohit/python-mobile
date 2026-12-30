from pathlib import Path

import pytest

from python_mobile_tools.project import Project
from python_mobile_tools.recipes import TARGETS, Recipe

PHONE, SIMULATOR, _, ANDROID, _ = TARGETS


def test_target_names() -> None:
    assert (PHONE.name, PHONE.arch) == ("ios_arm64_iphoneos", "arm64")
    assert TARGETS[2].arch == "x86_64"
    assert [target.abi for target in TARGETS[3:]] == ["arm64-v8a", "x86_64"]


def test_downloads_belong_to_a_target_a_platform_or_all(tmp_path: Path) -> None:
    file = tmp_path / "example" / "recipe.toml"
    file.parent.mkdir()
    entries = "".join(
        f'[[download]]\nname = "{name}"\n{target}url = "https://x/{name}"\nsha256 = "0"\n'
        for name, target in {
            "everywhere": "",
            "android-only": 'target = "android"\n',
            "phone-only": 'target = "ios_arm64_iphoneos"\n',
        }.items()
    )
    package = '[package]\nversion = "1"\nurl = "https://x/example.tar.gz"\nsha256 = "0"\n'
    file.write_text(package + entries, encoding="utf-8")

    recipe = Recipe.load(file)
    assert (recipe.name, recipe.folder) == ("example", file.parent)
    found = {target: [item.name for item in recipe.downloads_for(target)] for target in TARGETS}
    assert found[PHONE] == ["everywhere", "phone-only"]
    assert found[SIMULATOR] == ["everywhere"]
    assert found[ANDROID] == ["everywhere", "android-only"]


def test_a_recipe_can_be_for_one_platform(tmp_path: Path) -> None:
    file = tmp_path / "recipe.toml"
    package = '[package]\nversion = "1"\nurl = "https://x/example.tar.gz"\nsha256 = "0"\n'
    file.write_text(package, encoding="utf-8")
    assert Recipe.load(file).platforms == ("ios", "android")
    file.write_text(f'platforms = ["ios"]\n{package}', encoding="utf-8")
    assert Recipe.load(file).platforms == ("ios",)


@pytest.mark.parametrize("target", TARGETS, ids=lambda target: target.name)
def test_every_recipe_has_one_download_of_a_name_per_target(
    repository: Project, target: object
) -> None:
    for file in repository.packages.glob("*/recipe.toml"):
        recipe = Recipe.load(file)
        names = [item.name for item in recipe.downloads_for(target)]  # type: ignore[arg-type]
        assert len(names) == len(set(names)), recipe.name
        assert all(len(item.sha256) == 64 for _, item in recipe.downloads), recipe.name
