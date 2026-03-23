from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import ScreeningResult, ScreeningTask, Stock, TaskStatus
from .engine import ScreenerEngine


def run_manual_screening(
    session: Session,
    symbols: list[str],
    engine: ScreenerEngine,
    data_source: str = "akshare",
) -> ScreeningTask:
    started_at = datetime.now(timezone.utc)
    task = ScreeningTask(
        trigger_type="manual",
        started_at=started_at,
        status=TaskStatus.RUNNING.value,
        data_source=data_source,
    )
    session.add(task)
    session.flush()

    today = date.today()
    start_date = today - timedelta(days=365 * 2)
    passed_count = 0

    try:
        for symbol in symbols:
            decision = engine.screen_symbol(symbol=symbol, start_date=start_date, end_date=today)
            stock = _get_or_create_stock(session=session, symbol=symbol)

            if decision.passed and decision.breakout_price is not None:
                result = ScreeningResult(
                    task_id=task.id,
                    stock_id=stock.id,
                    signal_date=today,
                    triggered_at=datetime.now(timezone.utc),
                    pattern_type="ma_breakout",
                    buy_price=Decimal(str(decision.breakout_price)),
                    stop_loss_price=Decimal(str(round(decision.breakout_price * 0.95, 3))),
                )
                session.add(result)
                passed_count += 1

        task.status = TaskStatus.SUCCESS.value
        task.ended_at = datetime.now(timezone.utc)
        task.duration_ms = int((task.ended_at - started_at).total_seconds() * 1000)
        task.error_message = None
        session.commit()
    except Exception as error:  # noqa: BLE001
        task.status = TaskStatus.FAILED.value
        task.ended_at = datetime.now(timezone.utc)
        task.duration_ms = int((task.ended_at - started_at).total_seconds() * 1000)
        task.error_message = str(error)
        session.commit()
        raise

    session.refresh(task)
    task.passed_count = passed_count  # dynamic attribute for API response convenience
    return task


def list_recent_results(session: Session, limit: int = 20) -> list[dict]:
    statement = (
        select(ScreeningResult, Stock)
        .join(Stock, ScreeningResult.stock_id == Stock.id)
        .order_by(ScreeningResult.triggered_at.desc())
        .limit(limit)
    )

    rows = session.execute(statement).all()
    payload: list[dict] = []
    for result, stock in rows:
        payload.append(
            {
                "id": result.id,
                "symbol": stock.code,
                "name": stock.name,
                "pattern_type": result.pattern_type,
                "buy_price": float(result.buy_price),
                "stop_loss_price": float(result.stop_loss_price),
                "signal_date": result.signal_date.isoformat(),
                "triggered_at": result.triggered_at.isoformat(),
            }
        )
    return payload


def _get_or_create_stock(session: Session, symbol: str) -> Stock:
    stock = session.execute(select(Stock).where(Stock.code == symbol)).scalar_one_or_none()
    if stock is not None:
        return stock

    market = "SH" if symbol.startswith("6") else "SZ"
    stock = Stock(
        code=symbol,
        name=symbol,
        market=market,
        industry_sector="unknown",
        halt_status="normal",
    )
    session.add(stock)
    session.flush()
    return stock
