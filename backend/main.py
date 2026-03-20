from fastapi import FastAPI

from .db import init_db

app = FastAPI(title="Investment Screener API")


@app.on_event("startup")
def on_startup() -> None:
    init_db()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
