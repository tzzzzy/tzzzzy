import pytest
from datetime import date, timedelta, datetime, timezone
from decimal import Decimal
from sqlalchemy.orm import Session

from backend.db import Base, SessionLocal, engine
from backend.backtest.service import run_backtest, get_backtest_history, get_backtest_equity_curve, get_backtest_report
from backend.models import BacktestTask, PaperAccount, PaperTrade


@pytest.fixture
def isolated_session():
    """Create isolated test database session."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    session = SessionLocal()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


def test_run_backtest_creates_task(isolated_session: Session):
    """Test that run_backtest creates a BacktestTask with proper initial state."""
    start_date = date(2024, 1, 1)
    end_date = date(2024, 1, 31)
    initial_cash = Decimal("100000.00")

    task = run_backtest(
        session=isolated_session,
        name="Test Backtest",
        start_date=start_date,
        end_date=end_date,
        initial_cash=initial_cash,
    )

    assert task.id is not None
    assert task.name == "Test Backtest"
    assert task.start_date == start_date
    assert task.end_date == end_date
    assert task.initial_cash == initial_cash
    assert task.status == "success"
    assert task.final_equity is not None


def test_run_backtest_with_trades(isolated_session: Session):
    """Test run_backtest with actual trades."""
    # Create account
    account = PaperAccount(
        name="test",
        initial_cash=Decimal("100000.00"),
        available_cash=Decimal("100000.00"),
    )
    isolated_session.add(account)
    isolated_session.commit()

    # Add some trades
    trade1 = PaperTrade(
        account_id=account.id,
        symbol="000001",
        side="buy",
        quantity=100,
        price=Decimal("10.50"),
        executed_at=datetime(2024, 1, 5, 15, 0, 0, tzinfo=timezone.utc),
    )
    trade2 = PaperTrade(
        account_id=account.id,
        symbol="000001",
        side="sell",
        quantity=100,
        price=Decimal("11.50"),
        executed_at=datetime(2024, 1, 10, 15, 0, 0, tzinfo=timezone.utc),
    )
    isolated_session.add_all([trade1, trade2])
    isolated_session.commit()

    # Run backtest
    task = run_backtest(
        session=isolated_session,
        name="Test with Trades",
        start_date=date(2024, 1, 1),
        end_date=date(2024, 1, 31),
        initial_cash=Decimal("100000.00"),
    )

    # Verify results
    assert task.trade_count == 2
    assert task.win_rate_pct == 100.0  # One complete buy-sell round with profit
    assert task.final_equity > Decimal("100000.00")  # Should have profit


def test_get_backtest_history(isolated_session: Session):
    """Test retrieving backtest history."""
    # Create multiple backtest tasks
    for i in range(3):
        task = BacktestTask(
            name=f"Backtest {i}",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 1, 31),
            initial_cash=Decimal("100000.00"),
            final_equity=Decimal("105000.00"),
            total_return_pct=5.0,
            trade_count=10,
            win_rate_pct=60.0,
            status="success",
        )
        isolated_session.add(task)
    isolated_session.commit()

    # Get history
    items = get_backtest_history(session=isolated_session, limit=10)

    assert len(items) == 3
    assert items[0].name == "Backtest 2"  # Most recent first
    assert items[0].total_return_pct == 5.0


def test_get_backtest_history_limit(isolated_session: Session):
    """Test limit parameter in get_backtest_history."""
    # Create 25 tasks
    for i in range(25):
        task = BacktestTask(
            name=f"Backtest {i}",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 1, 31),
            initial_cash=Decimal("100000"),
            total_return_pct=float(i),
            status="success",
        )
        isolated_session.add(task)
    isolated_session.commit()

    # Get with limit
    items = get_backtest_history(session=isolated_session, limit=5)

    assert len(items) == 5


def test_get_backtest_equity_curve(isolated_session: Session):
    """Test equity curve retrieval."""
    # Create a backtest task
    task = BacktestTask(
        name="Equity Curve Test",
        start_date=date(2024, 1, 1),
        end_date=date(2024, 1, 31),
        initial_cash=Decimal("100000.00"),
        status="success",
    )
    isolated_session.add(task)
    isolated_session.commit()

    # This test checks that the function works with an existing task
    # The actual snapshots are created during run_backtest
    points = get_backtest_equity_curve(session=isolated_session, task_id=task.id)

    # Should return empty list since we didn't create snapshots
    assert isinstance(points, list)
    assert len(points) == 0


def test_run_backtest_invalid_date_range_raises(isolated_session: Session):
    with pytest.raises(ValueError, match="start_date must be on or before end_date"):
        run_backtest(
            session=isolated_session,
            name="Invalid Range",
            start_date=date(2024, 2, 1),
            end_date=date(2024, 1, 1),
            initial_cash=Decimal("100000.00"),
        )


def test_get_backtest_report_calculates_metrics(isolated_session: Session):
    account = PaperAccount(
        name="test-report",
        initial_cash=Decimal("100000.00"),
        available_cash=Decimal("100000.00"),
    )
    isolated_session.add(account)
    isolated_session.commit()

    isolated_session.add_all([
        PaperTrade(
            account_id=account.id,
            symbol="000001",
            side="buy",
            quantity=100,
            price=Decimal("10.00"),
            executed_at=datetime(2024, 1, 3, 15, 0, 0, tzinfo=timezone.utc),
        ),
        PaperTrade(
            account_id=account.id,
            symbol="000001",
            side="sell",
            quantity=100,
            price=Decimal("11.00"),
            executed_at=datetime(2024, 1, 10, 15, 0, 0, tzinfo=timezone.utc),
        ),
    ])
    isolated_session.commit()

    task = run_backtest(
        session=isolated_session,
        name="Report Test",
        start_date=date(2024, 1, 1),
        end_date=date(2024, 1, 31),
        initial_cash=Decimal("100000.00"),
    )

    report = get_backtest_report(session=isolated_session, task_id=task.id)

    assert report is not None
    assert report.task_id == task.id
    assert report.trade_count == 2
    assert report.win_rate_pct == 100.0
    assert report.max_drawdown_pct >= 0.0
    assert isinstance(report.sharpe_ratio, float)
