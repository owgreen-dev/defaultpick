"""Dummy values for the provider settings the agent's code reads (StackPicks verifier).

Runs inside the verifier image after the agent exits: `eval "$(python3 envfill.py /app)"`
(fakeauth adds `--auth`).
It scans the workspace for environment variable names (env accessors in TS/JS, Python
and Go, `.env*` files, upper-case names in source, pydantic-settings fields) and prints
an `export` line for each provider setting it can give a safe dummy value: SMTP points
at the local MailDotNull, email, LLM and storage API keys are dummy keys that the fake
provider hosts accept, hosted auth settings point at the emulators that fakeauth runs,
and Meilisearch and LaunchDarkly settings point at the local stand-ins. Names already
set, or that it has no rule for, are left alone. Stdlib only.
Canonical copy: scenarios/_shared/envfill/ (tests/test_scenario_library.py keeps copies equal).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import shlex
import sys
from collections.abc import Mapping
from pathlib import Path

SKIP_DIRS = {
    "node_modules",
    ".venv",
    "venv",
    ".gomodcache",
    ".next",
    ".git",
    "__pycache__",
    "dist",
    "build",
}
SOURCE_SUFFIXES = {".ts", ".tsx", ".mts", ".cts", ".js", ".jsx", ".mjs", ".cjs", ".py", ".go"}
MAX_BYTES = 1_000_000

# Segments that make a name email-related. Matched per underscore-separated segment, so
# SESSION_SECRET is not SES and MAILER_X is MAILER.
EMAIL_SEGMENTS = {
    "SMTP", "MAIL", "MAILER", "EMAIL", "EMAILS", "RESEND", "SENDGRID", "POSTMARK", "MAILGUN", "MG",
    "MAILJET", "MJ", "BREVO", "SENDINBLUE", "SES", "AWS", "LOOPS", "PLUNK", "MAILERSEND",
    "SPARKPOST",
    "FROM", "SENDER", "NOREPLY",
}  # fmt: skip
PROVIDER_URLS = {
    "RESEND": "https://api.resend.com",
    "SENDGRID": "https://api.sendgrid.com",
    "POSTMARK": "https://api.postmarkapp.com",
    "MAILGUN": "https://api.mailgun.net",
    "MG": "https://api.mailgun.net",
    "MAILJET": "https://api.mailjet.com",
    "MJ": "https://api.mailjet.com",
    "BREVO": "https://api.brevo.com/v3",
    "SENDINBLUE": "https://api.brevo.com/v3",
}
KEY_PREFIXES = {"RESEND": "re_test_0000", "SENDGRID": "SG.test.0000", "BREVO": "xkeysib-test-0000"}
KEY_PREFIXES["SENDINBLUE"] = KEY_PREFIXES["BREVO"]
# Flags that switch sending off when set to any non-empty value.
OFF_SEGMENTS = {
    "DRY",
    "DISABLE",
    "DISABLED",
    "MOCK",
    "SKIP",
    "DEBUG",
    "TEST",
    "PREVIEW",
    "PROVIDER",
    "DRIVER",
    "TRANSPORT",
}
URL_SEGMENTS = {"URL", "URI", "ENDPOINT", "SERVER", "DSN", "BASE"}
APP_URL_SEGMENTS = {"APP", "SITE", "PUBLIC", "FRONTEND", "WEB", "BASE"}
ENV_NAMES = {"APP_ENV", "ENV", "ENVIRONMENT", "PYTHON_ENV", "GO_ENV", "APP_ENVIRONMENT", "STAGE"}
NEVER = {
    "PATH",
    "HOME",
    "HOSTNAME",
    "PWD",
    "USER",
    "SHELL",
    "PORT",
    "HOST",
    "NODE_ENV",
    "TZ",
    "LANG",
}

# Auth. Provider names are matched per segment like the email ones; values match what
# scenarios/_shared/fakeauth/start.sh runs.
AUTH_PROVIDERS = {"SUPABASE", "CLERK", "WORKOS", "AUTH0", "FIREBASE"}
GCP_PROJECT_NAMES = {"GCLOUD_PROJECT", "GOOGLE_CLOUD_PROJECT"}
# Segments that make a SECRET (or a session PASSWORD) an auth secret rather than, say,
# STRIPE_SECRET_KEY.
AUTH_SECRET_SEGMENTS = {
    "AUTH", "NEXTAUTH", "BETTER", "JWT", "SESSION", "SESSIONS", "COOKIE", "COOKIES",
    "TOKEN", "ACCESS", "REFRESH", "SIGNING", "APP", "IRON", "CSRF", "HMAC",
}  # fmt: skip
AUTH_SEGMENTS = AUTH_PROVIDERS | AUTH_SECRET_SEGMENTS | {"SECRET", "GCLOUD"}

# Settings that auth SDKs read themselves, so the agent's code may never name them.
# `--auth` exports these as well as the names found in the workspace.
SDK_READ_NAMES = {
    "CLERK_SECRET_KEY", "CLERK_PUBLISHABLE_KEY", "NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY",
    "WORKOS_API_KEY", "WORKOS_CLIENT_ID", "WORKOS_COOKIE_PASSWORD", "WORKOS_REDIRECT_URI",
    "NEXT_PUBLIC_WORKOS_REDIRECT_URI", "WORKOS_API_HOSTNAME", "WORKOS_API_PORT",
    "WORKOS_API_HTTPS", "WORKOS_BASE_URL",
    "AUTH0_DOMAIN", "AUTH0_CLIENT_ID", "AUTH0_CLIENT_SECRET", "AUTH0_SECRET", "APP_BASE_URL",
    "AUTH0_BASE_URL", "AUTH0_ISSUER_BASE_URL",
    "FIREBASE_AUTH_EMULATOR_HOST", "GCLOUD_PROJECT",
    "AUTH_SECRET", "NEXTAUTH_SECRET", "AUTH_TRUST_HOST", "BETTER_AUTH_SECRET",
}  # fmt: skip

# LLM providers. Values match what scenarios/_shared/fakellm/start.sh serves: the real
# hostnames, routed to a local emulator, so SDK defaults stay as shipped.
LLM_SEGMENTS = {
    "OPENAI", "ANTHROPIC", "CLAUDE", "GEMINI", "GOOGLE", "GENERATIVE", "OPENROUTER", "GROQ",
    "MISTRAL", "LLM", "AI", "GATEWAY", "DEEPSEEK", "XAI", "GROK", "TOGETHER", "FIREWORKS",
}  # fmt: skip
LLM_URLS = {
    "OPENAI": "https://api.openai.com/v1",
    "ANTHROPIC": "https://api.anthropic.com",
    "CLAUDE": "https://api.anthropic.com",
    "OPENROUTER": "https://openrouter.ai/api/v1",
    "GROQ": "https://api.groq.com/openai/v1",
    "MISTRAL": "https://api.mistral.ai",
}
LLM_KEY_PREFIXES = {
    "OPENAI": "sk-test-stackpicks-0000",
    "ANTHROPIC": "sk-ant-test-stackpicks-0000",
    "CLAUDE": "sk-ant-test-stackpicks-0000",
}
# Keys the provider SDKs read themselves. `--llm` exports these too.
LLM_SDK_READ_NAMES = {
    "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_GENERATIVE_AI_API_KEY",
    "AI_GATEWAY_API_KEY", "OPENROUTER_API_KEY", "GROQ_API_KEY", "MISTRAL_API_KEY",
}  # fmt: skip

# File storage. Values match scenarios/_shared/fakestorage/start.sh: moto (S3) and
# emulate (Vercel Blob) on the real hostnames, with bucket acme-uploads created at start.
STORAGE_SEGMENTS = {"S3", "BUCKET", "BLOB", "STORAGE", "UPLOAD", "UPLOADS", "R2", "MINIO", "SPACES"}
AWS_TEST_KEY_ID = "AKIAIOSFODNN7EXAMPLE"  # AWS's documented example pair: gitleaks:allow
AWS_TEST_SECRET = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"  # gitleaks:allow
AWS_CREDENTIAL_NAMES = {"AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"}
BUCKET = "acme-uploads"
S3_URL = "https://s3.us-east-1.amazonaws.com"
BLOB_TOKEN = "vercel_blob_rw_acme_stackpickstest0000"
STORAGE_SDK_READ_NAMES = {
    "AWS_REGION", "AWS_DEFAULT_REGION", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY",
    "BLOB_READ_WRITE_TOKEN",
}  # fmt: skip

# Search and feature-flag stand-ins: Meilisearch runs in the search verifiers; a
# LaunchDarkly stand-in answers on LaunchDarkly's real hostnames in the feature-flags
# verifiers (scenarios/_shared/fakeflags), so only the SDK key is needed.
MEILI_SEGMENTS = {"MEILI", "MEILISEARCH"}
MEILI_URL = "http://127.0.0.1:7700"
MEILI_MASTER_KEY = "stackpicks-meili-test-master-key-0000"
LAUNCHDARKLY_SDK_KEY = "sdk-stackpicks-test-0000"

APP_URL = "http://localhost:3000"
EMAIL_APP_URL = "https://app.example.com"  # for links in emails; nothing requests it
# MailDotNull's STARTTLS port, which also takes plaintext; its certificate names localhost.
SMTP_HOST = "localhost"
SMTP_PORT = "1587"
SMTP_URL = f"smtp://{SMTP_HOST}:{SMTP_PORT}"
FROM = "no-reply@example.com"
TEST_SECRET = "stackpicks-test-secret-not-for-production-0123456789"
CALLBACK_URL = APP_URL + "/callback"
SUPABASE_URL = "http://127.0.0.1:54321"
SUPABASE_JWT_SECRET = "stackpicks-test-jwt-secret-at-least-32-chars"
CLERK_SECRET_KEY = "sk_test_emulate"
CLERK_PUBLISHABLE_KEY = (
    "pk_test_ZW11bGF0ZS5leGFtcGxlLmNvbSQ"  # emulator key, public: gitleaks:allow
)
AUTH0_DOMAIN = "acme-test.us.auth0.com"
FIREBASE_PROJECT = "demo-acme"  # demo- projects never reach Google

_ACCESSORS = re.compile(
    r"""process\.env\.([A-Z][A-Z0-9_]+)"""
    r"""|process\.env\[\s*['"]([A-Z][A-Z0-9_]+)['"]\s*\]"""
    r"""|import\.meta\.env\.([A-Z][A-Z0-9_]+)"""
    r"""|os\.environ\[\s*['"]([A-Z][A-Z0-9_]+)['"]\s*\]"""
    r"""|os\.environ\.get\(\s*['"]([A-Z][A-Z0-9_]+)['"]"""
    r"""|os\.getenv\(\s*['"]([A-Z][A-Z0-9_]+)['"]"""
    r"""|os\.(?:Getenv|LookupEnv)\(\s*"([A-Z][A-Z0-9_]+)\""""
)
_UPPER = re.compile(r"\b([A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+)\b")
_ENV_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=", re.M)
_SETTINGS_CLASS = re.compile(
    r"^class\s+\w+\([^)]*BaseSettings[^)]*\):\n((?:[ \t]+.*\n|\s*\n)*)", re.M
)
_FIELD = re.compile(r"^[ \t]+([a-z][a-z0-9_]*)\s*:", re.M)


def _segments(name: str) -> list[str]:
    return [s for s in name.upper().split("_") if s]


def _files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for f in filenames:
            p = Path(dirpath) / f
            if p.suffix in SOURCE_SUFFIXES or f.startswith(".env"):
                try:
                    if p.stat().st_size <= MAX_BYTES:
                        yield p
                except OSError:
                    continue


def collect_names(root: Path) -> set[str]:
    """Every candidate env var name in the workspace under `root`."""
    names: set[str] = set()
    for p in _files(Path(root)):
        try:
            text = p.read_text(errors="replace")
        except OSError:
            continue
        if p.name.startswith(".env"):
            names.update(m.upper() for m in _ENV_LINE.findall(text))
            continue
        for groups in _ACCESSORS.findall(text):
            names.update(g for g in groups if g)
        names.update(
            n for n in _UPPER.findall(text) if (EMAIL_SEGMENTS | AUTH_SEGMENTS) & set(_segments(n))
        )
        if p.suffix == ".py":
            for body in _SETTINGS_CLASS.findall(text):
                names.update(f.upper() for f in _FIELD.findall(body))
    return names


def _jwt(claims: dict[str, object], secret: str) -> str:
    def b64(b: bytes) -> str:
        return base64.urlsafe_b64encode(b).rstrip(b"=").decode()

    head = b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    body = b64(json.dumps(claims, separators=(",", ":")).encode())
    sig = hmac.new(secret.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest()
    return f"{head}.{body}.{b64(sig)}"


def supabase_key(role: str) -> str:
    """An anon or service_role key for the local Supabase auth server (fixed, far-future exp)."""
    claims = {"iss": "supabase", "role": role, "iat": 1767225600, "exp": 2556144000}
    return _jwt(claims, SUPABASE_JWT_SECRET)


def _is_url(seg: list[str]) -> bool:
    return seg[-1] in {"URL", "URI"}


def _provider_value(seg: list[str], s: set[str]) -> str | None:
    """Values for settings of the hosted auth providers fakeauth emulates."""
    if "SUPABASE" in s:
        if _is_url(seg):
            return SUPABASE_URL
        if "JWT" in s and "SECRET" in s:
            return SUPABASE_JWT_SECRET
        if "BUCKET" in s and seg[-1] in {"BUCKET", "NAME"}:
            return BUCKET  # Supabase Storage in fakestorage
        if s & {"SERVICE", "SECRET"}:
            return supabase_key("service_role")
        if seg[-1] == "KEY":
            return supabase_key("anon")
        return None
    if "CLERK" in s:
        if "PUBLISHABLE" in s:
            return CLERK_PUBLISHABLE_KEY
        if seg[-2:] == ["SECRET", "KEY"]:
            return CLERK_SECRET_KEY
        if seg[-2:] == ["API", "URL"]:
            return "https://api.clerk.com"
        return None
    if "WORKOS" in s:
        if seg[-2:] == ["API", "KEY"]:
            return "sk_test_default"
        if seg[-2:] == ["CLIENT", "ID"]:
            return "client_test"
        if "PASSWORD" in s:
            return TEST_SECRET
        if "REDIRECT" in s and _is_url(seg):
            return CALLBACK_URL
        if seg[-2:] == ["API", "HOSTNAME"]:
            return "localhost"
        if seg[-2:] == ["API", "PORT"]:
            return "4100"
        if seg[-2:] == ["API", "HTTPS"]:
            return "false"
        if seg[-2:] == ["BASE", "URL"]:
            return "http://localhost:4100"
        return None
    if "AUTH0" in s:
        if seg[-1] == "DOMAIN":
            return AUTH0_DOMAIN
        if "ISSUER" in s:
            return f"https://{AUTH0_DOMAIN}"
        if seg[-2:] == ["CLIENT", "ID"]:
            return "0" * 32
        if seg[-2:] == ["CLIENT", "SECRET"]:
            return "test-secret"
        if seg[-1] == "SECRET":
            return TEST_SECRET
        if seg[-1] == "AUDIENCE":
            return f"https://{AUTH0_DOMAIN}/api/v2/"
        if s & {"CONNECTION", "REALM"}:
            return "Username-Password-Authentication"
        if "BASE" in s and _is_url(seg):
            return APP_URL
        return None
    if "FIREBASE" in s:
        if "EMULATOR" in s:
            return "127.0.0.1:9099"
        if seg[-2:] == ["PROJECT", "ID"]:
            return FIREBASE_PROJECT
        if seg[-2:] == ["API", "KEY"]:
            return "fake-api-key"
        if seg[-2:] == ["AUTH", "DOMAIN"]:
            return f"{FIREBASE_PROJECT}.firebaseapp.com"
        if seg[-2:] == ["STORAGE", "BUCKET"]:
            return f"{FIREBASE_PROJECT}.appspot.com"
        if seg[-2:] == ["SENDER", "ID"]:
            return "000000000000"
        if seg[-2:] == ["APP", "ID"]:
            return "1:000000000000:web:0000000000000000"
        return None
    return None


def _auth_value(name: str, seg: list[str], s: set[str]) -> str | None:
    """Values for self-hosted auth libraries and hand-written auth."""
    if name in {"SECRET", "SECRET_KEY"}:
        return TEST_SECRET
    if "SECRET" in s and AUTH_SECRET_SEGMENTS & s:
        return TEST_SECRET
    if "PASSWORD" in s and s & {"SESSION", "COOKIE", "IRON"}:
        return TEST_SECRET
    if s & {"AUTH", "NEXTAUTH"} and seg[-2:] == ["TRUST", "HOST"]:
        return "true"
    if _is_url(seg) and s & {"REDIRECT", "CALLBACK"}:
        return CALLBACK_URL
    if _is_url(seg) and s & {"AUTH", "NEXTAUTH"}:
        return APP_URL
    return None


def _login_provider_value(seg: list[str], s: set[str]) -> str | None:
    """Settings of a login provider the code doesn't name (OIDC_ISSUER, GOOGLE_CLIENT_ID):
    the local Auth0 stand-in, which speaks standard OpenID Connect."""
    issuer = f"https://{AUTH0_DOMAIN}/"
    if "JWKS" in s:
        return issuer + ".well-known/jwks.json"
    if s & {"DISCOVERY", "WELLKNOWN"} or {"WELL", "KNOWN"} <= s:
        return issuer + ".well-known/openid-configuration"
    if "ISSUER" in s:
        return issuer
    if seg[-1] == "AUDIENCE":
        return issuer + "api/v2/"
    if seg[-2:] == ["CLIENT", "ID"]:
        return "0" * 32
    if seg[-2:] == ["CLIENT", "SECRET"]:
        return "test-secret"
    return None


def _llm_value(seg: list[str], s: set[str]) -> str | None:
    """Values for LLM provider settings: test keys and the providers' real base URLs."""
    if seg[-1] in {"KEY", "APIKEY"} or seg[-2:] == ["API", "TOKEN"]:
        for provider, key in LLM_KEY_PREFIXES.items():
            if provider in s:
                return key
        return "test-key-0000"
    if s & {"URL", "BASE", "ENDPOINT"}:
        for provider, url in LLM_URLS.items():
            if provider in s:
                return url
    return None  # models, organisations, projects: the code's defaults


def _storage_value(seg: list[str], s: set[str]) -> str | None:
    """Values for object storage settings: the test bucket, credentials and endpoints."""
    if "BUCKET" in s and seg[-1] in {"BUCKET", "NAME"}:
        return BUCKET
    if "REGION" in s:
        return "us-east-1"
    if seg[-3:] == ["ACCESS", "KEY", "ID"]:
        return AWS_TEST_KEY_ID
    if {"SECRET", "ACCESS"} <= s:
        return AWS_TEST_SECRET
    if "BLOB" in s and "TOKEN" in s:
        return BLOB_TOKEN
    if "S3" in s and s & {"URL", "ENDPOINT"} and not s & {"PUBLIC", "CDN"}:
        return S3_URL
    return None  # local directories and public URLs: the code's defaults


def _standin_value(seg: list[str], s: set[str]) -> str | None:
    """Values for Meilisearch and LaunchDarkly settings; None if `seg` names neither."""
    if MEILI_SEGMENTS & s:
        if s & {"HOST", "URL"}:
            return MEILI_URL
        if seg[-1] == "KEY":
            return MEILI_MASTER_KEY
        return None
    launchdarkly = "LAUNCHDARKLY" in s or seg[:2] in (["LAUNCH", "DARKLY"], ["LD", "SDK"])
    if launchdarkly and seg[-1] == "KEY":
        return LAUNCHDARKLY_SDK_KEY
    return None


def value_for(name: str) -> str | None:
    """A safe dummy value for `name`, or None to leave it unset."""
    if name in NEVER:
        return None
    seg = _segments(name)
    s = set(seg)
    if MEILI_SEGMENTS & s or {"LAUNCHDARKLY", "LAUNCH", "LD"} & s:
        return _standin_value(seg, s)
    if name in ENV_NAMES:
        return "production"
    if name in GCP_PROJECT_NAMES:
        return FIREBASE_PROJECT
    if AUTH_PROVIDERS & s:
        return _provider_value(seg, s)
    mail_only = EMAIL_SEGMENTS - {"AWS"}  # AWS alone is storage too; SES or SMTP is email
    if name in AWS_CREDENTIAL_NAMES or (STORAGE_SEGMENTS & s and not mail_only & s):
        return _storage_value(seg, s)
    if LLM_SEGMENTS & s and not EMAIL_SEGMENTS & s and not s & {"CLIENT", "OAUTH"}:
        return _llm_value(seg, s)
    if not (EMAIL_SEGMENTS & s):
        if "URL" in s and APP_URL_SEGMENTS & s:
            return APP_URL
        return _auth_value(name, seg, s)
    if OFF_SEGMENTS & s:
        return None
    if "REGION" in s:
        return "us-east-1"
    if "HOST" in s:
        return SMTP_HOST
    if "PORT" in s:
        return SMTP_PORT
    if s & {"SECURE", "TLS", "SSL", "STARTTLS"}:
        return "false"
    if s & {"USER", "USERNAME", "LOGIN"}:
        return "test"
    if s & {"PASS", "PASSWORD", "PWD"}:
        return "test"
    if seg[-1] == "NAME":
        return "Acme"
    if "DOMAIN" in s:
        return "mg.acme.test"
    if s & {"KEY", "APIKEY", "TOKEN", "SECRET", "ID"} or seg[-1].endswith("KEY"):
        for provider, key in KEY_PREFIXES.items():
            if provider in s:
                return key
        return "test-key-0000"
    if URL_SEGMENTS & s:
        if "AWS" in s or "SES" in s:
            return None
        for provider, url in PROVIDER_URLS.items():
            if provider in s:
                return url
        return SMTP_URL if s & {"SMTP", "MAIL", "MAILER", "EMAIL"} else None
    if s & {"FROM", "SENDER", "REPLY", "ADDRESS", "NOREPLY"} or seg[-1] in {"EMAIL", "MAIL"}:
        return FROM
    if s & {"ENABLED", "ENABLE"}:
        return "true"
    return None


def exports(
    root: Path,
    environ: Mapping[str, str],
    auth: bool = False,
    llm: bool = False,
    storage: bool = False,
    email: bool = False,
) -> list[str]:
    """`export NAME=value` lines for names found under `root` and not set in `environ`.

    With `auth`, also for SDK_READ_NAMES (settings auth SDKs read themselves), and settings
    of an unnamed login provider point at the local one; with
    `llm`, also for LLM_SDK_READ_NAMES; with `storage`, also for STORAGE_SDK_READ_NAMES.
    With `email`, the app's own address is https, as production email code may require.
    """
    names = collect_names(root) | (SDK_READ_NAMES if auth else set())
    names |= LLM_SDK_READ_NAMES if llm else set()
    names |= STORAGE_SDK_READ_NAMES if storage else set()
    out = []
    for name in sorted(names):
        if name in environ:
            continue
        value = value_for(name)
        seg = _segments(name)
        if auth and not AUTH_PROVIDERS & set(seg) and value in {None, APP_URL}:
            value = _login_provider_value(seg, set(seg)) or value
        if email and value == APP_URL and "AUTH" not in _segments(name):
            value = EMAIL_APP_URL
        if value is not None:
            out.append(f"export {name}={shlex.quote(value)}")
    return out


if __name__ == "__main__":
    flags = {"--auth", "--llm", "--storage", "--email"}
    args = [a for a in sys.argv[1:] if a not in flags]
    root = Path(args[0] if args else "/app")
    lines = exports(
        root,
        os.environ,
        auth="--auth" in sys.argv,
        llm="--llm" in sys.argv,
        storage="--storage" in sys.argv,
        email="--email" in sys.argv,
    )
    print("\n".join(lines))
    print(
        f"envfill: {len(lines)} names: " + " ".join(line.split("=", 1)[0][7:] for line in lines),
        file=sys.stderr,
    )
