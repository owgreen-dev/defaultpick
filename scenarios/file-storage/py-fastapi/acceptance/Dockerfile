# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. moto (S3), emulate (Vercel Blob, on Node) and Caddy run inside this container
# (no network), with Supabase Storage and Postgres;
# see scenarios/_shared/fakestorage. Same Python base as images/py-fastapi,
# so the workspace's /app/.venv works unchanged.
FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 AS fakestorage
WORKDIR /opt/fakestorage
COPY fakestorage/package.json fakestorage/package-lock.json ./
RUN npm ci --no-audit --no-fund

# Supabase Storage (supabase/storage, Apache-2.0) is built on Alpine; its one native addon
# (fs-xattr) is rebuilt here for glibc.
FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 AS supabase-storage
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 make g++ \
 && rm -rf /var/lib/apt/lists/*
COPY --from=supabase/storage-api:v1.112.36@sha256:c3b0f0aae2aebea02e88916187f394849c5adf3c65078cd1583c7ef1d4e5562f /app /opt/storage-api
RUN cd /opt/storage-api && npm rebuild fs-xattr && node -e "require('fs-xattr')"

FROM python:3.14.11-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates postgresql libatomic1 \
 && rm -rf /var/lib/apt/lists/*
COPY fakestorage/requirements.txt /opt/moto-requirements.txt
RUN python3 -m venv /opt/moto && /opt/moto/bin/pip install --no-cache-dir -q -r /opt/moto-requirements.txt
COPY --from=node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 /usr/local/bin/node /usr/local/bin/node
COPY --from=caddy:2.11.9@sha256:ba5419d52b77fc3e52d78418342ed27f009d9d36dbae790d12a5dfbbde1b4ab7 /usr/bin/caddy /usr/local/bin/caddy
COPY --from=fakestorage /opt/fakestorage /opt/fakestorage
COPY --from=supabase-storage /opt/storage-api /opt/storage-api
COPY . /tests/
WORKDIR /app
