from __future__ import annotations

import importlib
import os
from pathlib import Path

from fastapi.testclient import TestClient


def build_test_client(tmp_path: Path) -> TestClient:
    database_url = f"sqlite:///{(tmp_path / 'test_trading_api.db').as_posix()}"
    os.environ["INVESTMENT_DATABASE_URL"] = database_url

    import backend.db as db_module
    import backend.models as models_module
    import backend.main as main_module
    import backend.trader.service as trader_service_module

    importlib.reload(db_module)
    importlib.reload(models_module)
    importlib.reload(trader_service_module)
    importlib.reload(main_module)

    db_module.init_db()
    return TestClient(main_module.app)


def test_trading_buy_sell_and_positions(tmp_path: Path) -> None:
    client = build_test_client(tmp_path)

    account_response = client.get("/trading/account")
    assert account_response.status_code == 200
    account = account_response.json()
    assert account["available_cash"] == 100000.0

    buy_response = client.post("/trading/buy", json={"symbol": "000001", "quantity": 100, "price": 10.0})
    assert buy_response.status_code == 200
    buy_payload = buy_response.json()
    assert buy_payload["success"] is True
    assert buy_payload["available_cash"] == 99000.0

    positions_response = client.get("/trading/positions")
    assert positions_response.status_code == 200
    positions = positions_response.json()["items"]
    assert len(positions) == 1
    assert positions[0]["symbol"] == "000001"
    assert positions[0]["quantity"] == 100

    sell_response = client.post("/trading/sell", json={"symbol": "000001", "quantity": 40, "price": 11.0})
    assert sell_response.status_code == 200
    sell_payload = sell_response.json()
    assert sell_payload["success"] is True
    assert sell_payload["available_cash"] == 99440.0


def test_trading_sell_fails_when_position_not_enough(tmp_path: Path) -> None:
    client = build_test_client(tmp_path)

    sell_response = client.post("/trading/sell", json={"symbol": "000001", "quantity": 10, "price": 10.0})
    assert sell_response.status_code == 200
    payload = sell_response.json()
    assert payload["success"] is False
    assert payload["message"] == "insufficient position"
