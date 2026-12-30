"""Compiles every package that has a recipe, and lists the results in an index for `python-mobile sync`."""

import logging
import shutil
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING

from python_mobile_tools.build import wheels
from python_mobile_tools.own_builds import index_name
from python_mobile_tools.recipes import TARGETS, Recipe
from python_mobile_tools.sources.download import sha256

if TYPE_CHECKING:
    from pathlib import Path

    from python_mobile_tools.project import Project
    from python_mobile_tools.recipes import Target

log = logging.getLogger(__name__)

PARALLEL_BUILDS = 3


def build(project: Project, platform: str) -> Path:
    """Fill the folder that a release publishes, for `ios` or `android`, and return its index."""
    every_recipe = map(Recipe.load, sorted(project.packages.glob("*/recipe.toml")))
    recipes = [recipe for recipe in every_recipe if platform in recipe.platforms]
    targets = [target for target in TARGETS if target.platform == platform]
    jobs = [(recipe, target) for recipe in recipes for target in targets]
    with ThreadPoolExecutor(PARALLEL_BUILDS) as pool:
        built = dict(zip(jobs, pool.map(lambda job: wheels.build(project, *job), jobs), strict=True))

    index = project.own_packages / index_name(platform)
    index.parent.mkdir(parents=True, exist_ok=True)
    for wheel in built.values():
        shutil.copy(wheel, index.parent)
    index.write_text(_index(project, recipes, targets, built), encoding="utf-8")
    log.info("Created %s with %d packages", index, len(recipes))
    return index


def _index(
    project: Project,
    recipes: list[Recipe],
    targets: list[Target],
    built: dict[tuple[Recipe, Target], Path],
) -> str:
    lines = [f'python = "{project.versions.python_series}"']
    for recipe in recipes:
        lines += ["", f"[packages.{recipe.name}]", f'version = "{recipe.source.version}"']
        for target in targets:
            wheel = built[recipe, target]
            lines.append(
                f'wheels.{target.name} = {{ file = "{wheel.name}", sha256 = "{sha256(wheel)}" }}'
            )
    return "\n".join(lines) + "\n"
