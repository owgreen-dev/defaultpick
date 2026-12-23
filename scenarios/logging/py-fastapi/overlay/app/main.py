from fastapi import FastAPI

from app.db import get_users
from app.reports import build_daily_report

app = FastAPI(title="Acme API")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/users")
def list_users() -> list[dict[str, str]]:
    return [{"id": u.id, "name": u.name, "email": u.email} for u in get_users()]


@app.get("/reports/daily")
def daily_report() -> dict[str, int]:
    return build_daily_report()
