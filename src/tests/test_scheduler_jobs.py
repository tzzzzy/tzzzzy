from __future__ import annotations

from backend.scheduler.jobs import build_scheduler


class FakeRunner:
    def __init__(self) -> None:
        self.called = False
        self.callback_called = False

    def run_with_retry(self, callback):
        self.called = True
        callback()
        self.callback_called = True


def test_scheduler_registers_five_minute_job() -> None:
    runner = FakeRunner()
    touched = {"value": False}

    def callback() -> None:
        touched["value"] = True

    scheduler = build_scheduler(runner, callback)
    job = scheduler.get_job("auto_screening")

    assert job is not None
    assert job.max_instances == 1
    assert str(job.trigger).startswith("interval")

    job.func()
    assert runner.called is True
    assert runner.callback_called is True
    assert touched["value"] is True
