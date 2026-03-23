from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .data_source import AKShareDataSource, DailyBar
from .indicators import calculate_multi_ma, is_bullish_alignment


@dataclass
class ScreeningDecision:
    symbol: str
    passed: bool
    reason: str
    breakout_price: float | None = None


class ScreenerEngine:
    def __init__(self, data_source: AKShareDataSource | None = None) -> None:
        self.data_source = data_source or AKShareDataSource()

    def screen_symbol(self, symbol: str, start_date: date, end_date: date) -> ScreeningDecision:
        bars = self.data_source.fetch_daily_bars(symbol, start_date, end_date)
        if len(bars) < 120:
            return ScreeningDecision(symbol=symbol, passed=False, reason="insufficient bars")

        ma_values = calculate_multi_ma(bars)
        if not is_bullish_alignment(ma_values):
            return ScreeningDecision(symbol=symbol, passed=False, reason="ma not bullish")

        if not _is_breakout_latest(bars):
            return ScreeningDecision(symbol=symbol, passed=False, reason="no breakout")

        return ScreeningDecision(
            symbol=symbol,
            passed=True,
            reason="matched",
            breakout_price=bars[-1].close,
        )


def _is_breakout_latest(bars: list[DailyBar]) -> bool:
    latest_close = bars[-1].close
    history_high = max(bar.high for bar in bars[:-1])
    return latest_close > history_high
