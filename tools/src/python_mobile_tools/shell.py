"""Starts other programs."""

import logging
import os
import shlex
import subprocess
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

log = logging.getLogger(__name__)

TAIL_LINES = 40


class CommandError(RuntimeError):
    """A program failed or took too long; the message ends with the last lines it wrote."""


def run(
    command: Sequence[str | Path],
    *,
    cwd: Path | None = None,
    env: Mapping[str, str] | None = None,
    log_file: Path | None = None,
    timeout: float | None = None,
) -> str:
    """Run a program to its end and return its output.

    `env` is added to the current environment. With `log_file` the output is also kept there.
    """
    arguments = [str(part) for part in command]
    log.info("$ %s", shlex.join(arguments))
    try:
        result = subprocess.run(
            arguments,
            cwd=cwd,
            env={**os.environ, **(env or {})},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as error:
        # these are bytes, even though the program's output is read as text
        output = (error.output or b"").decode("utf-8", errors="replace")
        raise CommandError(
            f"{arguments[0]} was stopped after {timeout:.0f} seconds\n{_tail(output)}"
        ) from error
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        log_file.write_text(result.stdout, encoding="utf-8")
    if result.returncode != 0:
        where = f" (full log: {log_file})" if log_file else ""
        raise CommandError(
            f"{arguments[0]} failed with exit code {result.returncode}{where}\n{_tail(result.stdout)}"
        )
    return result.stdout


def _tail(output: str) -> str:
    return "\n".join(output.splitlines()[-TAIL_LINES:])
