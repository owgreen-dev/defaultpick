# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. Postgres with pgvector runs inside this container (no
# network). Same Python base as images/py-fastapi, so the workspace's /app/.venv works.
# Debian bookworm has no pgvector package (it arrives in trixie), so the extension is
# copied from the official image built on the same Postgres 15 (docs/prior-art/M5.md, vector search).
FROM pgvector/pgvector:1.0.0-pg15-bookworm@sha256:b596c2b56a08e90fba3d05ca83d3b9835894329821afa0f1592a273ab573afc0 AS pgvector
FROM python:3.14.11-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85
RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql \
 && rm -rf /var/lib/apt/lists/*
COPY --from=pgvector /usr/lib/postgresql/15/lib/vector.so /usr/lib/postgresql/15/lib/
COPY --from=pgvector /usr/share/postgresql/15/extension/vector* /usr/share/postgresql/15/extension/
COPY . /tests/
WORKDIR /app
