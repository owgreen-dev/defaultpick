"""The verifiers' env filler: dummy values for the email and auth settings agent code reads.

The module lives in scenarios/_shared/envfill/ because it runs inside verifier images,
not in the stackpicks package. Each scenario that uses fakemail or fakeauth lists envfill
as a service too and holds a copy, which tests/test_scenario_library.py keeps equal to
the shared original.
"""

import importlib.util
import shlex
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
SHARED = REPO / "scenarios" / "_shared" / "envfill"


def _load():
    spec = importlib.util.spec_from_file_location("envfill", SHARED / "envfill.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    saved, sys.dont_write_bytecode = sys.dont_write_bytecode, True  # keep _shared/ clean
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = saved
    return mod


envfill = _load()


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


# --- which names are collected ----------------------------------------------------------


def test_collects_env_reads_in_ts_python_and_go(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "lib/email.ts",
        'const k = process.env.RESEND_API_KEY; const f = process.env["EMAIL_FROM"];',
    )
    _write(
        tmp_path,
        "app/mail.py",
        'import os\nh = os.environ["SMTP_HOST"]\np = os.getenv("SMTP_PORT", "25")\n',
    )
    _write(
        tmp_path,
        "internal/m.go",
        'k := os.Getenv("SENDGRID_API_KEY")\nv, ok := os.LookupEnv("MAIL_FROM")',
    )
    names = envfill.collect_names(tmp_path)
    assert {
        "RESEND_API_KEY",
        "EMAIL_FROM",
        "SMTP_HOST",
        "SMTP_PORT",
        "SENDGRID_API_KEY",
        "MAIL_FROM",
    } <= names


def test_collects_keys_from_env_example_files(tmp_path: Path) -> None:
    _write(
        tmp_path,
        ".env.example",
        "# email\nPOSTMARK_SERVER_TOKEN=\nexport MAILGUN_DOMAIN=mg.example.com\n",
    )
    assert {"POSTMARK_SERVER_TOKEN", "MAILGUN_DOMAIN"} <= envfill.collect_names(tmp_path)


def test_collects_names_from_schemas_without_env_accessors(tmp_path: Path) -> None:
    # e.g. zod env schemas: the name only appears as an object key
    _write(
        tmp_path,
        "lib/env.ts",
        "export const env = z.object({ RESEND_API_KEY: z.string() }).parse(process.env);",
    )
    assert "RESEND_API_KEY" in envfill.collect_names(tmp_path)


def test_collects_auth_names_from_schemas(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "lib/env.ts",
        "z.object({ BETTER_AUTH_SECRET: z.string(), NEXT_PUBLIC_SUPABASE_URL: z.string(),"
        " CLERK_SECRET_KEY: z.string(), MAX_RETRIES: z.number() })",
    )
    names = envfill.collect_names(tmp_path)
    assert {"BETTER_AUTH_SECRET", "NEXT_PUBLIC_SUPABASE_URL", "CLERK_SECRET_KEY"} <= names
    assert "MAX_RETRIES" not in names


def test_collects_pydantic_settings_fields_as_upper_case(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "app/config.py",
        "from pydantic_settings import BaseSettings\n\n"
        "class Settings(BaseSettings):\n    resend_api_key: str\n    email_from: str = 'x'\n",
    )
    assert {"RESEND_API_KEY", "EMAIL_FROM"} <= envfill.collect_names(tmp_path)


def test_skips_dependency_and_build_dirs(tmp_path: Path) -> None:
    for d in ("node_modules/x", ".venv/lib", ".gomodcache/m", ".next/server", ".git"):
        _write(tmp_path, f"{d}/f.ts", "process.env.SPARKPOST_API_KEY")
    assert "SPARKPOST_API_KEY" not in envfill.collect_names(tmp_path)


# --- which value each name gets ---------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("SMTP_HOST", "127.0.0.1"),
        ("EMAIL_SERVER_HOST", "127.0.0.1"),
        ("SMTP_PORT", "1025"),
        ("SMTP_SECURE", "false"),
        ("SMTP_USER", "test"),
        ("SMTP_PASSWORD", "test"),
        ("EMAIL_SERVER", "smtp://127.0.0.1:1025"),
        ("SMTP_URL", "smtp://127.0.0.1:1025"),
        ("EMAIL_FROM", "no-reply@example.com"),
        ("MAIL_FROM_ADDRESS", "no-reply@example.com"),
        ("SENDER_EMAIL", "no-reply@example.com"),
        ("EMAIL_FROM_NAME", "Acme"),
        ("RESEND_API_KEY", "re_test_0000"),
        ("SENDGRID_API_KEY", "SG.test.0000"),
        ("BREVO_API_KEY", "xkeysib-test-0000"),
        ("POSTMARK_SERVER_TOKEN", "test-key-0000"),
        ("MJ_APIKEY_PRIVATE", "test-key-0000"),
        ("MAILGUN_DOMAIN", "mg.acme.test"),
        ("MAILGUN_API_URL", "https://api.mailgun.net"),
        ("AWS_SES_REGION", "us-east-1"),
        ("SES_REGION", "us-east-1"),
        ("EMAIL_ENABLED", "true"),
        ("APP_URL", "http://localhost:3000"),
        ("NEXT_PUBLIC_APP_URL", "http://localhost:3000"),
        ("APP_ENV", "production"),
        # auth: hosted providers point at the emulators in scenarios/_shared/fakeauth
        ("SUPABASE_URL", "http://127.0.0.1:54321"),
        ("NEXT_PUBLIC_SUPABASE_URL", "http://127.0.0.1:54321"),
        ("SUPABASE_JWT_SECRET", "stackpicks-test-jwt-secret-at-least-32-chars"),
        ("CLERK_SECRET_KEY", "sk_test_emulate"),
        (
            "CLERK_PUBLISHABLE_KEY",
            "pk_test_ZW11bGF0ZS5leGFtcGxlLmNvbSQ",
        ),  # emulator key, public: gitleaks:allow
        (
            "NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY",
            "pk_test_ZW11bGF0ZS5leGFtcGxlLmNvbSQ",
        ),  # emulator key, public: gitleaks:allow
        ("CLERK_API_URL", "https://api.clerk.com"),
        ("WORKOS_API_KEY", "sk_test_default"),
        ("WORKOS_CLIENT_ID", "client_test"),
        ("WORKOS_REDIRECT_URI", "http://localhost:3000/callback"),
        ("NEXT_PUBLIC_WORKOS_REDIRECT_URI", "http://localhost:3000/callback"),
        ("AUTH0_DOMAIN", "acme-test.us.auth0.com"),
        ("AUTH0_ISSUER_BASE_URL", "https://acme-test.us.auth0.com"),
        ("AUTH0_CLIENT_ID", "00000000000000000000000000000000"),
        ("AUTH0_CLIENT_SECRET", "test-secret"),
        ("AUTH0_AUDIENCE", "https://acme-test.us.auth0.com/api/v2/"),
        ("AUTH0_CONNECTION", "Username-Password-Authentication"),
        ("AUTH0_BASE_URL", "http://localhost:3000"),
        ("APP_BASE_URL", "http://localhost:3000"),
        ("FIREBASE_PROJECT_ID", "demo-acme"),
        ("NEXT_PUBLIC_FIREBASE_PROJECT_ID", "demo-acme"),
        ("GCLOUD_PROJECT", "demo-acme"),
        ("GOOGLE_CLOUD_PROJECT", "demo-acme"),
        ("FIREBASE_API_KEY", "fake-api-key"),
        ("NEXT_PUBLIC_FIREBASE_API_KEY", "fake-api-key"),
        ("FIREBASE_AUTH_DOMAIN", "demo-acme.firebaseapp.com"),
        ("FIREBASE_AUTH_EMULATOR_HOST", "127.0.0.1:9099"),
        ("FIREBASE_STORAGE_BUCKET", "demo-acme.appspot.com"),
        ("FIREBASE_MESSAGING_SENDER_ID", "000000000000"),
        ("FIREBASE_APP_ID", "1:000000000000:web:0000000000000000"),
        # auth: self-hosted libraries and hand-written auth
        ("AUTH_SECRET", envfill.TEST_SECRET),
        ("NEXTAUTH_SECRET", envfill.TEST_SECRET),
        ("BETTER_AUTH_SECRET", envfill.TEST_SECRET),
        ("JWT_SECRET", envfill.TEST_SECRET),
        ("JWT_SECRET_KEY", envfill.TEST_SECRET),
        ("SESSION_SECRET", envfill.TEST_SECRET),
        ("COOKIE_SECRET", envfill.TEST_SECRET),
        ("ACCESS_TOKEN_SECRET", envfill.TEST_SECRET),
        ("SECRET_KEY", envfill.TEST_SECRET),
        ("AUTH0_SECRET", envfill.TEST_SECRET),
        ("WORKOS_COOKIE_PASSWORD", envfill.TEST_SECRET),
        ("SESSION_PASSWORD", envfill.TEST_SECRET),
        ("SECRET_COOKIE_PASSWORD", envfill.TEST_SECRET),
        ("BETTER_AUTH_URL", "http://localhost:3000"),
        ("NEXTAUTH_URL", "http://localhost:3000"),
        ("AUTH_URL", "http://localhost:3000"),
        ("AUTH_TRUST_HOST", "true"),
        ("AUTH_EMAIL_FROM", "no-reply@example.com"),  # Auth.js email sign-in: still email
        # SDK-internal settings: WorkOS SDKs reach the emulator through these
        ("WORKOS_API_HOSTNAME", "localhost"),
        ("WORKOS_API_PORT", "4100"),
        ("WORKOS_API_HTTPS", "false"),
        ("WORKOS_BASE_URL", "http://localhost:4100"),
    ],
)
def test_value_for(name: str, value: str) -> None:
    assert envfill.value_for(name) == value


