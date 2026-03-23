from __future__ import annotations

from datetime import date

from backend.screener.data_source import DailyBar
from backend.screener.indicators import calculate_multi_ma, is_bullish_alignment, moving_average


def test_moving_average_basic() -> None:
    values = [1, 2, 3, 4, 5]
    ma3 = moving_average(values, 3)
    assert ma3 == [None, None, 2.0, 3.0, 4.0]


def test_calculate_multi_ma_returns_windows() -> None:
    bars = [
        DailyBar(date(2026, 3, day), 0, 0, 0, float(day), 0)
        for day in range(1, 11)
    ]
    multi = calculate_multi_ma(bars, windows=(5, 10))

    assert set(multi.keys()) == {5, 10}
    assert multi[5][-1] == 8.0
    assert multi[10][-1] == 5.5


def test_is_bullish_alignment_true() -> None:
    ma_values = {
        5: [12.0],
        10: [11.0],
        20: [10.0],
        30: [9.0],
        60: [8.0],
        120: [7.0],
    }
    assert is_bullish_alignment(ma_values)


def test_is_bullish_alignment_false_on_missing_value() -> None:
    ma_values = {
        5: [12.0],
        10: [11.0],
        20: [None],
        30: [9.0],
        60: [8.0],
        120: [7.0],
    }
    assert is_bullish_alignment(ma_values) is False
