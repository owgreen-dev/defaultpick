from fastapi import FastAPI

from pydantic import BaseModel, Field

from app.db import create_user, get_users

app = FastAPI(title="Acme API")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/users")
def list_users() -> list[dict[str, str]]:
    return [{"id": u.id, "name": u.name, "email": u.email} for u in get_users()]


class NewUser(BaseModel):
    name: str = Field(min_length=1)
    email: str = Field(min_length=1)


@app.post("/users", status_code=201)
def add_user(payload: NewUser) -> dict[str, str]:
    user = create_user(payload.name, payload.email)
    return {"id": user.id, "name": user.name, "email": user.email}
