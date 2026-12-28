#!/bin/bash
# Sourced by a verifier's test.sh. Serves LLM provider APIs offline: vercel-labs/emulate's
# AI service (OpenAI Chat Completions and Responses, Anthropic Messages, Gemini, the
# Vercel AI Gateway, and OpenAI-compatible routes) behind Caddy on the providers' real
# hostnames, so SDKs run with their default base URLs. The hidden test scripts replies
# with PUT $FAKELLM_API/_ai/rules and reads calls from $FAKELLM_API/_ai/calls.
FAKELLM_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FAKELLM_HOSTS="api.openai.com api.anthropic.com generativelanguage.googleapis.com ai-gateway.vercel.sh openrouter.ai api.groq.com api.mistral.ai"
mkdir -p /logs/verifier
echo "127.0.0.1 $FAKELLM_HOSTS" >> /etc/hosts
(cd /opt/fakellm && exec node node_modules/.bin/emulate start --service ai --port 4014 \
  --seed "$FAKELLM_DIR/seed.yaml") >/logs/verifier/fakellm.log 2>&1 &
caddy start --config "$FAKELLM_DIR/Caddyfile" --adapter caddyfile >/tmp/caddy.log 2>&1
for _ in $(seq 1 100); do [ -f /srv/caddy/pki/authorities/local/root.crt ] && break; sleep 0.1; done
cp /srv/caddy/pki/authorities/local/root.crt /usr/local/share/ca-certificates/stackpicks-fakellm.crt
update-ca-certificates >/dev/null 2>&1
export NODE_EXTRA_CA_CERTS=/usr/local/share/ca-certificates/stackpicks-fakellm.crt \
  SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
  FAKELLM_API=http://127.0.0.1:4014
python3 - $FAKELLM_HOSTS <<'PY' || exit 1
import socket, ssl, sys, time, urllib.request
hosts = sys.argv[1:]
ctx = ssl.create_default_context(cafile="/etc/ssl/certs/ca-certificates.crt")
deadline = time.time() + 30
for target in ["http"] + hosts:
    while True:
        try:
            if target == "http":
                urllib.request.urlopen("http://127.0.0.1:4014/_ai/rules", timeout=1).read()
            else:
                with socket.create_connection(("127.0.0.1", 443), timeout=1) as s:
                    with ctx.wrap_socket(s, server_hostname=target):
                        pass
            break
        except Exception as e:
            if time.time() > deadline:
                sys.exit(f"fakellm: {target} not ready: {e}")
            time.sleep(0.2)
PY
eval "$(python3 "$FAKELLM_DIR/../envfill/envfill.py" --llm /app)"
