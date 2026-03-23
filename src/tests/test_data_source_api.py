from __future__ import annotations

import importlib
import os
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker


def build_test_client(tmp_path: Path) -> TestClient:
    database_url = f"sqlite:///{(tmp_path / 'test_data_source_api.db').as_posix()}"
    os.environ["INVESTMENT_DATABASE_URL"] = database_url
    os.environ["INVESTMENT_DATA_SOURCE"] = "akshare"

    import backend.db as db_module
    import backend.models as models_module
    import backend.main as main_module
    import backend.screener.service as service_module

    importlib.reload(db_module)
    importlib.reload(models_module)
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
    return TestClient(main_module.app)


def test_get_data_source_config_default(tmp_path: Path) -> None:
    client = build_test_client(tmp_path)

    response = client.get("/settings/data-source")
    assert response.status_code == 200
    payload = response.json()
    assert payload["provider"] == "akshare"
    assert payload["supported"] == ["akshare", "tushare"]


def test_set_data_source_config(tmp_path: Path) -> None:
    client = build_test_client(tmp_path)

    response = client.post("/settings/data-source", json={"provider": "tushare"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["provider"] == "tushare"

    confirm = client.get("/settings/data-source")
    assert confirm.status_code == 200
    assert confirm.json()["provider"] == "tushare"


def test_set_data_source_config_invalid_provider(tmp_path: Path) -> None:
    client = build_test_client(tmp_path)

    response = client.post("/settings/data-source", json={"provider": "foo"})
    assert response.status_code == 422
    assert response.json()["detail"] == "provider must be one of: akshare, tushare"


def test_run_screening_records_selected_data_source(tmp_path: Path) -> None:
    client = build_test_client(tmp_path)

    set_response = client.post("/settings/data-source", json={"provider": "tushare"})
    assert set_response.status_code == 200

    run_response = client.post("/screenings/run", json={"symbols": ["000001"]})
    assert run_response.status_code == 200

    database_url = f"sqlite:///{(tmp_path / 'test_data_source_api.db').as_posix()}"
    engine = create_engine(database_url, future=True)
    local_session = sessionmaker(bind=engine, future=True)

    import backend.models as models_module

    with local_session() as session:
        task = session.execute(select(models_module.ScreeningTask).order_by(models_module.ScreeningTask.id.desc())).scalar_one()
        assert task.data_source == "tushare"
