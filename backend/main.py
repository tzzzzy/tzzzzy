from pydantic import BaseModel, Field
from fastapi import Depends, FastAPI
from sqlalchemy.orm import Session

from .db import get_session, init_db
from .screener.engine import ScreenerEngine
from .screener.service import list_recent_results, run_manual_screening

app = FastAPI(title="Investment Screener API")


class ScreeningRunRequest(BaseModel):
    symbols: list[str] = Field(default_factory=list)


class ScreeningRunResponse(BaseModel):
    task_id: int
    status: str
    passed_count: int


class ScreeningResultsResponse(BaseModel):
    items: list[dict]


@app.on_event("startup")
def on_startup() -> None:
    init_db()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/screenings/run", response_model=ScreeningRunResponse)
def run_screenings(request: ScreeningRunRequest, session: Session = Depends(get_session)) -> ScreeningRunResponse:
    symbols = request.symbols or ["000001", "600000", "000333"]
    task = run_manual_screening(session=session, symbols=symbols, engine=ScreenerEngine())
    passed_count = int(getattr(task, "passed_count", 0))
    return ScreeningRunResponse(task_id=task.id, status=task.status, passed_count=passed_count)


@app.get("/screenings/results", response_model=ScreeningResultsResponse)
def get_screening_results(limit: int = 20, session: Session = Depends(get_session)) -> ScreeningResultsResponse:
    items = list_recent_results(session=session, limit=limit)
    return ScreeningResultsResponse(items=items)
