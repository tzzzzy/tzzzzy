from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import math
import statistics

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import BacktestSnapshot, BacktestTask, PaperAccount, PaperPosition, PaperTrade, TaskStatus


@dataclass
class BacktestSummary:
    initial_cash: Decimal
    available_cash: Decimal
    total_return_pct: float
    trade_count: int
    win_rate_pct: float


@dataclass
class BacktestHistoryItem:
    id: int
    name: str
    start_date: date
    end_date: date
    initial_cash: Decimal
    final_equity: Decimal | None
    total_return_pct: float
    trade_count: int
    win_rate_pct: float
    status: str
    created_at: datetime


@dataclass
class BacktestReport:
    task_id: int
    total_return_pct: float
    trade_count: int
    win_rate_pct: float
    max_drawdown_pct: float
    sharpe_ratio: float


@dataclass
class BacktestCompareItem:
    task_id: int
    name: str
    total_return_pct: float
    trade_count: int
    win_rate_pct: float
    max_drawdown_pct: float
    sharpe_ratio: float


@dataclass
class BacktestCompareResult:
    items: list[BacktestCompareItem]
    curves: dict[int, list[tuple[date, float]]]


def calculate_summary(session: Session) -> BacktestSummary:
    account = session.execute(select(PaperAccount).limit(1)).scalar_one_or_none()
    if account is None:
        account = PaperAccount(name="default", initial_cash=Decimal("100000.00"), available_cash=Decimal("100000.00"))
        session.add(account)
        session.commit()
        session.refresh(account)

    trades = session.execute(
        select(PaperTrade).where(PaperTrade.account_id == account.id).order_by(PaperTrade.executed_at.asc())
    ).scalars().all()

    wins = _count_winning_rounds(trades)
    rounds = _count_rounds(trades)

    positions = session.execute(select(PaperPosition).where(PaperPosition.account_id == account.id)).scalars().all()
    position_value = sum((row.avg_cost * Decimal(row.quantity) for row in positions), Decimal("0"))
    equity = account.available_cash + position_value

    total_return_pct = 0.0
    if account.initial_cash > 0:
        total_return_pct = float((equity - account.initial_cash) / account.initial_cash * Decimal("100"))

    win_rate_pct = 0.0
    if rounds > 0:
        win_rate_pct = wins / rounds * 100

    return BacktestSummary(
        initial_cash=account.initial_cash,
        available_cash=account.available_cash,
        total_return_pct=round(total_return_pct, 3),
        trade_count=len(trades),
        win_rate_pct=round(win_rate_pct, 2),
    )


