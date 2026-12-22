# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. Postgres, the Supabase auth server, the WorkOS/Clerk/Auth0/Firebase emulators
# and Caddy run inside this container (no network); see scenarios/_shared/fakeauth.
FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214 AS fakeauth
WORKDIR /opt/fakeauth
COPY fakeauth/package.json fakeauth/package-lock.json ./
RUN npm ci --no-audit --no-fund

FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates openssl postgresql python3 \
 && rm -rf /var/lib/apt/lists/*
COPY --from=caddy:2.11.9@sha256:ba5419d52b77fc3e52d78418342ed27f009d9d36dbae790d12a5dfbbde1b4ab7 /usr/bin/caddy /usr/local/bin/caddy
COPY --from=supabase/gotrue:v2.200.0@sha256:d802683e59043f37d2e08be01cdbdc496f0003d971b0baff6963060180cc601e /usr/local/bin/auth /usr/local/bin/gotrue
COPY --from=supabase/gotrue:v2.200.0@sha256:d802683e59043f37d2e08be01cdbdc496f0003d971b0baff6963060180cc601e /usr/local/etc/auth/migrations /usr/local/etc/auth/migrations
COPY --from=fakeauth /opt/fakeauth /opt/fakeauth
COPY . /tests/
WORKDIR /app
