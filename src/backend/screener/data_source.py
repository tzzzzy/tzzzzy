from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any
import os

try:
    import akshare as ak
except Exception:  # noqa: BLE001
    ak = None

try:
    import tushare as ts
except Exception:  # noqa: BLE001
    ts = None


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


class TushareDataSource:
    def __init__(self, token: str | None = None) -> None:
        self.token = token or os.getenv("INVESTMENT_TUSHARE_TOKEN") or os.getenv("TUSHARE_TOKEN")

    def fetch_daily_bars(self, symbol: str, start_date: date, end_date: date) -> list[DailyBar]:
        if ts is None:
            raise DataSourceUnavailableError("tushare is not installed")
        if not self.token:
            raise DataSourceUnavailableError("tushare token is not configured")

        pro = ts.pro_api(self.token)
        frame = pro.daily(
            ts_code=_to_tushare_ts_code(symbol),
            start_date=start_date.strftime("%Y%m%d"),
            end_date=end_date.strftime("%Y%m%d"),
        )
        if frame is None or frame.empty:
            return []

        frame = frame.sort_values(by="trade_date")
        bars: list[DailyBar] = []
        for row in frame.to_dict(orient="records"):
            bars.append(
                DailyBar(
                    trade_date=_parse_yyyymmdd(str(row.get("trade_date", ""))),
                    open=float(row.get("open", 0.0)),
                    high=float(row.get("high", 0.0)),
                    low=float(row.get("low", 0.0)),
                    close=float(row.get("close", 0.0)),
                    volume=float(row.get("vol", 0.0)),
                )
            )
        return bars


def _parse_trade_date(value: Any) -> date:
    if hasattr(value, "date"):
        return value.date()
    return date.fromisoformat(str(value))


def _parse_yyyymmdd(value: str) -> date:
    if len(value) == 8 and value.isdigit():
        return date(int(value[0:4]), int(value[4:6]), int(value[6:8]))
    return date.fromisoformat(value)


def _to_tushare_ts_code(symbol: str) -> str:
    if symbol.endswith(".SH") or symbol.endswith(".SZ"):
        return symbol
    suffix = "SH" if symbol.startswith("6") else "SZ"
    return f"{symbol}.{suffix}"
