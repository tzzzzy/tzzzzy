from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import PaperAccount, PaperPosition, PaperTrade


@dataclass
class TradeResult:
    success: bool
    message: str
    available_cash: Decimal


@dataclass
class AccountSnapshot:
    account_id: int
    initial_cash: Decimal
    available_cash: Decimal


@dataclass
class PositionSnapshot:
    symbol: str
    quantity: int
    avg_cost: Decimal


def ensure_default_account(session: Session, initial_cash: Decimal = Decimal("100000.00")) -> PaperAccount:
    account = session.execute(select(PaperAccount).limit(1)).scalar_one_or_none()
    if account is not None:
        return account

    account = PaperAccount(name="default", initial_cash=initial_cash, available_cash=initial_cash)
    session.add(account)
    session.commit()
    session.refresh(account)
    return account


def get_account_snapshot(session: Session) -> AccountSnapshot:
    account = ensure_default_account(session=session)
    return AccountSnapshot(
        account_id=account.id,
        initial_cash=account.initial_cash,
        available_cash=account.available_cash,
    )


def list_positions(session: Session, account_id: int) -> list[PositionSnapshot]:
    rows = session.execute(
        select(PaperPosition)
        .where(PaperPosition.account_id == account_id)
        .order_by(PaperPosition.symbol.asc())
    ).scalars().all()
    return [
        PositionSnapshot(symbol=row.symbol, quantity=row.quantity, avg_cost=row.avg_cost)
        for row in rows
    ]


def buy(session: Session, account_id: int, symbol: str, quantity: int, price: Decimal) -> TradeResult:
    account = session.get(PaperAccount, account_id)
    if account is None:
        return TradeResult(False, "account not found", Decimal("0"))

    total_cost = price * Decimal(quantity)
    if account.available_cash < total_cost:
        return TradeResult(False, "insufficient cash", account.available_cash)

    position = session.execute(
        select(PaperPosition).where(PaperPosition.account_id == account_id, PaperPosition.symbol == symbol)
    ).scalar_one_or_none()
    if position is None:
        position = PaperPosition(account_id=account_id, symbol=symbol, quantity=0, avg_cost=Decimal("0"))
        session.add(position)
        session.flush()

    old_quantity = position.quantity
    new_quantity = old_quantity + quantity
    if new_quantity <= 0:
        return TradeResult(False, "invalid quantity", account.available_cash)

    old_cost = position.avg_cost * Decimal(old_quantity)
    position.quantity = new_quantity
    position.avg_cost = (old_cost + total_cost) / Decimal(new_quantity)
    position.updated_at = datetime.now(timezone.utc)

    account.available_cash -= total_cost

    trade = PaperTrade(account_id=account_id, symbol=symbol, side="buy", quantity=quantity, price=price)
    session.add(trade)
    session.commit()
    session.refresh(account)
    return TradeResult(True, "ok", account.available_cash)


def sell(session: Session, account_id: int, symbol: str, quantity: int, price: Decimal) -> TradeResult:
    account = session.get(PaperAccount, account_id)
    if account is None:
        return TradeResult(False, "account not found", Decimal("0"))

    position = session.execute(
        select(PaperPosition).where(PaperPosition.account_id == account_id, PaperPosition.symbol == symbol)
    ).scalar_one_or_none()
    if position is None or position.quantity < quantity:
        return TradeResult(False, "insufficient position", account.available_cash)

    position.quantity -= quantity
    position.updated_at = datetime.now(timezone.utc)

    if position.quantity == 0:
        session.delete(position)

    proceeds = price * Decimal(quantity)
    account.available_cash += proceeds

    trade = PaperTrade(account_id=account_id, symbol=symbol, side="sell", quantity=quantity, price=price)
    session.add(trade)
    session.commit()
    session.refresh(account)
    return TradeResult(True, "ok", account.available_cash)
