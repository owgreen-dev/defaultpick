# Separate verifier image. Hidden tests are baked in here and never enter the
# agent sandbox. Redis and Mailpit run inside this container (no network).
FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 redis-server \
 && rm -rf /var/lib/apt/lists/*
COPY --from=axllent/mailpit:v1.35.1@sha256:1f1a10999bb1ff72519f4d2693b1e08d878dd90f3beeb6abb5ecf1889f960721 /mailpit /usr/local/bin/mailpit
COPY . /tests/
WORKDIR /app