def run_backtest(
    session: Session,
    name: str,
    start_date: date,
    end_date: date,
    initial_cash: Decimal,
) -> BacktestTask:
    """Run a backtest and record the task with daily snapshots."""
    if start_date > end_date:
        raise ValueError("start_date must be on or before end_date")

    task = BacktestTask(
        name=name,
        start_date=start_date,
        end_date=end_date,
        initial_cash=initial_cash,
        status=TaskStatus.RUNNING.value,
        started_at=datetime.now(timezone.utc),
    )
    session.add(task)
    session.commit()
    session.refresh(task)

    try:
        # Simulate backtest by creating daily snapshots across the backtest period
        trades = session.execute(
            select(PaperTrade).where(
                (PaperTrade.executed_at >= datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc))
                & (PaperTrade.executed_at <= datetime.combine(end_date, datetime.max.time(), tzinfo=timezone.utc))
            ).order_by(PaperTrade.executed_at.asc())
        ).scalars().all()

        # Group trades by date
        trades_by_date: dict[date, list[PaperTrade]] = {}
        for trade in trades:
            trade_date = trade.executed_at.date()
            if trade_date not in trades_by_date:
                trades_by_date[trade_date] = []
            trades_by_date[trade_date].append(trade)

        # Create snapshots for each date
        current_date = start_date
        avg_cost: dict[str, Decimal] = {}
        position_qty: dict[str, int] = {}
        available_cash = initial_cash
        total_equity = initial_cash
        return_pct = 0.0

        while current_date <= end_date:
            # Process trades for this date
            if current_date in trades_by_date:
                for trade in trades_by_date[current_date]:
                    symbol = trade.symbol
                    avg_cost.setdefault(symbol, Decimal("0"))
                    position_qty.setdefault(symbol, 0)

                    if trade.side == "buy":
                        old_qty = position_qty[symbol]
                        new_qty = old_qty + trade.quantity
                        if new_qty > 0:
                            avg_cost[symbol] = (
                                avg_cost[symbol] * Decimal(old_qty) + trade.price * Decimal(trade.quantity)
                            ) / Decimal(new_qty)
                        position_qty[symbol] = new_qty
                        available_cash -= trade.price * Decimal(trade.quantity)
                    elif trade.side == "sell":
                        position_qty[symbol] = max(0, position_qty[symbol] - trade.quantity)
                        available_cash += trade.price * Decimal(trade.quantity)

            # Calculate position value
            position_value = sum(
                (avg_cost.get(symbol, Decimal("0")) * Decimal(position_qty[symbol]) for symbol in position_qty),
                Decimal("0"),
            )
            total_equity = available_cash + position_value

            # Calculate return percentage
            return_pct = 0.0
            if initial_cash > 0:
                return_pct = float((total_equity - initial_cash) / initial_cash * Decimal("100"))

            # Create snapshot
            snapshot = BacktestSnapshot(
                task_id=task.id,
                snapshot_date=current_date,
                available_cash=available_cash,
                position_value=position_value,
                total_equity=total_equity,
                return_pct=round(return_pct, 3),
            )
            session.add(snapshot)

            # Move to next date
            current_date = current_date + timedelta(days=1)

        session.commit()

        # Calculate final summary
        wins = _count_winning_rounds(trades)
        rounds = _count_rounds(trades)
        win_rate_pct = wins / rounds * 100 if rounds > 0 else 0.0

        # Update task with results
        task.status = TaskStatus.SUCCESS.value
        task.ended_at = datetime.now(timezone.utc)
        task.final_equity = total_equity
        task.total_return_pct = round(return_pct, 3)
        task.trade_count = len(trades)
        task.win_rate_pct = round(win_rate_pct, 2)
        session.commit()
        session.refresh(task)

        return task
    except Exception as e:
        task.status = TaskStatus.FAILED.value
        task.error_message = str(e)
        task.ended_at = datetime.now(timezone.utc)
        session.commit()
        session.refresh(task)
        raise


def get_backtest_history(session: Session, limit: int = 20) -> list[BacktestHistoryItem]:
    """Retrieve recent backtest tasks."""
    tasks = session.execute(
        select(BacktestTask).order_by(BacktestTask.created_at.desc()).limit(limit)
    ).scalars().all()

    return [
        BacktestHistoryItem(
            id=task.id,
            name=task.name,
            start_date=task.start_date,
            end_date=task.end_date,
            initial_cash=task.initial_cash,
            final_equity=task.final_equity,
            total_return_pct=task.total_return_pct,
            trade_count=task.trade_count,
            win_rate_pct=task.win_rate_pct,
            status=task.status,
            created_at=task.created_at,
        )
        for task in tasks
    ]


def get_backtest_equity_curve(session: Session, task_id: int) -> list[tuple[date, float]]:
    """Retrieve equity curve data for a backtest task."""
    snapshots = session.execute(
        select(BacktestSnapshot)
        .where(BacktestSnapshot.task_id == task_id)
        .order_by(BacktestSnapshot.snapshot_date.asc())
    ).scalars().all()

    return [(snapshot.snapshot_date, snapshot.return_pct) for snapshot in snapshots]


