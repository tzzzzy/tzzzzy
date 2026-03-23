from __future__ import annotations

from datetime import date

import pandas as pd

from backend.screener import data_source
from backend.screener.data_source import AKShareDataSource, DataSourceUnavailableError


class FakeAK:
    @staticmethod
    def stock_zh_a_hist(symbol: str, period: str, start_date: str, end_date: str, adjust: str):
        assert symbol == "000001"
        assert period == "daily"
        assert start_date == "20260301"
        assert end_date == "20260320"
        assert adjust == ""
        return pd.DataFrame(
            [
                {"日期": "2026-03-19", "开盘": 10.0, "最高": 10.3, "最低": 9.9, "收盘": 10.2, "成交量": 12345},
                {"日期": "2026-03-20", "开盘": 10.2, "最高": 10.6, "最低": 10.1, "收盘": 10.5, "成交量": 23456},
            ]
        )


def test_fetch_daily_bars_success(monkeypatch) -> None:
    monkeypatch.setattr(data_source, "ak", FakeAK)
    source = AKShareDataSource()

    bars = source.fetch_daily_bars("000001", date(2026, 3, 1), date(2026, 3, 20))

    assert len(bars) == 2
    assert bars[0].trade_date.isoformat() == "2026-03-19"
    assert bars[1].close == 10.5


def test_fetch_daily_bars_raises_when_akshare_missing(monkeypatch) -> None:
    monkeypatch.setattr(data_source, "ak", None)
    source = AKShareDataSource()

    try:
        source.fetch_daily_bars("000001", date(2026, 3, 1), date(2026, 3, 20))
        assert False, "expected DataSourceUnavailableError"
    except DataSourceUnavailableError:
        assert True
