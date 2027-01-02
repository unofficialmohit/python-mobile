import pytest

from python_mobile import lifecycle
from python_mobile.lifecycle import notify, on_pause, on_resume


@pytest.fixture(autouse=True)
def no_functions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lifecycle, "_functions", {"pause": [], "resume": []})


def test_each_event_calls_its_functions_in_order() -> None:
    calls: list[str] = []
    on_pause(lambda: calls.append("save"))
    on_pause(lambda: calls.append("close"))
    on_resume(lambda: calls.append("open"))
    notify("pause")
    assert calls == ["save", "close"]
    notify("resume")
    notify("pause")
    assert calls == ["save", "close", "open", "save", "close"]


@pytest.mark.parametrize("error", [ValueError("on purpose"), SystemExit(1)])
def test_an_error_is_printed_and_stops_no_other_function(
    error: BaseException, capsys: pytest.CaptureFixture[str]
) -> None:
    calls: list[str] = []

    @on_resume
    def fail() -> None:
        raise error

    on_resume(lambda: calls.append("open"))
    notify("resume")
    assert calls == ["open"]
    assert "in fail" in capsys.readouterr().err


def test_a_function_is_added_only_once() -> None:
    calls: list[str] = []

    def check() -> None:
        calls.append("check")

    assert on_resume(check) is check
    on_resume(check)
    notify("resume")
    assert calls == ["check"]


def test_a_function_can_add_another_one() -> None:
    calls: list[str] = []
    on_resume(lambda: on_resume(lambda: calls.append("added")))
    notify("resume")
    assert calls == []
