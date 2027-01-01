# Separate verifier image. Hidden tests are baked in here and never enter the
# agent sandbox. Redis and Mailpit run inside this container (no network). Same Go image
# as images/go-chi; the workspace brings its modules in /app/.gomodcache.
FROM golang:1.27.5-bookworm@sha256:d545147393d9f53226bb60624f0f53a6173493c9d3eb456ec800e15b9152036e
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 redis-server \
 && rm -rf /var/lib/apt/lists/*
COPY --from=axllent/mailpit:v1.35.1@sha256:1f1a10999bb1ff72519f4d2693b1e08d878dd90f3beeb6abb5ecf1889f960721 /mailpit /usr/local/bin/mailpit
COPY . /tests/
WORKDIR /app