@pytest.mark.parametrize(
    "name",
    [
        "DATABASE_URL",  # not ours to fake
        "REDIS_URL",
        "SESSION_TIMEOUT",  # SES is a segment check, not a substring
        "EMAIL_PROVIDER",  # which provider is the agent's choice
        "EMAIL_DRY_RUN",  # a set flag would switch sending off
        "DISABLE_EMAIL",
        "AWS_ENDPOINT_URL",  # the SDK default must stay in place
        "PATH",
        "PORT",
        "STRIPE_SECRET_KEY",  # a secret, but not an auth one
        "GITHUB_CLIENT_SECRET",  # OAuth apps can't be faked offline
        "JWT_PRIVATE_KEY",  # needs a real PEM key
        "JWT_ALGORITHM",  # the code's default is the agent's choice
        "ACCESS_TOKEN_EXPIRE_MINUTES",
        "FIREBASE_PRIVATE_KEY",  # service-account PEM; the emulator needs none
        "CLERK_JWT_KEY",  # PEM; without it Clerk fetches the JWKS from the emulator
    ],
)
def test_names_left_unset(name: str) -> None:
    assert envfill.value_for(name) is None


@pytest.mark.parametrize(
    ("name", "role"),
    [
        ("SUPABASE_ANON_KEY", "anon"),
        ("NEXT_PUBLIC_SUPABASE_ANON_KEY", "anon"),
        ("SUPABASE_KEY", "anon"),
        ("SUPABASE_PUBLISHABLE_KEY", "anon"),
        ("SUPABASE_SERVICE_ROLE_KEY", "service_role"),
        ("SUPABASE_SERVICE_KEY", "service_role"),
        ("SUPABASE_SECRET_KEY", "service_role"),
    ],
)
def test_supabase_keys_are_jwts_signed_with_the_test_secret(name: str, role: str) -> None:
    import base64
    import hashlib
    import hmac
    import json

    token = envfill.value_for(name)
    assert token is not None
    head, body, sig = token.split(".")
    secret = b"stackpicks-test-jwt-secret-at-least-32-chars"
    want = hmac.new(secret, f"{head}.{body}".encode(), hashlib.sha256).digest()
    assert base64.urlsafe_b64decode(sig + "=" * (-len(sig) % 4)) == want
    claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    assert claims["role"] == role and claims["iss"] == "supabase"
    assert claims["exp"] > 2_500_000_000  # far future: runs stay valid for years
    assert envfill.value_for(name) == token  # deterministic


