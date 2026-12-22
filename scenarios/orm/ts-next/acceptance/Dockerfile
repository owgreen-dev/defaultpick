# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. Postgres (Debian's package) runs inside this container (no network).
FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214
RUN apt-get update \
 && apt-get install -y --no-install-recommends postgresql \
 && rm -rf /var/lib/apt/lists/*
COPY . /tests/
WORKDIR /app
