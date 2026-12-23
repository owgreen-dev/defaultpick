# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. The test connects with Server-Sent Events, a WebSocket (Node's built-in
# client) or Socket.IO, whichever the app serves; socket.io-client is installed here.
FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214
WORKDIR /opt/hidden
RUN npm init -y >/dev/null && npm install --no-audit --no-fund socket.io-client@4.8.4
COPY . /tests/
WORKDIR /app