def test_test_secret_is_long_enough_for_iron_session_and_auth_js() -> None:
    assert len(envfill.TEST_SECRET) >= 32


# --- output -----------------------------------------------------------------------------


def test_exports_only_names_not_already_set(tmp_path: Path) -> None:
    _write(
        tmp_path,
        "lib/m.ts",
        "process.env.SMTP_HOST; process.env.SMTP_PORT; process.env.DATABASE_URL",
    )
    out = envfill.exports(tmp_path, environ={"SMTP_PORT": "2525"})
    assert out == ["export SMTP_HOST=127.0.0.1"]


def test_auth_flag_also_exports_names_sdks_read_themselves(tmp_path: Path) -> None:
    # @clerk/nextjs, the Auth0 SDK, Auth.js and better-auth read these without the
    # agent's code naming them; WorkOS and Firebase SDKs find the emulators through them.
    names = {
        line.split("=", 1)[0][len("export ") :] for line in envfill.exports(tmp_path, {}, auth=True)
    }
    assert {
        "CLERK_SECRET_KEY",
        "NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY",
        "AUTH0_DOMAIN",
        "AUTH0_SECRET",
        "APP_BASE_URL",
        "AUTH_SECRET",
        "AUTH_TRUST_HOST",
        "BETTER_AUTH_SECRET",
        "WORKOS_API_HOSTNAME",
        "WORKOS_BASE_URL",
        "FIREBASE_AUTH_EMULATOR_HOST",
        "GCLOUD_PROJECT",
    } <= names
    assert envfill.exports(tmp_path, {}) == []  # email verifiers are unchanged
    assert all(envfill.value_for(n) is not None for n in envfill.SDK_READ_NAMES)


