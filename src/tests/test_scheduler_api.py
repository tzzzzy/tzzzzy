from __future__ import annotations

import importlib
import os
from pathlib import Path

from fastapi.testclient import TestClient


def build_test_client(tmp_path: Path):
    database_url = f"sqlite:///{(tmp_path / 'test_scheduler_api.db').as_posix()}"
    os.environ["INVESTMENT_DATABASE_URL"] = database_url
    os.environ["INVESTMENT_DATA_SOURCE"] = "akshare"

    import backend.db as db_module
    import backend.main as main_module
    import backend.models as models_module
    import backend.screener.runtime as runtime_module
    import backend.screener.service as screener_service_module

    importlib.reload(db_module)
    importlib.reload(models_module)
    importlib.reload(runtime_module)
    importlib.reload(screener_service_module)
    importlib.reload(main_module)

    db_module.init_db()
    return TestClient(main_module.app), main_module


def test_scheduler_start_stop_status(tmp_path: Path) -> None:
    client, main_module = build_test_client(tmp_path)

    status0 = client.get('/scheduler/status')
    assert status0.status_code == 200

    start = client.post('/scheduler/start')
    assert start.status_code == 200
    assert start.json()['running'] is True

    stop = client.post('/scheduler/stop')
    assert stop.status_code == 200
    assert stop.json()['running'] is False

    if main_module.scheduler.running:
        main_module.scheduler.shutdown(wait=False)
