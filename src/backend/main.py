from pydantic import BaseModel, Field
from fastapi import Depends, FastAPI, HTTPException, Query
from sqlalchemy.orm import Session
from decimal import Decimal
from contextlib import asynccontextmanager
from fastapi.middleware.cors import CORSMiddleware
from datetime import date

from .db import get_session, init_db
from .backtest.service import (
    calculate_summary,
    get_backtest_compare,
    get_backtest_history,
    get_backtest_equity_curve,
    get_backtest_report,
    run_backtest,
)
from .notifier.dispatcher import NotificationDispatcher, NotificationSettings
from .notifier.service import SignalSummary, build_notification_text
from .scheduler.auto_task import execute_auto_screening
from .scheduler.jobs import build_scheduler
from .scheduler.runner import ScreeningRunner
from .screener.runtime import (
    SUPPORTED_DATA_SOURCES,
    build_screener_engine,
    get_runtime_data_source_provider,
    set_runtime_data_source_provider,
)
from .screener.service import list_recent_results, run_manual_screening
from .trader.service import buy, ensure_default_account, get_account_snapshot, list_positions, sell

scheduler_runner = ScreeningRunner(retry_times=3, retry_interval_seconds=10)
scheduler = build_scheduler(scheduler_runner, execute_auto_screening)

@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Investment Screener API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ScreeningRunRequest(BaseModel):
    symbols: list[str] = Field(default_factory=list)


class ScreeningRunResponse(BaseModel):
    task_id: int
    status: str
    passed_count: int
    notification_results: list[dict]


class ScreeningResultsResponse(BaseModel):
    items: list[dict]


class DataSourceConfigRequest(BaseModel):
    provider: str


class DataSourceConfigResponse(BaseModel):
    provider: str
    supported: list[str]


class TradeRequest(BaseModel):
    symbol: str
    quantity: int = Field(gt=0)
    price: Decimal = Field(gt=0)


class TradeResponse(BaseModel):
    success: bool
    message: str
    available_cash: float


class AccountResponse(BaseModel):
    account_id: int
    initial_cash: float
    available_cash: float


class PositionsResponse(BaseModel):
    items: list[dict]


class BacktestSummaryResponse(BaseModel):
    initial_cash: float
    available_cash: float
    total_return_pct: float
    trade_count: int
    win_rate_pct: float


class BacktestRunRequest(BaseModel):
    name: str = "backtest"
    start_date: date
    end_date: date
    initial_cash: Decimal = Field(gt=0)


class BacktestHistoryItem(BaseModel):
    id: int
    name: str
    start_date: date
    end_date: date
    initial_cash: float
    final_equity: float | None
    total_return_pct: float
    trade_count: int
    win_rate_pct: float
    status: str
    created_at: str


class BacktestHistoryResponse(BaseModel):
    items: list[BacktestHistoryItem]


class EquityCurvePoint(BaseModel):
    date: str
    return_pct: float


class EquityCurveResponse(BaseModel):
    points: list[EquityCurvePoint]


class BacktestReportResponse(BaseModel):
    task_id: int
    total_return_pct: float
    trade_count: int
    win_rate_pct: float
    max_drawdown_pct: float
    sharpe_ratio: float


class BacktestCompareItemResponse(BaseModel):
    task_id: int
    name: str
    total_return_pct: float
    trade_count: int
    win_rate_pct: float
    max_drawdown_pct: float
    sharpe_ratio: float


class BacktestCompareCurveSeriesResponse(BaseModel):
    task_id: int
    name: str
    points: list[EquityCurvePoint]


class BacktestCompareResponse(BaseModel):
    items: list[BacktestCompareItemResponse]
    curves: list[BacktestCompareCurveSeriesResponse]


class SchedulerStatusResponse(BaseModel):
    running: bool
    job_id: str
    trigger: str


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/screenings/run", response_model=ScreeningRunResponse)
def run_screenings(request: ScreeningRunRequest, session: Session = Depends(get_session)) -> ScreeningRunResponse:
    symbols = request.symbols or ["000001", "600000", "000333"]
    provider = get_runtime_data_source_provider()
    task = run_manual_screening(
        session=session,
        symbols=symbols,
        engine=build_screener_engine(provider),
        data_source=provider,
    )
    passed_count = int(getattr(task, "passed_count", 0))

    summary = SignalSummary(trade_date=date.today().isoformat(), signal_count=passed_count)
    text = build_notification_text(summary)
    dispatcher = NotificationDispatcher(NotificationSettings.from_env())
    results = dispatcher.dispatch(text)
    payload = [
        {"channel": row.channel, "status": row.status, "message": row.message}
        for row in results
    ]
    return ScreeningRunResponse(task_id=task.id, status=task.status, passed_count=passed_count, notification_results=payload)


