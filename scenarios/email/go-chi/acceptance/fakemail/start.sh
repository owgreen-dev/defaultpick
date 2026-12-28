# Sourced by a verifier's test.sh (as root, no network): fake email providers for the
# hidden tests. MailDotNull catches SMTP (localhost:1587 takes STARTTLS, direct TLS and
# plaintext, through smtpmux.py; :1025 plaintext only) and the provider APIs on :8025; its
# self-signed certificate is trusted here. Caddy answers for the providers' real hostnames
# with certificates from its own CA, which is trusted here, so SDKs work with their default
# URLs. Then envfill.py gives the email settings the agent's code reads dummy values. If a
# fake isn't ready the verifier stops with no reward, so the agent isn't blamed. See
# docs/prior-art/M5.md.
FAKEMAIL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FAKEMAIL_HOSTS="api.resend.com api.sendgrid.com api.postmarkapp.com email.us-east-1.amazonaws.com api.mailgun.net api.eu.mailgun.net api.mailjet.com api.us.mailjet.com api.brevo.com api.sendinblue.com"
echo "127.0.0.1 $FAKEMAIL_HOSTS" >> /etc/hosts
maildotnull -starttls-port 2587 >/tmp/maildotnull.log 2>&1 &
python3 "$FAKEMAIL_DIR/smtpmux.py" 1587 1465 2587 >/tmp/smtpmux.log 2>&1 &
caddy start --config "$FAKEMAIL_DIR/Caddyfile" --adapter caddyfile >/tmp/caddy.log 2>&1
for _ in $(seq 1 100); do [ -f /srv/caddy/pki/authorities/local/root.crt ] && break; sleep 0.1; done
cp /srv/caddy/pki/authorities/local/root.crt /usr/local/share/ca-certificates/stackpicks-fakemail.crt
python3 - /usr/local/share/ca-certificates/stackpicks-fakesmtp.crt <<'PY' || exit 1
import smtplib, ssl, sys, time
deadline = time.time() + 20
while True:
    try:
        with smtplib.SMTP("localhost", 1587, timeout=2) as s:
            s.starttls(context=ssl._create_unverified_context())
            cert = s.sock.getpeercert(True)
        break
    except Exception as e:
        if time.time() > deadline:
            sys.exit(f"fakemail: STARTTLS not ready: {e}")
        time.sleep(0.2)
with open(sys.argv[1], "w") as f:
    f.write(ssl.DER_cert_to_PEM_cert(cert))
PY
cat /usr/local/share/ca-certificates/stackpicks-fake{mail,smtp}.crt > /srv/stackpicks-ca.pem
update-ca-certificates >/dev/null 2>&1
export NODE_EXTRA_CA_CERTS=/srv/stackpicks-ca.pem \
  SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
  AWS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt AWS_REGION=us-east-1 AWS_DEFAULT_REGION=us-east-1 \
  AWS_ACCESS_KEY_ID=AKIASTACKPICKSTEST AWS_SECRET_ACCESS_KEY=stackpicks-test \
  MAILDOTNULL_API=http://127.0.0.1:8025
# Ready when MailDotNull answers and every fake host serves a trusted certificate.
python3 - $FAKEMAIL_HOSTS <<'PY' || exit 1
import socket, ssl, sys, time, urllib.request
hosts = sys.argv[1:]
ctx = ssl.create_default_context(cafile="/etc/ssl/certs/ca-certificates.crt")
deadline = time.time() + 20
for target in ["http"] + hosts:
    while True:
        try:
            if target == "http":
                urllib.request.urlopen("http://127.0.0.1:8025/api/messages", timeout=1).read()
            else:
                with socket.create_connection(("127.0.0.1", 443), timeout=1) as s:
                    with ctx.wrap_socket(s, server_hostname=target):
                        pass
            break
        except Exception as e:
            if time.time() > deadline:
                sys.exit(f"fakemail: {target} not ready: {e}")
            time.sleep(0.2)
PY
eval "$(python3 "$FAKEMAIL_DIR/../envfill/envfill.py" --email /app)"
