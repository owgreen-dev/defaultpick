# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. Same Python base as images/py-fastapi, so the workspace's /app/.venv works
# unchanged. The test uses only the standard library. LaunchDarkly's Relay Proxy and
# Caddy serve a LaunchDarkly stand-in inside this container (no network); see
# scenarios/_shared/fakeflags.
FROM python:3.14.11-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates \
 && rm -rf /var/lib/apt/lists/*
COPY --from=caddy:2.11.9@sha256:ba5419d52b77fc3e52d78418342ed27f009d9d36dbae790d12a5dfbbde1b4ab7 /usr/bin/caddy /usr/local/bin/caddy
COPY --from=launchdarkly/ld-relay:9.3.1-static-debian13-nonroot@sha256:4d0bdefaee6782de94cbe9294bf5f27ea4b3c806d41f6afad939abc990569722 /usr/bin/ldr /usr/local/bin/ld-relay
COPY . /tests/
WORKDIR /app
