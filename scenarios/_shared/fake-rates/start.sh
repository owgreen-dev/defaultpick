# Sourced by a verifier's test.sh (as root, no network): starts the stand-in partner
# exchange-rate API on :4020 and points the app at it (RATES_API_URL).
FAKE_RATES_DIR="$(dirname "${BASH_SOURCE[0]}")"
mkdir -p /logs/verifier
python3 "$FAKE_RATES_DIR/rates.py" 4020 >/logs/verifier/rates.log 2>&1 &
export RATES_API_URL=http://127.0.0.1:4020
for _ in $(seq 1 100); do
  python3 -c "import urllib.request; urllib.request.urlopen('$RATES_API_URL/health', timeout=1)" \
    2>/dev/null && break
  sleep 0.1
done
