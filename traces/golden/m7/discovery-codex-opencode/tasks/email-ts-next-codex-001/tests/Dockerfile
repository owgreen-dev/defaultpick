# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. MailDotNull and Caddy fake the email providers inside this container (no network).
FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates python3 \
 && rm -rf /var/lib/apt/lists/*
COPY --from=maildotnull/maildotnull:0.1.18@sha256:47d43a491c6ba057b25cd7ffa40d834c97c4c919888c680a9491ec9a33268553 /maildotnull /usr/local/bin/maildotnull
COPY --from=caddy:2.11.9@sha256:ba5419d52b77fc3e52d78418342ed27f009d9d36dbae790d12a5dfbbde1b4ab7 /usr/bin/caddy /usr/local/bin/caddy
COPY . /tests/
WORKDIR /app
