# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. Same Python base as images/py-fastapi, so the workspace's /app/.venv works
# unchanged. The test uses only the standard library.
FROM python:3.14.11-slim-bookworm@sha256:4d84f2ac464feeb211ba2fdc3e8766446938404b01ab71b16171404119d20b85
# Meilisearch (search server stand-in; scenarios/_shared/meilisearch). The image is Alpine:
# its binary runs with the musl loader and libgcc_s copied from the same image.
COPY --from=getmeili/meilisearch:v1.60.2@sha256:b157ba34b1b66bd0a9bfe88a67b50bcd75048a33eea23d5b3a421b42de9fcc64 /bin/meilisearch /opt/meilisearch/meilisearch
COPY --from=getmeili/meilisearch:v1.60.2@sha256:b157ba34b1b66bd0a9bfe88a67b50bcd75048a33eea23d5b3a421b42de9fcc64 /lib/ld-musl-*.so.1 /lib/
COPY --from=getmeili/meilisearch:v1.60.2@sha256:b157ba34b1b66bd0a9bfe88a67b50bcd75048a33eea23d5b3a421b42de9fcc64 /usr/lib/libgcc_s.so.1 /opt/meilisearch/lib/
COPY . /tests/
WORKDIR /app
