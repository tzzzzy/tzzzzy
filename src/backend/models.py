from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum

from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


class Stock(Base):
    __tablename__ = "stocks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(16), index=True)
    name: Mapped[str] = mapped_column(String(64))
    market: Mapped[str] = mapped_column(String(16))
    industry_sector: Mapped[str] = mapped_column(String(64))
    halt_status: Mapped[str] = mapped_column(String(16), default="normal")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    results: Mapped[list["ScreeningResult"]] = relationship(back_populates="stock")

    __table_args__ = (
        UniqueConstraint("code", "market", name="uq_stock_code_market"),
    )


class ScreeningTask(Base):
    __tablename__ = "screening_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trigger_type: Mapped[str] = mapped_column(String(16), default="manual")
    started_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default=TaskStatus.PENDING.value)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    data_source: Mapped[str] = mapped_column(String(32), default="akshare")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    results: Mapped[list["ScreeningResult"]] = relationship(back_populates="task", cascade="all, delete-orphan")


class ScreeningResult(Base):
    __tablename__ = "screening_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("screening_tasks.id"), index=True)
    stock_id: Mapped[int] = mapped_column(ForeignKey("stocks.id"), index=True)
    signal_date: Mapped[date] = mapped_column(Date, index=True)
    triggered_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    pattern_type: Mapped[str] = mapped_column(String(32))
    buy_price: Mapped[Decimal] = mapped_column(Numeric(10, 3))
    stop_loss_price: Mapped[Decimal] = mapped_column(Numeric(10, 3))

    task: Mapped[ScreeningTask] = relationship(back_populates="results")
    stock: Mapped[Stock] = relationship(back_populates="results")


class PaperAccount(Base):
    __tablename__ = "paper_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), default="default")
    initial_cash: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("100000.00"))
    available_cash: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("100000.00"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class PaperPosition(Base):
    __tablename__ = "paper_positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("paper_accounts.id"), index=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    avg_cost: Mapped[Decimal] = mapped_column(Numeric(14, 3), default=Decimal("0.000"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))

    __table_args__ = (
        UniqueConstraint("account_id", "symbol", name="uq_account_symbol"),
    )


class PaperTrade(Base):
    __tablename__ = "paper_trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("paper_accounts.id"), index=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    side: Mapped[str] = mapped_column(String(8))
    quantity: Mapped[int] = mapped_column(Integer)
    price: Mapped[Decimal] = mapped_column(Numeric(14, 3))
    executed_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc))


class BacktestTask(Base):
    __tablename__ = "backtest_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), default="backtest")
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    initial_cash: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    final_equity: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=True)
    total_return_pct: Mapped[float] = mapped_column(default=0.0)
    trade_count: Mapped[int] = mapped_column(default=0)
    win_rate_pct: Mapped[float] = mapped_column(default=0.0)
    status: Mapped[str] = mapped_column(String(16), default=TaskStatus.PENDING.value)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    snapshots: Mapped[list["BacktestSnapshot"]] = relationship(back_populates="task", cascade="all, delete-orphan")


class BacktestSnapshot(Base):
    __tablename__ = "backtest_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("backtest_tasks.id"), index=True)
    snapshot_date: Mapped[date] = mapped_column(Date, index=True)
    available_cash: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    position_value: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    total_equity: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    return_pct: Mapped[float] = mapped_column(default=0.0)

    task: Mapped[BacktestTask] = relationship(back_populates="snapshots")
