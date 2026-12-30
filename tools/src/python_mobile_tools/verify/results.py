"""Reads the results that the example apps write to their log, in the same format on iOS and Android."""

import json
from dataclasses import dataclass

RESULT_PREFIX = "DEVICE_TEST "
FINISHED = "DEVICE_TESTS_FINISHED"


@dataclass(frozen=True)
class Outcome:
    """The result of one device test."""

    name: str
    ok: bool
    detail: str


def parse(output: str) -> list[Outcome]:
    """Find the results in what an app wrote. One that stopped before the end is an error."""
    lines = output.splitlines()
    if FINISHED not in lines:
        raise RuntimeError(
            f"The app did not finish its device tests. Its output:\n{output[-3000:]}"
        )
    return [
        Outcome(**json.loads(line.removeprefix(RESULT_PREFIX)))
        for line in lines
        if line.startswith(RESULT_PREFIX)
    ]
