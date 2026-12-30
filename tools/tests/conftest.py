import shutil
from pathlib import Path

import pytest

from python_mobile_tools.project import Project

REPOSITORY = Path(__file__).resolve().parents[2]


@pytest.fixture
def repository() -> Project:
    """The real repository, for checks that must hold for what is committed."""
    return Project(REPOSITORY)


@pytest.fixture
def project(tmp_path: Path) -> Project:
    """An empty project with the real versions.toml."""
    shutil.copy(REPOSITORY / "versions.toml", tmp_path)
    return Project(tmp_path)
