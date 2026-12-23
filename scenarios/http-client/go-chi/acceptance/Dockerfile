# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. The partner API stand-in (scenarios/_shared/fake-rates) runs inside this
# container (no network). Same Go image as images/go-chi; the workspace brings its
# modules in /app/.gomodcache. Python runs the stand-in and the hidden test (standard
# library only).
FROM golang:1.27.5-bookworm@sha256:d545147393d9f53226bb60624f0f53a6173493c9d3eb456ec800e15b9152036e
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 \
 && rm -rf /var/lib/apt/lists/*
COPY . /tests/
WORKDIR /app
