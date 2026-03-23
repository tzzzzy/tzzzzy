from __future__ import annotations

from backend.scheduler import auto_task


class DummySession:
    pass


def test_auto_screening_uses_runtime_data_source(monkeypatch) -> None:
    captured: dict[str, str] = {}

    def fake_build_engine(provider: str):
        captured["engine_provider"] = provider
        return object()

    def fake_run_manual_screening(session, symbols, engine, data_source: str):
        captured["data_source"] = data_source
        captured["symbols"] = ",".join(symbols)
        captured["session_type"] = type(session).__name__

    monkeypatch.setattr(auto_task, "get_runtime_data_source_provider", lambda: "tushare")
    monkeypatch.setattr(auto_task, "build_screener_engine", fake_build_engine)
    monkeypatch.setattr(auto_task, "run_manual_screening", fake_run_manual_screening)

    auto_task._run_once(session=DummySession(), symbols=["000001", "600000"])  # noqa: SLF001

    assert captured["engine_provider"] == "tushare"
    assert captured["data_source"] == "tushare"
    assert captured["symbols"] == "000001,600000"
