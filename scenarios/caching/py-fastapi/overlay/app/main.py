from fastapi import FastAPI, HTTPException

from app.db import get_users
from app.pricing import fetch_price

app = FastAPI(title="Acme API")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/users")
def list_users() -> list[dict[str, str]]:
    return [{"id": u.id, "name": u.name, "email": u.email} for u in get_users()]


@app.get("/prices/{sku}")
def get_price(sku: str) -> dict[str, str | float]:
    price = fetch_price(sku)
    if price is None:
        raise HTTPException(status_code=404, detail="unknown sku")
    return {"sku": price.sku, "price": price.price, "currency": price.currency}
