from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

try:
    import akshare as ak
except Exception:  # noqa: BLE001
    ak = None


@dataclass
class DailyBar:
    trade_date: date
    open: float
    high: float
    low: float
    close: float
    volume: float


class DataSourceUnavailableError(RuntimeError):
    pass


class AKShareDataSource:
    def fetch_daily_bars(self, symbol: str, start_date: date, end_date: date) -> list[DailyBar]:
        if ak is None:
            raise DataSourceUnavailableError("akshare is not installed")

        frame = ak.stock_zh_a_hist(
            symbol=symbol,
            period="daily",
            start_date=start_date.strftime("%Y%m%d"),
            end_date=end_date.strftime("%Y%m%d"),
            adjust="",
        )
        if frame is None or frame.empty:
            return []

        bars: list[DailyBar] = []
        for row in frame.to_dict(orient="records"):
            bars.append(
                DailyBar(
                    trade_date=_parse_trade_date(row.get("日期")),
                    open=float(row.get("开盘", 0.0)),
                    high=float(row.get("最高", 0.0)),
                    low=float(row.get("最低", 0.0)),
                    close=float(row.get("收盘", 0.0)),
                    volume=float(row.get("成交量", 0.0)),
                )
            )
        return bars


def _parse_trade_date(value: Any) -> date:
    if hasattr(value, "date"):
        return value.date()
    return date.fromisoformat(str(value))