@app.get("/settings/data-source", response_model=DataSourceConfigResponse)
def get_data_source_config() -> DataSourceConfigResponse:
    provider = get_runtime_data_source_provider()
    return DataSourceConfigResponse(provider=provider, supported=SUPPORTED_DATA_SOURCES)


@app.post("/settings/data-source", response_model=DataSourceConfigResponse)
def set_data_source_config(request: DataSourceConfigRequest) -> DataSourceConfigResponse:
    try:
        provider = set_runtime_data_source_provider(request.provider)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    return DataSourceConfigResponse(provider=provider, supported=SUPPORTED_DATA_SOURCES)


@app.get("/screenings/results", response_model=ScreeningResultsResponse)
def get_screening_results(limit: int = 20, session: Session = Depends(get_session)) -> ScreeningResultsResponse:
    items = list_recent_results(session=session, limit=limit)
    return ScreeningResultsResponse(items=items)


@app.get("/trading/account", response_model=AccountResponse)
def get_trading_account(session: Session = Depends(get_session)) -> AccountResponse:
    snapshot = get_account_snapshot(session=session)
    return AccountResponse(
        account_id=snapshot.account_id,
        initial_cash=float(snapshot.initial_cash),
        available_cash=float(snapshot.available_cash),
    )


@app.post("/trading/buy", response_model=TradeResponse)
def post_buy(request: TradeRequest, session: Session = Depends(get_session)) -> TradeResponse:
    account = ensure_default_account(session=session)
    result = buy(
        session=session,
        account_id=account.id,
        symbol=request.symbol,
        quantity=request.quantity,
        price=request.price,
    )
    return TradeResponse(success=result.success, message=result.message, available_cash=float(result.available_cash))


@app.post("/trading/sell", response_model=TradeResponse)
def post_sell(request: TradeRequest, session: Session = Depends(get_session)) -> TradeResponse:
    account = ensure_default_account(session=session)
    result = sell(
        session=session,
        account_id=account.id,
        symbol=request.symbol,
        quantity=request.quantity,
        price=request.price,
    )
    return TradeResponse(success=result.success, message=result.message, available_cash=float(result.available_cash))


@app.get("/trading/positions", response_model=PositionsResponse)
def get_trading_positions(session: Session = Depends(get_session)) -> PositionsResponse:
    account = ensure_default_account(session=session)
    items = [
        {
            "symbol": row.symbol,
            "quantity": row.quantity,
            "avg_cost": float(row.avg_cost),
        }
        for row in list_positions(session=session, account_id=account.id)
    ]
    return PositionsResponse(items=items)


@app.get("/backtest/summary", response_model=BacktestSummaryResponse)
def get_backtest_summary(session: Session = Depends(get_session)) -> BacktestSummaryResponse:
    summary = calculate_summary(session=session)
    return BacktestSummaryResponse(
        initial_cash=float(summary.initial_cash),
        available_cash=float(summary.available_cash),
        total_return_pct=summary.total_return_pct,
        trade_count=summary.trade_count,
        win_rate_pct=summary.win_rate_pct,
    )


@app.post("/backtest/run", response_model=BacktestHistoryItem)
def post_backtest_run(request: BacktestRunRequest, session: Session = Depends(get_session)) -> BacktestHistoryItem:
    if request.start_date > request.end_date:
        raise HTTPException(status_code=422, detail="start_date must be on or before end_date")

    task = run_backtest(
        session=session,
        name=request.name,
        start_date=request.start_date,
        end_date=request.end_date,
        initial_cash=request.initial_cash,
    )
    return BacktestHistoryItem(
        id=task.id,
        name=task.name,
        start_date=task.start_date,
        end_date=task.end_date,
        initial_cash=float(task.initial_cash),
        final_equity=float(task.final_equity) if task.final_equity else None,
        total_return_pct=task.total_return_pct,
        trade_count=task.trade_count,
        win_rate_pct=task.win_rate_pct,
        status=task.status,
        created_at=task.created_at.isoformat(),
    )


