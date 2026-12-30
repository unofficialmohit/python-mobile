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


def test_a_stuck_program_shows_its_output_too() -> None:
    code = "import time; print('waiting for é', flush=True); time.sleep(60)"
    with pytest.raises(CommandError, match=r"stopped after 2 seconds\nwaiting for é"):
        run([sys.executable, "-c", code], env={"PYTHONUTF8": "1"}, timeout=2)
    with pytest.raises(CommandError, match=r"stopped after 0 seconds\n$"):
        run([sys.executable, "-c", "import time; time.sleep(60)"], timeout=0.1)
