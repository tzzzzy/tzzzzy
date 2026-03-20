from __future__ import annotations

from datetime import date, timedelta

from backend.screener.data_source import DailyBar
from backend.screener.engine import ScreenerEngine


class FakeDataSource:
    def __init__(self, bars: list[DailyBar]) -> None:
        self._bars = bars

    def fetch_daily_bars(self, symbol: str, start_date: date, end_date: date) -> list[DailyBar]:
        return self._bars


def build_bars_for_pass() -> list[DailyBar]:
    bars: list[DailyBar] = []
    base = date(2026, 1, 1)
    for index in range(130):
        close = 10 + index * 0.1
        high = close + 0.05
        bars.append(
            DailyBar(
                trade_date=base + timedelta(days=index),
                open=close - 0.1,
                high=high,
                low=close - 0.2,
                close=close,
                volume=1000 + index,
            )
        )
    bars[-1] = DailyBar(
        trade_date=bars[-1].trade_date,
        open=bars[-1].open,
        high=bars[-1].high,
        low=bars[-1].low,
        close=max(bar.high for bar in bars[:-1]) + 0.1,
        volume=bars[-1].volume,
    )
    return bars


def test_screen_symbol_passes_when_bullish_and_breakout() -> None:
    bars = build_bars_for_pass()
    engine = ScreenerEngine(data_source=FakeDataSource(bars))

    decision = engine.screen_symbol("000001", date(2025, 1, 1), date(2026, 3, 20))

    assert decision.passed is True
    assert decision.reason == "matched"


def test_screen_symbol_fails_when_no_breakout() -> None:
    bars = build_bars_for_pass()
    last = bars[-1]
    bars[-1] = DailyBar(
        trade_date=last.trade_date,
        open=last.open,
        high=last.high,
        low=last.low,
        close=last.close - 0.5,
        volume=last.volume,
    )
    engine = ScreenerEngine(data_source=FakeDataSource(bars))

    decision = engine.screen_symbol("000001", date(2025, 1, 1), date(2026, 3, 20))

    assert decision.passed is False
    assert decision.reason == "no breakout"


def test_screen_symbol_fails_when_not_enough_data() -> None:
    bars = build_bars_for_pass()[:50]
    engine = ScreenerEngine(data_source=FakeDataSource(bars))

    decision = engine.screen_symbol("000001", date(2025, 1, 1), date(2026, 3, 20))

    assert decision.passed is False
    assert decision.reason == "insufficient bars"