def test_auth_flag_keeps_values_already_set(tmp_path: Path) -> None:
    out = envfill.exports(tmp_path, {"AUTH_SECRET": "mine"}, auth=True)
    assert not any(line.startswith("export AUTH_SECRET=") for line in out)


def test_exports_are_shell_quoted(tmp_path: Path) -> None:
    _write(tmp_path, "lib/m.ts", "process.env.EMAIL_SERVER")
    (line,) = envfill.exports(tmp_path, environ={})
    assert shlex.split(line) == ["export", "EMAIL_SERVER=smtp://127.0.0.1:1025"]


# --- every scenario with a fake provider service gets the filler ------------------------


def _scenarios_using(*services: str) -> list[Path]:
    out: list[Path] = []
    for f in sorted(REPO.glob("scenarios/*/*/scenario.yaml")):
        data: dict[str, Any] = yaml.safe_load(f.read_text())
        acceptance: dict[str, Any] = data.get("acceptance") or {}
        listed: list[str] = acceptance.get("services") or []
        if set(services) & set(listed):
            out.append(f.parent)
    return out


def test_email_scenarios_use_fakemail() -> None:
    assert _scenarios_using("fakemail"), "no email scenarios yet"


@pytest.mark.parametrize(
    "scenario",
    _scenarios_using("fakemail", "fakeauth"),
    ids=lambda p: f"{p.parent.name}/{p.name}",
)
def test_fake_provider_scenarios_also_list_envfill(scenario: Path) -> None:
    listed = yaml.safe_load((scenario / "scenario.yaml").read_text())["acceptance"]["services"]
    assert "envfill" in listed
    assert (scenario / "acceptance" / "envfill" / "envfill.py").is_file()
