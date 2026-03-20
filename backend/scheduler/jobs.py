from __future__ import annotations

from collections.abc import Callable

from apscheduler.schedulers.background import BackgroundScheduler

from .runner import ScreeningRunner


def build_scheduler(runner: ScreeningRunner, execute_once: Callable[[], None]) -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone="Asia/Shanghai")
    scheduler.add_job(
        lambda: runner.run_with_retry(execute_once),
        trigger="interval",
        minutes=5,
        id="auto_screening",
        replace_existing=True,
        max_instances=1,
    )
    return scheduler
