#!/bin/bash
# Sourced by a verifier's test.sh (as root, no network). A LaunchDarkly stand-in: the
# official Relay Proxy (launchdarkly/ld-relay, Apache-2.0) in offline mode, serving the
# new-checkout flag from make_archive.py, behind Caddy on LaunchDarkly's real hostnames
# with a local CA, so the SDKs keep their default URLs. The CA goes into the system
# store, NODE_EXTRA_CA_CERTS and the certifi bundles in /app (the LaunchDarkly Python SDK
# always uses certifi's bundle). Then envfill gives LAUNCHDARKLY_SDK_KEY etc. the
# environment's SDK key. Relay's log goes to /logs/verifier/relay.log.
FAKEFLAGS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FAKEFLAGS_HOSTS="stream.launchdarkly.com sdk.launchdarkly.com events.launchdarkly.com clientstream.launchdarkly.com app.launchdarkly.com"
mkdir -p /logs/verifier
echo "127.0.0.1 $FAKEFLAGS_HOSTS" >> /etc/hosts
python3 "$FAKEFLAGS_DIR/make_archive.py" /tmp/ld-offline.tar.gz
FILE_DATA_SOURCE=/tmp/ld-offline.tar.gz PORT=8030 ld-relay --allow-missing-file --from-env \
  >/logs/verifier/relay.log 2>&1 &
caddy start --config "$FAKEFLAGS_DIR/Caddyfile" --adapter caddyfile >/tmp/caddy.log 2>&1
for _ in $(seq 1 100); do [ -f /srv/caddy/pki/authorities/local/root.crt ] && break; sleep 0.1; done
FAKEFLAGS_CA=/usr/local/share/ca-certificates/stackpicks-fakeflags.crt
cp /srv/caddy/pki/authorities/local/root.crt "$FAKEFLAGS_CA"
update-ca-certificates >/dev/null 2>&1
find /app -path /app/node_modules -prune -o -path '*/certifi/cacert.pem' -print 2>/dev/null |
  while read -r f; do cat "$FAKEFLAGS_CA" >> "$f"; done
export NODE_EXTRA_CA_CERTS="$FAKEFLAGS_CA" \
  SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
python3 - $FAKEFLAGS_HOSTS <<'PY' || exit 1
import json, socket, ssl, sys, time, urllib.request
ctx = ssl.create_default_context(cafile="/etc/ssl/certs/ca-certificates.crt")
deadline = time.time() + 60
for target in ["relay"] + sys.argv[1:]:
    while True:
        try:
            if target == "relay":
                with urllib.request.urlopen("http://127.0.0.1:8030/status", timeout=2) as r:
                    status = json.load(r)["status"]
                    if status != "healthy":
                        raise RuntimeError(f"relay status {status}")
            else:
                with socket.create_connection(("127.0.0.1", 443), timeout=1) as s:
                    with ctx.wrap_socket(s, server_hostname=target):
                        pass
            break
        except Exception as e:
            if time.time() > deadline:
                sys.exit(f"fakeflags: {target} not ready: {e}")
            time.sleep(0.3)
PY
eval "$(python3 "$FAKEFLAGS_DIR/../envfill/envfill.py" /app)"
