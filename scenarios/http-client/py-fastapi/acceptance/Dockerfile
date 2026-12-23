# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. The partner API stand-in (scenarios/_shared/fake-rates) runs inside this
# container (no network). Same Python base as images/py-fastapi, so the workspace's
# /app/.venv works unchanged.
FROM python:3.14.11-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85
COPY . /tests/
WORKDIR /app
