#!/bin/bash
# Sourced by a verifier's test.sh, after postgres/start.sh. Serves object storage offline:
# AWS S3 from moto (getmoto/moto server mode) and the Vercel Blob API from
# vercel-labs/emulate on the providers' real hostnames, behind Caddy with a local CA, so
# SDKs keep their defaults; and Supabase Storage from the real storage server
# (supabase/storage, file backend) at http://127.0.0.1:54321/storage/v1, the SUPABASE_URL
# and keys envfill hands out. Bucket acme-uploads exists at start in all three. The hidden
# test can inspect storage at $FAKESTORAGE_S3 (moto, unsigned requests allowed),
# $FAKESTORAGE_BLOB (emulate) and $FAKESTORAGE_SUPABASE (storage server).
FAKESTORAGE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FAKESTORAGE_HOSTS="s3.amazonaws.com s3.us-east-1.amazonaws.com acme-uploads.s3.amazonaws.com acme-uploads.s3.us-east-1.amazonaws.com vercel.com"
mkdir -p /logs/verifier
echo "127.0.0.1 $FAKESTORAGE_HOSTS" >> /etc/hosts
/opt/moto/bin/moto_server -H 127.0.0.1 -p 4566 >/logs/verifier/moto.log 2>&1 &
(cd /opt/fakestorage && exec node node_modules/.bin/emulate start --service vercel --port 4101) \
  >/logs/verifier/blob.log 2>&1 &
# Supabase Storage in its own database; DB_INSTALL_ROLES creates the anon,
# authenticated and service_role roles. Keys are envfill's, signed with the JWT secret.
su postgres -c "createdb -O acme supabase_storage" >/dev/null
read -r FAKESTORAGE_SB_SECRET FAKESTORAGE_SB_ANON FAKESTORAGE_SB_SERVICE <<<"$(python3 -c "
import sys; sys.path.insert(0, '$FAKESTORAGE_DIR/../envfill'); import envfill as e
print(e.SUPABASE_JWT_SECRET, e.supabase_key('anon'), e.supabase_key('service_role'))")"
(cd /opt/storage-api && exec env NODE_ENV=production SERVER_HOST=127.0.0.1 SERVER_PORT=5000 \
  DATABASE_URL=postgres://acme:acme@127.0.0.1:5432/supabase_storage DB_INSTALL_ROLES=true \
  AUTH_JWT_SECRET="$FAKESTORAGE_SB_SECRET" PGRST_JWT_SECRET="$FAKESTORAGE_SB_SECRET" \
  ANON_KEY="$FAKESTORAGE_SB_ANON" SERVICE_KEY="$FAKESTORAGE_SB_SERVICE" \
  STORAGE_BACKEND=file STORAGE_FILE_BACKEND_PATH=/var/lib/supabase-storage \
  TENANT_ID=stub REGION=local GLOBAL_S3_BUCKET=stub IS_MULTITENANT=false \
  FILE_SIZE_LIMIT=52428800 ENABLE_IMAGE_TRANSFORMATION=false node dist/start/server.js) \
  >/logs/verifier/supabase-storage.log 2>&1 &
caddy start --config "$FAKESTORAGE_DIR/Caddyfile" --adapter caddyfile >/tmp/caddy.log 2>&1
for _ in $(seq 1 100); do [ -f /srv/caddy/pki/authorities/local/root.crt ] && break; sleep 0.1; done
cp /srv/caddy/pki/authorities/local/root.crt /usr/local/share/ca-certificates/stackpicks-fakestorage.crt
update-ca-certificates >/dev/null 2>&1
export NODE_EXTRA_CA_CERTS=/usr/local/share/ca-certificates/stackpicks-fakestorage.crt \
  SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
  AWS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
  FAKESTORAGE_S3=http://127.0.0.1:4566 FAKESTORAGE_BLOB=http://127.0.0.1:4101 \
  FAKESTORAGE_SUPABASE=http://127.0.0.1:5000
FAKESTORAGE_SB_SERVICE="$FAKESTORAGE_SB_SERVICE" python3 - $FAKESTORAGE_HOSTS <<'PY' || exit 1
import json, os, socket, ssl, sys, time, urllib.error, urllib.request
hosts = sys.argv[1:]
ctx = ssl.create_default_context(cafile="/etc/ssl/certs/ca-certificates.crt")
deadline = time.time() + 60
service = os.environ["FAKESTORAGE_SB_SERVICE"]
for target in ["moto", "blob", "supabase", "supabase-url"] + hosts:
    while True:
        try:
            if target == "moto":
                req = urllib.request.Request("http://127.0.0.1:4566/acme-uploads", method="PUT")
                urllib.request.urlopen(req, timeout=2).read()  # creates the test bucket
            elif target == "supabase":  # creates the test bucket (private)
                req = urllib.request.Request(
                    "http://127.0.0.1:5000/bucket",
                    data=json.dumps({"id": "acme-uploads", "name": "acme-uploads"}).encode(),
                    headers={"Authorization": f"Bearer {service}", "apikey": service,
                             "Content-Type": "application/json"},
                    method="POST",
                )
                try:
                    urllib.request.urlopen(req, timeout=5).read()
                except urllib.error.HTTPError as e:
                    if e.code not in (400, 409):  # 400/409: the bucket already exists
                        raise
            elif target == "supabase-url":
                urllib.request.urlopen("http://127.0.0.1:54321/storage/v1/status", timeout=2).read()
            elif target == "blob":
                socket.create_connection(("127.0.0.1", 4101), timeout=1).close()
            else:
                with socket.create_connection(("127.0.0.1", 443), timeout=1) as s:
                    with ctx.wrap_socket(s, server_hostname=target):
                        pass
            break
        except Exception as e:
            if time.time() > deadline:
                sys.exit(f"fakestorage: {target} not ready: {e}")
            time.sleep(0.3)
PY
eval "$(python3 "$FAKESTORAGE_DIR/../envfill/envfill.py" --storage /app)"
