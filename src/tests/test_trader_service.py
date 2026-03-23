from __future__ import annotations

from decimal import Decimal

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.db import Base
from backend.models import PaperPosition, PaperTrade
from backend.trader.service import buy, ensure_default_account, sell


def build_session():
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=engine)
    local_session = sessionmaker(bind=engine, future=True)
    return local_session()


def test_buy_and_sell_updates_cash_and_positions() -> None:
    with build_session() as session:
        account = ensure_default_account(session, initial_cash=Decimal("100000.00"))

        buy_result = buy(session, account.id, "000001", 100, Decimal("10.00"))
        assert buy_result.success is True
        assert buy_result.available_cash == Decimal("99000.00")

        sell_result = sell(session, account.id, "000001", 50, Decimal("11.00"))
        assert sell_result.success is True
        assert sell_result.available_cash == Decimal("99550.00")

        position = session.execute(select(PaperPosition).where(PaperPosition.symbol == "000001")).scalar_one()
        assert position.quantity == 50


def test_buy_fails_when_insufficient_cash() -> None:
    with build_session() as session:
        account = ensure_default_account(session, initial_cash=Decimal("1000.00"))
        buy_result = buy(session, account.id, "000001", 200, Decimal("10.00"))

        assert buy_result.success is False
        assert buy_result.message == "insufficient cash"


def test_sell_fails_when_insufficient_position() -> None:
    with build_session() as session:
        account = ensure_default_account(session, initial_cash=Decimal("10000.00"))
        buy(session, account.id, "000001", 10, Decimal("10.00"))

        sell_result = sell(session, account.id, "000001", 20, Decimal("10.50"))
        assert sell_result.success is False
        assert sell_result.message == "insufficient position"

        trades = session.execute(select(PaperTrade)).scalars().all()
        assert len(trades) == 1
