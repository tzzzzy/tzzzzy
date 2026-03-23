from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from time import sleep
from typing import Callable


class DataFetchError(RuntimeError):
    pass


@dataclass
class RunResult:
    executed: bool
    status: str
    attempts: int
    message: str | None = None


class ScreeningRunner:
    def __init__(self, retry_times: int = 3, retry_interval_seconds: int = 10) -> None:
        self.retry_times = retry_times
        self.retry_interval_seconds = retry_interval_seconds
        self._run_lock = Lock()

    def run_with_retry(
        self,
        fetch_and_analyze: Callable[[], None],
        sleep_fn: Callable[[float], None] = sleep,
    ) -> RunResult:
        if not self._run_lock.acquire(blocking=False):
            return RunResult(executed=False, status="skipped", attempts=0, message="previous task still running")

        try:
            last_error: Exception | None = None
            for attempt in range(1, self.retry_times + 1):
                try:
                    fetch_and_analyze()
                    return RunResult(executed=True, status="success", attempts=attempt)
                except Exception as error:  # noqa: BLE001
                    last_error = error
                    if attempt < self.retry_times:
                        sleep_fn(self.retry_interval_seconds)

            return RunResult(
                executed=True,
                status="failed",
                attempts=self.retry_times,
                message=str(last_error) if last_error else "unknown error",
            )
        finally:
            self._run_lock.release()
