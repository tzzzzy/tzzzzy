from __future__ import annotations

import importlib
import os
from pathlib import Path

from fastapi.testclient import TestClient


def build_test_client(tmp_path: Path) -> TestClient:
    database_url = f"sqlite:///{(tmp_path / 'test_backtest_run_api.db').as_posix()}"
    os.environ["INVESTMENT_DATABASE_URL"] = database_url

    import backend.db as db_module
    import backend.models as models_module
    import backend.main as main_module
    import backend.backtest.service as backtest_service_module

    importlib.reload(db_module)
    importlib.reload(models_module)
    importlib.reload(backtest_service_module)
    importlib.reload(main_module)

    db_module.init_db()
    return TestClient(main_module.app)


def test_backtest_run_api_accepts_custom_parameters(tmp_path: Path) -> None:
    client = build_test_client(tmp_path)

    response = client.post(
        "/backtest/run",
        json={
            "name": "自定义参数回测",
            "start_date": "2024-03-01",
            "end_date": "2024-03-15",
            "initial_cash": 250000,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "自定义参数回测"
    assert payload["start_date"] == "2024-03-01"
    assert payload["end_date"] == "2024-03-15"
    assert payload["initial_cash"] == 250000.0
    assert payload["status"] == "success"


def test_backtest_run_api_rejects_invalid_date_range(tmp_path: Path) -> None:
    client = build_test_client(tmp_path)

    response = client.post(
        "/backtest/run",
        json={
            "name": "非法日期回测",
            "start_date": "2024-04-01",
            "end_date": "2024-03-01",
            "initial_cash": 100000,
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "start_date must be on or before end_date"


def test_backtest_report_api_returns_metrics(tmp_path: Path) -> None:
    client = build_test_client(tmp_path)

    run_response = client.post(
        "/backtest/run",
        json={
            "name": "报告指标回测",
            "start_date": "2024-03-01",
            "end_date": "2024-03-10",
            "initial_cash": 100000,
        },
    )
    assert run_response.status_code == 200
    task_id = run_response.json()["id"]

    report_response = client.get(f"/backtest/report/{task_id}")
    assert report_response.status_code == 200
    payload = report_response.json()
    assert payload["task_id"] == task_id
    assert "max_drawdown_pct" in payload
    assert "sharpe_ratio" in payload


def test_backtest_report_api_returns_404_for_missing_task(tmp_path: Path) -> None:
    client = build_test_client(tmp_path)

    response = client.get("/backtest/report/999999")
    assert response.status_code == 404
    assert response.json()["detail"] == "backtest task not found"


def test_backtest_compare_api_returns_metrics_and_curves(tmp_path: Path) -> None:
    client = build_test_client(tmp_path)

    run_a = client.post(
        "/backtest/run",
        json={
            "name": "对比任务A",
            "start_date": "2024-03-01",
            "end_date": "2024-03-05",
            "initial_cash": 100000,
        },
    )
    run_b = client.post(
        "/backtest/run",
        json={
            "name": "对比任务B",
            "start_date": "2024-03-03",
            "end_date": "2024-03-08",
            "initial_cash": 120000,
        },
    )
    assert run_a.status_code == 200
    assert run_b.status_code == 200

    task_a = run_a.json()["id"]
    task_b = run_b.json()["id"]
    compare_response = client.get(f"/backtest/compare?task_ids={task_a}&task_ids={task_b}")

    assert compare_response.status_code == 200
    payload = compare_response.json()
    assert len(payload["items"]) == 2
    assert len(payload["curves"]) == 2
    assert {item["task_id"] for item in payload["items"]} == {task_a, task_b}
    for series in payload["curves"]:
        assert series["task_id"] in {task_a, task_b}
        assert isinstance(series["points"], list)


def test_backtest_compare_api_requires_at_least_two_task_ids(tmp_path: Path) -> None:
    client = build_test_client(tmp_path)

    run_response = client.post(
        "/backtest/run",
        json={
            "name": "单任务",
            "start_date": "2024-03-01",
            "end_date": "2024-03-05",
            "initial_cash": 100000,
        },
    )
    task_id = run_response.json()["id"]

    compare_response = client.get(f"/backtest/compare?task_ids={task_id}")
    assert compare_response.status_code == 422
    assert compare_response.json()["detail"] == "at least 2 task_ids are required"


def test_backtest_compare_api_returns_404_for_missing_task(tmp_path: Path) -> None:
    client = build_test_client(tmp_path)

    run_response = client.post(
        "/backtest/run",
        json={
            "name": "存在任务",
            "start_date": "2024-03-01",
            "end_date": "2024-03-05",
            "initial_cash": 100000,
        },
    )
    task_id = run_response.json()["id"]

    compare_response = client.get(f"/backtest/compare?task_ids={task_id}&task_ids=999999")
    assert compare_response.status_code == 404
    assert compare_response.json()["detail"] == "backtest task not found: 999999"
