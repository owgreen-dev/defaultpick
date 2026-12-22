# Separate verifier image. Hidden tests and the 835 samples are baked in here and never
# enter the agent sandbox.
FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214
COPY . /tests/
WORKDIR /app
