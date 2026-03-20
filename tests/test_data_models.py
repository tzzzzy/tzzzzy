from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from backend.db import Base
from backend.models import ScreeningResult, ScreeningTask, Stock, TaskStatus


def build_memory_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=engine)
    local_session = sessionmaker(bind=engine, future=True)
    return local_session()


def test_stock_required_fields_include_halt_status() -> None:
    with build_memory_session() as session:
        stock = Stock(
            code="000001",
            name="平安银行",
            market="SZ",
            industry_sector="银行",
            halt_status="normal",
        )
        session.add(stock)
        session.commit()

        saved = session.execute(select(Stock).where(Stock.code == "000001")).scalar_one()
        assert saved.halt_status == "normal"


def test_screening_task_has_full_log_fields() -> None:
    with build_memory_session() as session:
        task = ScreeningTask(
            trigger_type="auto",
            started_at=datetime.now(timezone.utc),
            ended_at=datetime.now(timezone.utc),
            status=TaskStatus.SUCCESS.value,
            duration_ms=4231,
            data_source="akshare",
            error_message=None,
        )
        session.add(task)
        session.commit()

        saved = session.execute(select(ScreeningTask)).scalar_one()
        assert saved.trigger_type == "auto"
        assert saved.duration_ms == 4231
        assert saved.data_source == "akshare"


def test_keep_multiple_hits_same_day() -> None:
    with build_memory_session() as session:
        stock = Stock(
            code="600000",
            name="浦发银行",
            market="SH",
            industry_sector="银行",
            halt_status="normal",
        )
        task = ScreeningTask(status=TaskStatus.SUCCESS.value)
        session.add_all([stock, task])
        session.flush()

        first_hit = ScreeningResult(
            task_id=task.id,
            stock_id=stock.id,
            signal_date=date(2026, 3, 20),
            triggered_at=datetime(2026, 3, 20, 10, 5, 0),
            pattern_type="rectangle",
            buy_price=Decimal("10.123"),
            stop_loss_price=Decimal("9.876"),
        )
        second_hit = ScreeningResult(
            task_id=task.id,
            stock_id=stock.id,
            signal_date=date(2026, 3, 20),
            triggered_at=datetime(2026, 3, 20, 14, 35, 0),
            pattern_type="triangle",
            buy_price=Decimal("10.456"),
            stop_loss_price=Decimal("9.900"),
        )
        session.add_all([first_hit, second_hit])
        session.commit()

        rows = session.execute(select(ScreeningResult).where(ScreeningResult.stock_id == stock.id)).scalars().all()
        assert len(rows) == 2
        assert {row.pattern_type for row in rows} == {"rectangle", "triangle"}
