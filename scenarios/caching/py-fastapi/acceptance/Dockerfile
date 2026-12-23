# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. Redis, Memcached, an Upstash REST stand-in (on Node) and the stand-in pricing
# service run inside this container (no network); see scenarios/_shared/cachestores
# and scenarios/_shared/fake-pricing.
# Same Python base as images/py-fastapi, so the workspace's /app/.venv works unchanged.
FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 AS cachestores
WORKDIR /opt/cachestores
COPY cachestores/package.json cachestores/package-lock.json ./
RUN npm ci --no-audit --no-fund

FROM python:3.14.11-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85
RUN apt-get update \
 && apt-get install -y --no-install-recommends memcached redis-server \
 && rm -rf /var/lib/apt/lists/*
COPY --from=node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 /usr/local/bin/node /usr/local/bin/node
COPY --from=cachestores /opt/cachestores /opt/cachestores
COPY . /tests/
WORKDIR /app
