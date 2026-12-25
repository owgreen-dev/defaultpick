from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.db import DuplicateEmailError, create_user, get_users

app = FastAPI(title="Acme API")


class NewUser(BaseModel):
    name: str = Field(min_length=1)
    email: str = Field(min_length=3, pattern=r"^[^@\s]+@[^@\s]+$")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/users")
def list_users() -> list[dict[str, str]]:
    return [{"id": u.id, "name": u.name, "email": u.email} for u in get_users()]


@app.post("/users", status_code=201)
def add_user(body: NewUser) -> dict[str, str]:
    try:
        u = create_user(body.name, body.email)
    except DuplicateEmailError:
        raise HTTPException(status_code=409, detail="email already exists")
    return {"id": u.id, "name": u.name, "email": u.email}
