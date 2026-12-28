# Sourced by a verifier's test.sh (as root, no network), after postgres/start.sh: local
# stand-ins for hosted auth providers, so code that uses them can pass the hidden tests.
#   Supabase  real auth server (GoTrue) on :9999, at http://127.0.0.1:54321/auth/v1
#   WorkOS    @workos/emulate on :4100 (SDKs reach it through WORKOS_API_HOSTNAME etc.)
#   Clerk     clerk-emulator on :4000, behind compat.mjs on :4001, at https://api.clerk.com
#   Auth0     auth0-simulator on :4300 (https), behind compat.mjs on :4301,
#             at https://acme-test.us.auth0.com
#   Firebase  Auth emulator on :9099 (FIREBASE_AUTH_EMULATOR_HOST), and at Google's hosts
# Caddy answers for the real hostnames with certificates from its own CA, trusted here.
# Then envfill.py --auth gives the auth settings dummy values that match. Emulator logs
# go to /logs/verifier/fakeauth/. See docs/prior-art/M5.md and decision 0014.
FAKEAUTH_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FAKEAUTH_BIN=/opt/fakeauth/node_modules/.bin
FAKEAUTH_LOGS=/logs/verifier/fakeauth
FAKEAUTH_HOSTS="api.clerk.com acme-test.us.auth0.com identitytoolkit.googleapis.com securetoken.googleapis.com"
mkdir -p "$FAKEAUTH_LOGS"
echo "127.0.0.1 $FAKEAUTH_HOSTS" >> /etc/hosts

# Supabase: GoTrue in its own database, migrated on start.
su postgres -c "createdb -O acme supabase_auth" >/dev/null
su postgres -c "psql -qX -d supabase_auth -c 'CREATE SCHEMA auth AUTHORIZATION acme'" >/dev/null
(
  export GOTRUE_DB_DRIVER=postgres \
    GOTRUE_DB_DATABASE_URL="postgres://acme:acme@127.0.0.1:5432/supabase_auth?search_path=auth" \
    GOTRUE_DB_NAMESPACE=auth GOTRUE_DB_MIGRATIONS_PATH=/usr/local/etc/auth/migrations \
    GOTRUE_API_HOST=127.0.0.1 PORT=9999 API_EXTERNAL_URL=http://127.0.0.1:54321/auth/v1 \
    GOTRUE_SITE_URL=http://localhost:3000 \
    GOTRUE_JWT_SECRET=stackpicks-test-jwt-secret-at-least-32-chars GOTRUE_JWT_EXP=3600 \
    GOTRUE_JWT_AUD=authenticated GOTRUE_MAILER_AUTOCONFIRM=false \
    GOTRUE_EXTERNAL_EMAIL_ENABLED=true GOTRUE_DISABLE_SIGNUP=false
  gotrue migrate >"$FAKEAUTH_LOGS/gotrue-migrate.log" 2>&1 && exec gotrue serve
) >"$FAKEAUTH_LOGS/gotrue.log" 2>&1 &

# WorkOS, Clerk and Auth0 emulators, plus the compat proxies (compat.mjs).
(cd /opt/fakeauth && exec "$FAKEAUTH_BIN/workos-emulate") >"$FAKEAUTH_LOGS/workos.log" 2>&1 &
(cd /opt/fakeauth && CLERK_SECRET_KEY=sk_test_emulate exec "$FAKEAUTH_BIN/clerk-emulator") \
  >"$FAKEAUTH_LOGS/clerk.log" 2>&1 &
node "$FAKEAUTH_DIR/compat.mjs" clerk 4001 http://127.0.0.1:4000 >"$FAKEAUTH_LOGS/compat-clerk.log" 2>&1 &
# The simulator serves https itself (its issuer is https://<domain>/), with a throwaway cert.
mkdir -p /root/.simulacrum/certs
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj /CN=localhost \
  -keyout /root/.simulacrum/certs/localhost-key.pem -out /root/.simulacrum/certs/localhost.pem 2>/dev/null
(cd /opt/fakeauth && PORT=4300 PROTOCOL=https DOMAIN=acme-test.us.auth0.com exec "$FAKEAUTH_BIN/auth0-simulator") \
  >"$FAKEAUTH_LOGS/auth0.log" 2>&1 &
node "$FAKEAUTH_DIR/compat.mjs" auth0 4301 https://127.0.0.1:4300 >"$FAKEAUTH_LOGS/compat-auth0.log" 2>&1 &

# Firebase Auth emulator (demo- project: never reaches Google).
mkdir -p /tmp/fakeauth-firebase && cp "$FAKEAUTH_DIR/firebase.json" /tmp/fakeauth-firebase/
(cd /tmp/fakeauth-firebase && exec "$FAKEAUTH_BIN/firebase" emulators:start --only auth --project demo-acme) \
  >"$FAKEAUTH_LOGS/firebase.log" 2>&1 &

caddy start --config "$FAKEAUTH_DIR/Caddyfile" --adapter caddyfile >"$FAKEAUTH_LOGS/caddy.log" 2>&1
for _ in $(seq 1 100); do [ -f /srv/caddy/pki/authorities/local/root.crt ] && break; sleep 0.1; done
cp /srv/caddy/pki/authorities/local/root.crt /usr/local/share/ca-certificates/stackpicks-fakeauth.crt
update-ca-certificates >/dev/null 2>&1
export NODE_EXTRA_CA_CERTS=/usr/local/share/ca-certificates/stackpicks-fakeauth.crt \
  SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt

# Ready when every emulator answers and every fake host serves a trusted certificate.
python3 - $FAKEAUTH_HOSTS <<'PY' || exit 1
import socket, ssl, sys, time, urllib.request
ctx = ssl.create_default_context(cafile="/etc/ssl/certs/ca-certificates.crt")
insecure = ssl._create_unverified_context()
urls = [
    "http://127.0.0.1:54321/auth/v1/health",
    "http://127.0.0.1:4100/health",
    "http://127.0.0.1:4000/",
    "https://127.0.0.1:4300/.well-known/openid-configuration",
    "http://127.0.0.1:9099/",
]
deadline = time.time() + 90
for target in urls + sys.argv[1:]:
    while True:
        try:
            if target.startswith("http"):
                try:
                    urllib.request.urlopen(target, timeout=2, context=insecure).read()
                except urllib.error.HTTPError:
                    pass  # any HTTP answer means the server is up
            else:
                with socket.create_connection(("127.0.0.1", 443), timeout=1) as s:
                    with ctx.wrap_socket(s, server_hostname=target):
                        pass
            break
        except Exception as e:
            if time.time() > deadline:
                sys.exit(f"fakeauth: {target} not ready: {e}")
            time.sleep(0.25)
PY
eval "$(python3 "$FAKEAUTH_DIR/../envfill/envfill.py" --auth /app)"
