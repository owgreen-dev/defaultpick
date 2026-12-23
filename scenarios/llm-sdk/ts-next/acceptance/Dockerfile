# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. The LLM provider stand-in (vercel-labs/emulate's AI service) and Caddy run
# inside this container (no network); see scenarios/_shared/fakellm.
FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 AS fakellm
WORKDIR /opt/fakellm
COPY fakellm/package.json fakellm/package-lock.json ./
RUN npm ci --no-audit --no-fund

FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates python3 \
 && rm -rf /var/lib/apt/lists/*
COPY --from=caddy:2.11.9@sha256:ba5419d52b77fc3e52d78418342ed27f009d9d36dbae790d12a5dfbbde1b4ab7 /usr/bin/caddy /usr/local/bin/caddy
COPY --from=fakellm /opt/fakellm /opt/fakellm
COPY . /tests/
WORKDIR /app
