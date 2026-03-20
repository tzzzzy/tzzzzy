from __future__ import annotations

import importlib
import os
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.db import Base
from backend.trader.service import buy, ensure_default_account, sell


def test_backtest_summary_from_trades_in_memory() -> None:
    from backend.backtest.service import calculate_summary

    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=engine)
    local_session = sessionmaker(bind=engine, future=True)

    with local_session() as session:
        account = ensure_default_account(session, initial_cash=Decimal("100000.00"))
        buy(session, account.id, "000001", 100, Decimal("10.00"))
        sell(session, account.id, "000001", 50, Decimal("11.00"))

        summary = calculate_summary(session)
        assert summary.trade_count == 2
        assert summary.win_rate_pct == 100.0
        assert summary.total_return_pct > 0


def build_test_client(tmp_path: Path) -> TestClient:
    database_url = f"sqlite:///{(tmp_path / 'test_backtest_api.db').as_posix()}"
    os.environ["INVESTMENT_DATABASE_URL"] = database_url

    import backend.db as db_module
    import backend.models as models_module
    import backend.main as main_module
    import backend.backtest.service as backtest_service_module
    import backend.trader.service as trader_service_module

    importlib.reload(db_module)
    importlib.reload(models_module)
    importlib.reload(backtest_service_module)
    importlib.reload(trader_service_module)
    importlib.reload(main_module)

    db_module.init_db()
    return TestClient(main_module.app)


def test_backtest_summary_api(tmp_path: Path) -> None:
    client = build_test_client(tmp_path)

    client.post("/trading/buy", json={"symbol": "000001", "quantity": 100, "price": 10.0})
    client.post("/trading/sell", json={"symbol": "000001", "quantity": 50, "price": 11.0})

    response = client.get("/backtest/summary")
    assert response.status_code == 200
    payload = response.json()
    assert payload["trade_count"] == 2
    assert payload["win_rate_pct"] == 100.0
    assert payload["total_return_pct"] > 0
