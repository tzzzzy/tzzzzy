from __future__ import annotations

from sqlalchemy.orm import Session

from ..db import SessionLocal
from ..screener.runtime import build_screener_engine, get_runtime_data_source_provider
from ..screener.service import run_manual_screening

DEFAULT_SYMBOLS = ["000001", "600000", "000333"]


def execute_auto_screening(symbols: list[str] | None = None) -> None:
    task_symbols = symbols or DEFAULT_SYMBOLS
    with SessionLocal() as session:
        _run_once(session=session, symbols=task_symbols)


def _run_once(session: Session, symbols: list[str]) -> None:
    provider = get_runtime_data_source_provider()
    run_manual_screening(
        session=session,
        symbols=symbols,
        engine=build_screener_engine(provider),
        data_source=provider,
    )
