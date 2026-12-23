# Sourced by a verifier's test.sh (as root, no network): starts the stand-in pricing
# service on :4010 and points the app at it (PRICING_API_URL).
FAKE_PRICING_DIR="$(dirname "${BASH_SOURCE[0]}")"
python3 "$FAKE_PRICING_DIR/pricing.py" 4010 >/logs/verifier/pricing.log 2>&1 &
export PRICING_API_URL=http://127.0.0.1:4010
for _ in $(seq 1 100); do
  python3 -c "import urllib.request; urllib.request.urlopen('$PRICING_API_URL/health', timeout=1)" \
    2>/dev/null && break
  sleep 0.1
done