def get_backtest_report(session: Session, task_id: int) -> BacktestReport | None:
    """Calculate backtest report metrics including max drawdown and sharpe ratio."""
    task = session.execute(select(BacktestTask).where(BacktestTask.id == task_id)).scalar_one_or_none()
    if task is None:
        return None

    snapshots = session.execute(
        select(BacktestSnapshot)
        .where(BacktestSnapshot.task_id == task_id)
        .order_by(BacktestSnapshot.snapshot_date.asc())
    ).scalars().all()

    if not snapshots:
        return BacktestReport(
            task_id=task.id,
            total_return_pct=task.total_return_pct,
            trade_count=task.trade_count,
            win_rate_pct=task.win_rate_pct,
            max_drawdown_pct=0.0,
            sharpe_ratio=0.0,
        )

    equities = [float(snapshot.total_equity) for snapshot in snapshots]

    peak = equities[0]
    max_drawdown_pct = 0.0
    for equity in equities:
        peak = max(peak, equity)
        if peak > 0:
            drawdown_pct = (peak - equity) / peak * 100
            max_drawdown_pct = max(max_drawdown_pct, drawdown_pct)

    daily_returns: list[float] = []
    for idx in range(1, len(equities)):
        prev_equity = equities[idx - 1]
        current_equity = equities[idx]
        if prev_equity > 0:
            daily_returns.append((current_equity - prev_equity) / prev_equity)

    sharpe_ratio = 0.0
    if len(daily_returns) >= 2:
        mean_return = statistics.fmean(daily_returns)
        std_return = statistics.pstdev(daily_returns)
        if std_return > 0:
            sharpe_ratio = mean_return / std_return * math.sqrt(252)

    return BacktestReport(
        task_id=task.id,
        total_return_pct=task.total_return_pct,
        trade_count=task.trade_count,
        win_rate_pct=task.win_rate_pct,
        max_drawdown_pct=round(max_drawdown_pct, 3),
        sharpe_ratio=round(sharpe_ratio, 3),
    )


def get_backtest_compare(session: Session, task_ids: list[int]) -> BacktestCompareResult:
    """Build comparable report metrics and curve data for multiple backtest tasks."""
    unique_task_ids = list(dict.fromkeys(task_ids))
    if len(unique_task_ids) < 2:
        raise ValueError("at least 2 task_ids are required")

    tasks = session.execute(
        select(BacktestTask).where(BacktestTask.id.in_(unique_task_ids))
    ).scalars().all()
    task_map = {task.id: task for task in tasks}

    missing_ids = [task_id for task_id in unique_task_ids if task_id not in task_map]
    if missing_ids:
        raise LookupError(f"backtest task not found: {missing_ids[0]}")

    items: list[BacktestCompareItem] = []
    curves: dict[int, list[tuple[date, float]]] = {}
    for task_id in unique_task_ids:
        task = task_map[task_id]
        report = get_backtest_report(session=session, task_id=task_id)
        if report is None:
            raise LookupError(f"backtest task not found: {task_id}")
        items.append(
            BacktestCompareItem(
                task_id=task.id,
                name=task.name,
                total_return_pct=report.total_return_pct,
                trade_count=report.trade_count,
                win_rate_pct=report.win_rate_pct,
                max_drawdown_pct=report.max_drawdown_pct,
                sharpe_ratio=report.sharpe_ratio,
            )
        )
        curves[task.id] = get_backtest_equity_curve(session=session, task_id=task.id)

    return BacktestCompareResult(items=items, curves=curves)


def _count_rounds(trades: list[PaperTrade]) -> int:
    by_symbol: dict[str, int] = {}
    rounds = 0
    for trade in trades:
        by_symbol.setdefault(trade.symbol, 0)
        if trade.side == "buy":
            by_symbol[trade.symbol] += trade.quantity
        elif trade.side == "sell":
            if by_symbol[trade.symbol] > 0:
                by_symbol[trade.symbol] -= min(by_symbol[trade.symbol], trade.quantity)
                rounds += 1
    return rounds


def _count_winning_rounds(trades: list[PaperTrade]) -> int:
    avg_cost: dict[str, Decimal] = {}
    position_qty: dict[str, int] = {}
    wins = 0

    for trade in trades:
        symbol = trade.symbol
        avg_cost.setdefault(symbol, Decimal("0"))
        position_qty.setdefault(symbol, 0)

        if trade.side == "buy":
            old_qty = position_qty[symbol]
            new_qty = old_qty + trade.quantity
            if new_qty > 0:
                avg_cost[symbol] = (avg_cost[symbol] * Decimal(old_qty) + trade.price * Decimal(trade.quantity)) / Decimal(new_qty)
            position_qty[symbol] = new_qty
        elif trade.side == "sell" and position_qty[symbol] > 0:
            if trade.price > avg_cost[symbol]:
                wins += 1
            position_qty[symbol] = max(0, position_qty[symbol] - trade.quantity)

    return wins
