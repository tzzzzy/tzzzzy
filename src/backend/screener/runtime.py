from __future__ import annotations

import os

from .data_source import AKShareDataSource, TushareDataSource
from .engine import ScreenerEngine

SUPPORTED_DATA_SOURCES = ["akshare", "tushare"]
_runtime_data_source_provider = os.getenv("INVESTMENT_DATA_SOURCE", "akshare").strip().lower()


def validate_data_source_provider(provider: str) -> str:
    normalized = provider.strip().lower()
    if normalized not in SUPPORTED_DATA_SOURCES:
        raise ValueError("provider must be one of: akshare, tushare")
    return normalized


def get_runtime_data_source_provider() -> str:
    return validate_data_source_provider(_runtime_data_source_provider)


def set_runtime_data_source_provider(provider: str) -> str:
    global _runtime_data_source_provider
    _runtime_data_source_provider = validate_data_source_provider(provider)
    return _runtime_data_source_provider


def build_screener_engine(provider: str) -> ScreenerEngine:
    normalized = validate_data_source_provider(provider)
    data_source = AKShareDataSource() if normalized == "akshare" else TushareDataSource()
    try:
        return ScreenerEngine(data_source=data_source)
    except TypeError:
        return ScreenerEngine()
