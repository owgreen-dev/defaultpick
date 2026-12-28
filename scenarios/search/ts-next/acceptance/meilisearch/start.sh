#!/bin/bash
# Sourced by a verifier's test.sh (as root, no network): a real Meilisearch server
# (getmeili/meilisearch v1.60.2) on http://127.0.0.1:7700 with an empty database and the
# master key envfill hands out, so code that indexes on demand and searches through the
# official SDKs can pass. The image's binary is built for musl; the verifier image copies
# in its musl loader and libgcc_s. Then envfill gives MEILI_HOST, MEILI_MASTER_KEY etc.
# their values. Log: /logs/verifier/meilisearch.log.
MEILI_START_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p /logs/verifier
MEILI_START_KEY="$(python3 -c "import sys; sys.path.insert(0, '$MEILI_START_DIR/../envfill'); import envfill; print(envfill.MEILI_MASTER_KEY)")"
(cd /tmp && exec "$(ls /lib/ld-musl-*.so.1)" --library-path /opt/meilisearch/lib \
  /opt/meilisearch/meilisearch --http-addr 127.0.0.1:7700 --master-key "$MEILI_START_KEY" \
  --env production --no-analytics --db-path /tmp/meili-data) >/logs/verifier/meilisearch.log 2>&1 &
python3 - <<'PY' || exit 1
import sys, time, urllib.request
deadline = time.time() + 60
while True:
    try:
        urllib.request.urlopen("http://127.0.0.1:7700/health", timeout=2).read()
        break
    except Exception as e:
        if time.time() > deadline:
            sys.exit(f"meilisearch not ready: {e}")
        time.sleep(0.2)
PY
eval "$(python3 "$MEILI_START_DIR/../envfill/envfill.py" /app)"
