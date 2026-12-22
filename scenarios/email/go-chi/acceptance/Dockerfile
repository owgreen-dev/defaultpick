# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. MailDotNull and Caddy fake the email providers inside this container (no
# network). Same Go image as images/go-chi; the workspace brings its modules in
# /app/.gomodcache. Python runs the shared fakemail start-up only.
FROM golang:1.27.5-bookworm@sha256:d545147393d9f53226bb60624f0f53a6173493c9d3eb456ec800e15b9152036e
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates python3 \
 && rm -rf /var/lib/apt/lists/*
COPY --from=maildotnull/maildotnull:0.1.18@sha256:47d43a491c6ba057b25cd7ffa40d834c97c4c919888c680a9491ec9a33268553 /maildotnull /usr/local/bin/maildotnull
COPY --from=caddy:2.11.9@sha256:ba5419d52b77fc3e52d78418342ed27f009d9d36dbae790d12a5dfbbde1b4ab7 /usr/bin/caddy /usr/local/bin/caddy
COPY . /tests/
WORKDIR /app
