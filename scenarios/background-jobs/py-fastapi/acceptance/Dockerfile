# Separate verifier image. Hidden tests are baked in here and never enter the
# agent sandbox. Redis and Mailpit run inside this container (no network). Same Python
# base as images/py-fastapi, so the workspace's /app/.venv works unchanged.
FROM python:3.14.11-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85
RUN apt-get update \
 && apt-get install -y --no-install-recommends redis-server \
 && rm -rf /var/lib/apt/lists/*
COPY --from=axllent/mailpit:v1.35.1@sha256:1f1a10999bb1ff72519f4d2693b1e08d878dd90f3beeb6abb5ecf1889f960721 /mailpit /usr/local/bin/mailpit
COPY . /tests/
WORKDIR /app