@app.get("/backtest/history", response_model=BacktestHistoryResponse)
def get_backtest_history_endpoint(limit: int = 20, session: Session = Depends(get_session)) -> BacktestHistoryResponse:
    items = get_backtest_history(session=session, limit=limit)
    return BacktestHistoryResponse(
        items=[
            BacktestHistoryItem(
                id=item.id,
                name=item.name,
                start_date=item.start_date,
                end_date=item.end_date,
                initial_cash=float(item.initial_cash),
                final_equity=float(item.final_equity) if item.final_equity else None,
                total_return_pct=item.total_return_pct,
                trade_count=item.trade_count,
                win_rate_pct=item.win_rate_pct,
                status=item.status,
                created_at=item.created_at.isoformat(),
            )
            for item in items
        ]
    )


@app.get("/backtest/equity-curve/{task_id}", response_model=EquityCurveResponse)
def get_equity_curve(task_id: int, session: Session = Depends(get_session)) -> EquityCurveResponse:
    points = get_backtest_equity_curve(session=session, task_id=task_id)
    return EquityCurveResponse(
        points=[
            EquityCurvePoint(date=point[0].isoformat(), return_pct=point[1])
            for point in points
        ]
    )


@app.get("/backtest/report/{task_id}", response_model=BacktestReportResponse)
def get_backtest_report_endpoint(task_id: int, session: Session = Depends(get_session)) -> BacktestReportResponse:
    report = get_backtest_report(session=session, task_id=task_id)
    if report is None:
        raise HTTPException(status_code=404, detail="backtest task not found")

    return BacktestReportResponse(
        task_id=report.task_id,
        total_return_pct=report.total_return_pct,
        trade_count=report.trade_count,
        win_rate_pct=report.win_rate_pct,
        max_drawdown_pct=report.max_drawdown_pct,
        sharpe_ratio=report.sharpe_ratio,
    )


@app.get("/backtest/compare", response_model=BacktestCompareResponse)
def get_backtest_compare_endpoint(
    task_ids: list[int] = Query(...),
    session: Session = Depends(get_session),
) -> BacktestCompareResponse:
    try:
        result = get_backtest_compare(session=session, task_ids=task_ids)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error

    item_name_map = {item.task_id: item.name for item in result.items}
    curves = [
        BacktestCompareCurveSeriesResponse(
            task_id=task_id,
            name=item_name_map.get(task_id, f"task-{task_id}"),
            points=[
                EquityCurvePoint(date=point[0].isoformat(), return_pct=point[1])
                for point in points
            ],
        )
        for task_id, points in result.curves.items()
    ]
    return BacktestCompareResponse(
        items=[
            BacktestCompareItemResponse(
                task_id=item.task_id,
                name=item.name,
                total_return_pct=item.total_return_pct,
                trade_count=item.trade_count,
                win_rate_pct=item.win_rate_pct,
                max_drawdown_pct=item.max_drawdown_pct,
                sharpe_ratio=item.sharpe_ratio,
            )
            for item in result.items
        ],
        curves=curves,
    )


@app.get("/scheduler/status", response_model=SchedulerStatusResponse)
def get_scheduler_status() -> SchedulerStatusResponse:
    job = scheduler.get_job("auto_screening")
    if job is None:
        return SchedulerStatusResponse(running=scheduler.running, job_id="missing", trigger="none")
    is_active = scheduler.running and job.next_run_time is not None
    return SchedulerStatusResponse(running=is_active, job_id=job.id, trigger=str(job.trigger))


@app.post("/scheduler/start", response_model=SchedulerStatusResponse)
def start_scheduler() -> SchedulerStatusResponse:
    if not scheduler.running:
        scheduler.start()
    else:
        scheduler.resume_job("auto_screening")
    return get_scheduler_status()


@app.post("/scheduler/stop", response_model=SchedulerStatusResponse)
def stop_scheduler() -> SchedulerStatusResponse:
    if scheduler.running:
        scheduler.pause_job("auto_screening")
    return get_scheduler_status()


