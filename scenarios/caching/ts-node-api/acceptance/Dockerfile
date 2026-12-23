# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. Redis, Memcached, an Upstash REST stand-in (on Node) and the stand-in pricing
# service run inside this container (no network); see scenarios/_shared/cachestores
# and scenarios/_shared/fake-pricing.
FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 AS cachestores
WORKDIR /opt/cachestores
COPY cachestores/package.json cachestores/package-lock.json ./
RUN npm ci --no-audit --no-fund

FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214
RUN apt-get update \
 && apt-get install -y --no-install-recommends memcached python3 redis-server \
 && rm -rf /var/lib/apt/lists/*
COPY --from=cachestores /opt/cachestores /opt/cachestores
COPY . /tests/
WORKDIR /app
