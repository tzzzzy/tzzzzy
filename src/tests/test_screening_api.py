from __future__ import annotations

import importlib
import os
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient


def build_test_client(tmp_path: Path) -> TestClient:
    database_url = f"sqlite:///{(tmp_path / 'test_api.db').as_posix()}"
    os.environ["INVESTMENT_DATABASE_URL"] = database_url
    os.environ["INVESTMENT_DATA_SOURCE"] = "akshare"

    import backend.db as db_module
    import backend.models as models_module
    import backend.main as main_module
    import backend.screener.runtime as runtime_module
    import backend.screener.service as service_module

    importlib.reload(db_module)
    importlib.reload(models_module)
    importlib.reload(runtime_module)
    importlib.reload(service_module)
    importlib.reload(main_module)

    class FakeEngine:
        def screen_symbol(self, symbol: str, start_date: date, end_date: date):
            class Decision:
                def __init__(self, passed: bool, breakout_price: float | None):
                    self.passed = passed
                    self.breakout_price = breakout_price

            if symbol == "000001":
                return Decision(True, 10.5)
            return Decision(False, None)

    main_module.build_screener_engine = lambda _provider: FakeEngine()  # type: ignore[assignment]
    db_module.init_db()
    client = TestClient(main_module.app)
    return client


def test_run_screening_and_query_results(tmp_path: Path) -> None:
    client = build_test_client(tmp_path)

    run_response = client.post("/screenings/run", json={"symbols": ["000001", "600000"]})
    assert run_response.status_code == 200
    payload = run_response.json()
    assert payload["status"] == "success"
    assert payload["passed_count"] == 1
    assert payload["notification_results"]
    assert payload["notification_results"][0]["status"] in {"sent", "failed", "skipped"}

    list_response = client.get("/screenings/results?limit=10")
    assert list_response.status_code == 200
    items = list_response.json()["items"]
    assert len(items) == 1
    assert items[0]["symbol"] == "000001"
    assert items[0]["pattern_type"] == "ma_breakout"
