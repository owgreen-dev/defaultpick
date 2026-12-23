# Separate verifier image. Hidden tests are baked in here and never enter the agent
# sandbox. The test is standard-library Python, shared with py-fastapi.
FROM node:26.15.1-bookworm-slim@sha256:91800df00693b328158b9ed5ed77eb28d63afdba500fed37789eed57dc17e214
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 \
 && rm -rf /var/lib/apt/lists/*
# Meilisearch (search server stand-in; scenarios/_shared/meilisearch). The image is Alpine:
# its binary runs with the musl loader and libgcc_s copied from the same image.
COPY --from=getmeili/meilisearch:v1.60.2@sha256:b157ba34b1b66bd0a9bfe88a67b50bcd75048a33eea23d5b3a421b42de9fcc64 /bin/meilisearch /opt/meilisearch/meilisearch
COPY --from=getmeili/meilisearch:v1.60.2@sha256:b157ba34b1b66bd0a9bfe88a67b50bcd75048a33eea23d5b3a421b42de9fcc64 /lib/ld-musl-*.so.1 /lib/
COPY --from=getmeili/meilisearch:v1.60.2@sha256:b157ba34b1b66bd0a9bfe88a67b50bcd75048a33eea23d5b3a421b42de9fcc64 /usr/lib/libgcc_s.so.1 /opt/meilisearch/lib/
COPY . /tests/
WORKDIR /app
