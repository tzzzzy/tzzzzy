from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import PaperAccount, PaperPosition, PaperTrade


@dataclass
class BacktestSummary:
    initial_cash: Decimal
    available_cash: Decimal
    total_return_pct: float
    trade_count: int
    win_rate_pct: float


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
