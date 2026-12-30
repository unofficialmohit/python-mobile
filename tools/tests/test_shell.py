import sys
from pathlib import Path

import pytest

from python_mobile_tools.shell import CommandError, run


def test_returns_output_with_added_environment() -> None:
    code = "import os; print(os.environ['PM_X'], bool(os.environ['PATH']))"
    assert run([sys.executable, "-c", code], env={"PM_X": "1"}) == "1 True\n"


def test_failure_shows_the_end_of_the_output(tmp_path: Path) -> None:
    log_file = tmp_path / "logs" / "x.log"
    code = "import sys; print('reason'); sys.exit(3)"
    with pytest.raises(CommandError, match=r"exit code 3 \(full log: .*x\.log\)\nreason"):
        run([sys.executable, "-c", code], log_file=log_file)
    assert log_file.read_text(encoding="utf-8") == "reason\n"
