from __future__ import annotations

import threading
from time import sleep

from backend.scheduler.runner import ScreeningRunner


def test_skip_when_previous_task_running() -> None:
    runner = ScreeningRunner(retry_times=3, retry_interval_seconds=10)

    entered = threading.Event()
    release = threading.Event()

    def long_task() -> None:
        entered.set()
        release.wait(timeout=2)

    thread = threading.Thread(target=lambda: runner.run_with_retry(long_task), daemon=True)
    thread.start()
    entered.wait(timeout=1)

    skipped_result = runner.run_with_retry(lambda: None)
    assert skipped_result.executed is False
    assert skipped_result.status == "skipped"

    release.set()
    thread.join(timeout=1)


def test_retry_three_times_with_fixed_interval() -> None:
    runner = ScreeningRunner(retry_times=3, retry_interval_seconds=10)
    sleeps: list[float] = []

    def always_fail() -> None:
        raise RuntimeError("fetch failed")

    result = runner.run_with_retry(always_fail, sleep_fn=lambda seconds: sleeps.append(seconds))

    assert result.executed is True
    assert result.status == "failed"
    assert result.attempts == 3
    assert sleeps == [10, 10]


def test_succeed_on_second_attempt() -> None:
    runner = ScreeningRunner(retry_times=3, retry_interval_seconds=10)
    calls = {"count": 0}

    def flaky_task() -> None:
        calls["count"] += 1
        if calls["count"] == 1:
            raise RuntimeError("temporary error")

    result = runner.run_with_retry(flaky_task, sleep_fn=lambda _: None)

    assert result.status == "success"
    assert result.attempts == 2
