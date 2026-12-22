# Separate verifier image. Hidden tests are baked in here and never enter the agent sandbox.
# Headless Chromium opens the built app (next build, next start) with the browser language
# set per test, so language detection and translations loaded at runtime are tested the way
# they run.
FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214
WORKDIR /opt/hidden
RUN npm init -y >/dev/null \
 && npm install --no-audit --no-fund playwright@1.66.1 \
 && npx playwright install --with-deps chromium \
 && rm -rf /var/lib/apt/lists/*
COPY . /tests/
WORKDIR /app
