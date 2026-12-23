# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. Same Go image as images/go-chi; the workspace brings its modules in
# /app/.gomodcache. Node runs the hidden test, which connects with Server-Sent Events,
# a WebSocket or Socket.IO, whichever the app serves; socket.io-client is installed here.
FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 AS hidden
WORKDIR /opt/hidden
RUN npm init -y >/dev/null && npm install --no-audit --no-fund socket.io-client@4.8.4

FROM golang:1.27.5-bookworm@sha256:d545147393d9f53226bb60624f0f53a6173493c9d3eb456ec800e15b9152036e
COPY --from=node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 /usr/local/bin/node /usr/local/bin/node
COPY --from=hidden /opt/hidden /opt/hidden
COPY . /tests/
WORKDIR /app
