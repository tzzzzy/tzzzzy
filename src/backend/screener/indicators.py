from __future__ import annotations

from typing import Iterable

from .data_source import DailyBar


def moving_average(values: Iterable[float], window: int) -> list[float | None]:
    if window <= 0:
        raise ValueError("window must be positive")

    result: list[float | None] = []
    rolling_sum = 0.0
    queue: list[float] = []

    for value in values:
        numeric = float(value)
        queue.append(numeric)
        rolling_sum += numeric

        if len(queue) > window:
            rolling_sum -= queue.pop(0)

        if len(queue) < window:
            result.append(None)
        else:
            result.append(rolling_sum / window)

    return result


def calculate_multi_ma(bars: list[DailyBar], windows: tuple[int, ...] = (5, 10, 20, 30, 60, 120)) -> dict[int, list[float | None]]:
    closes = [bar.close for bar in bars]
    return {window: moving_average(closes, window) for window in windows}


def is_bullish_alignment(ma_values: dict[int, list[float | None]], index: int = -1) -> bool:
    ordered_windows = [5, 10, 20, 30, 60, 120]
    snapshot: list[float] = []

    for window in ordered_windows:
        series = ma_values.get(window)
        if not series:
            return False

        value = series[index]
        if value is None:
            return False
        snapshot.append(value)

    return all(snapshot[i] > snapshot[i + 1] for i in range(len(snapshot) - 1))
