# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. Redis, Memcached and an Upstash REST stand-in (on Node) run inside this
# container (no network); see scenarios/_shared/cachestores. Same Go image as
# images/go-chi; the workspace brings its modules in /app/.gomodcache. Python runs the
# hidden tests (standard library only).
FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 AS cachestores
WORKDIR /opt/cachestores
COPY cachestores/package.json cachestores/package-lock.json ./
RUN npm ci --no-audit --no-fund

FROM golang:1.27.5-bookworm@sha256:d545147393d9f53226bb60624f0f53a6173493c9d3eb456ec800e15b9152036e
RUN apt-get update \
 && apt-get install -y --no-install-recommends memcached python3 redis-server \
 && rm -rf /var/lib/apt/lists/*
COPY --from=node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 /usr/local/bin/node /usr/local/bin/node
COPY --from=cachestores /opt/cachestores /opt/cachestores
COPY . /tests/
WORKDIR /app
