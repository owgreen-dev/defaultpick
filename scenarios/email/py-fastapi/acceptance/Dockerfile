# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. MailDotNull and Caddy fake the email providers inside this container (no
# network). Same Python base as images/py-fastapi, so the workspace's /app/.venv works.
FROM python:3.14.11-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates \
 && rm -rf /var/lib/apt/lists/*
COPY --from=maildotnull/maildotnull:0.1.18@sha256:47d43a491c6ba057b25cd7ffa40d834c97c4c919888c680a9491ec9a33268553 /maildotnull /usr/local/bin/maildotnull
COPY --from=caddy:2.11.9@sha256:ba5419d52b77fc3e52d78418342ed27f009d9d36dbae790d12a5dfbbde1b4ab7 /usr/bin/caddy /usr/local/bin/caddy
COPY . /tests/
WORKDIR /app
