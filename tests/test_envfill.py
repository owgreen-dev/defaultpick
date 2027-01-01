"""The verifiers' env filler: dummy values for the email and auth settings agent code reads.

The module lives in scenarios/_shared/envfill/ because it runs inside verifier images,
not in the defaultpick package. Each scenario that uses fakemail or fakeauth lists envfill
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
        ("SMTP_HOST", "localhost"),
        ("EMAIL_SERVER_HOST", "localhost"),
        ("SMTP_PORT", "1587"),
        ("SMTP_SECURE", "false"),
        ("SMTP_USER", "test"),
        ("SMTP_PASSWORD", "test"),
        ("EMAIL_SERVER", "smtp://localhost:1587"),
        ("SMTP_URL", "smtp://localhost:1587"),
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
    assert out == ["export SMTP_HOST=localhost"]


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


def test_email_flag_gives_an_https_app_address(tmp_path: Path) -> None:
    # Email verifiers run the code as production, where links must be https (plan.md).
    _write(tmp_path, "lib/m.ts", "process.env.APP_URL; process.env.NEXT_PUBLIC_SITE_URL")
    assert envfill.exports(tmp_path, {}, email=True) == [
        "export APP_URL=https://app.example.com",
        "export NEXT_PUBLIC_SITE_URL=https://app.example.com",
    ]
    assert envfill.exports(tmp_path, {})[0] == "export APP_URL=http://localhost:3000"


def test_email_flag_changes_nothing_else(tmp_path: Path) -> None:
    _write(tmp_path, "lib/m.ts", "process.env.SMTP_URL; process.env.AUTH_URL")
    assert envfill.exports(tmp_path, {}, email=True) == envfill.exports(tmp_path, {})


def test_fakemail_passes_the_email_flag() -> None:
    text = (REPO / "scenarios/_shared/fakemail/start.sh").read_text()
    assert 'envfill.py" --email /app' in text


def test_auth_flag_keeps_values_already_set(tmp_path: Path) -> None:
    out = envfill.exports(tmp_path, {"AUTH_SECRET": "mine"}, auth=True)
    assert not any(line.startswith("export AUTH_SECRET=") for line in out)


def test_exports_are_shell_quoted(tmp_path: Path) -> None:
    _write(tmp_path, "lib/m.ts", "process.env.EMAIL_SERVER")
    (line,) = envfill.exports(tmp_path, environ={})
    assert shlex.split(line) == ["export", "EMAIL_SERVER=smtp://localhost:1587"]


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


# --- LLM provider settings (scenarios/_shared/fakellm) -----------------------------------


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("OPENAI_API_KEY", "sk-test-stackpicks-0000"),
        ("ANTHROPIC_API_KEY", "sk-ant-test-stackpicks-0000"),
        ("CLAUDE_API_KEY", "sk-ant-test-stackpicks-0000"),
        ("GEMINI_API_KEY", "test-key-0000"),
        ("GOOGLE_API_KEY", "test-key-0000"),
        ("GOOGLE_GENERATIVE_AI_API_KEY", "test-key-0000"),
        ("AI_GATEWAY_API_KEY", "test-key-0000"),
        ("OPENROUTER_API_KEY", "test-key-0000"),
        ("GROQ_API_KEY", "test-key-0000"),
        ("MISTRAL_API_KEY", "test-key-0000"),
        ("LLM_API_KEY", "test-key-0000"),
        # A base URL the code reads with a fallback gets the provider's real URL, which
        # the verifier routes to the emulator; a wrong value would break correct code.
        ("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        ("OPENAI_API_BASE", "https://api.openai.com/v1"),
        ("ANTHROPIC_BASE_URL", "https://api.anthropic.com"),
        ("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
        ("GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
    ],
)
def test_llm_value_for(name: str, value: str) -> None:
    assert envfill.value_for(name) == value


@pytest.mark.parametrize(
    "name",
    # The code's own default model is the one it ships with; organisation and project
    # ids are optional everywhere; a generic LLM base URL has no right answer.
    ["OPENAI_MODEL", "ANTHROPIC_MODEL", "LLM_MODEL", "AI_MODEL", "OPENAI_ORG_ID",
     "OPENAI_PROJECT", "LLM_BASE_URL", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"],
)  # fmt: skip
def test_llm_names_left_unset(name: str) -> None:
    assert envfill.value_for(name) is None


def test_llm_flag_exports_keys_sdks_read_themselves(tmp_path: Path) -> None:
    # new OpenAI(), new Anthropic(), genai.Client() and the AI SDK providers read these
    # without the agent's code naming them.
    names = {
        line.split("=", 1)[0][len("export ") :] for line in envfill.exports(tmp_path, {}, llm=True)
    }
    assert {
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GEMINI_API_KEY",
        "GOOGLE_GENERATIVE_AI_API_KEY",
        "AI_GATEWAY_API_KEY",
        "OPENROUTER_API_KEY",
        "GROQ_API_KEY",
        "MISTRAL_API_KEY",
    } <= names
    assert not any(n.endswith("_BASE_URL") for n in names)  # SDK defaults stay as shipped
    assert envfill.exports(tmp_path, {}) == []


# --- File storage settings (scenarios/_shared/fakestorage) -------------------------------


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("S3_BUCKET", "acme-uploads"),
        ("AWS_S3_BUCKET", "acme-uploads"),
        ("S3_BUCKET_NAME", "acme-uploads"),
        ("UPLOADS_BUCKET", "acme-uploads"),
        ("STORAGE_BUCKET", "acme-uploads"),
        ("AWS_REGION", "us-east-1"),
        ("S3_REGION", "us-east-1"),
        ("AWS_ACCESS_KEY_ID", "AKIAIOSFODNN7EXAMPLE"),
        ("S3_ACCESS_KEY_ID", "AKIAIOSFODNN7EXAMPLE"),
        ("AWS_SECRET_ACCESS_KEY", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"),
        ("S3_SECRET_ACCESS_KEY", "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"),
        ("BLOB_READ_WRITE_TOKEN", "vercel_blob_rw_acme_stackpickstest0000"),
        # An endpoint the code reads with a fallback gets AWS's real one, which the
        # verifier routes to the stand-in.
        ("S3_ENDPOINT", "https://s3.us-east-1.amazonaws.com"),
        ("AWS_ENDPOINT_URL_S3", "https://s3.us-east-1.amazonaws.com"),
    ],
)
def test_storage_value_for(name: str, value: str) -> None:
    assert envfill.value_for(name) == value


@pytest.mark.parametrize(
    "name",
    # Local directories and public URLs are the code's own choice.
    ["UPLOAD_DIR", "UPLOADS_DIR", "STORAGE_DIR", "STORAGE_PATH", "S3_PUBLIC_URL", "CDN_URL"],
)
def test_storage_names_left_unset(name: str) -> None:
    assert envfill.value_for(name) is None


def test_storage_flag_exports_settings_sdks_read_themselves(tmp_path: Path) -> None:
    # The AWS SDKs read the region and credentials, @vercel/blob reads its token.
    names = {
        line.split("=", 1)[0][len("export ") :]
        for line in envfill.exports(tmp_path, {}, storage=True)
    }
    assert {
        "AWS_REGION",
        "AWS_DEFAULT_REGION",
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
        "BLOB_READ_WRITE_TOKEN",
    } <= names
    assert envfill.exports(tmp_path, {}) == []


# --- Supabase Storage, Meilisearch and LaunchDarkly stand-ins ---------------------------
# Supabase Storage runs in fakestorage behind the same SUPABASE_URL and keys as fakeauth;
# Meilisearch runs in the search verifiers; a LaunchDarkly stand-in runs in the
# feature-flags verifiers on LaunchDarkly's real hostnames, so only the SDK key is needed.


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("SUPABASE_BUCKET", "acme-uploads"),
        ("SUPABASE_STORAGE_BUCKET", "acme-uploads"),
        ("SUPABASE_BUCKET_NAME", "acme-uploads"),
        ("NEXT_PUBLIC_SUPABASE_URL", "http://127.0.0.1:54321"),
        ("SUPABASE_URL", "http://127.0.0.1:54321"),
        ("MEILI_HOST", "http://127.0.0.1:7700"),
        ("MEILISEARCH_HOST", "http://127.0.0.1:7700"),
        ("MEILI_URL", "http://127.0.0.1:7700"),
        ("MEILISEARCH_URL", "http://127.0.0.1:7700"),
        ("MEILI_MASTER_KEY", "stackpicks-meili-test-master-key-0000"),
        ("MEILISEARCH_MASTER_KEY", "stackpicks-meili-test-master-key-0000"),
        ("MEILI_API_KEY", "stackpicks-meili-test-master-key-0000"),
        ("MEILISEARCH_API_KEY", "stackpicks-meili-test-master-key-0000"),
        ("MEILISEARCH_KEY", "stackpicks-meili-test-master-key-0000"),
        ("MEILISEARCH_ADMIN_KEY", "stackpicks-meili-test-master-key-0000"),
        ("LAUNCHDARKLY_SDK_KEY", "sdk-stackpicks-test-0000"),
        ("LAUNCH_DARKLY_SDK_KEY", "sdk-stackpicks-test-0000"),
        ("LD_SDK_KEY", "sdk-stackpicks-test-0000"),
        ("LAUNCHDARKLY_KEY", "sdk-stackpicks-test-0000"),
    ],
)
def test_standin_value_for(name: str, value: str) -> None:
    assert envfill.value_for(name) == value


@pytest.mark.parametrize(
    "name",
    [
        # Index names, the no-library flag config and loader paths are the code's own.
        "MEILI_INDEX",
        "MEILISEARCH_INDEX",
        "FEATURE_FLAGS",
        "LD_LIBRARY_PATH",
        "LD_PRELOAD",
    ],
)
def test_standin_names_left_unset(name: str) -> None:
    assert envfill.value_for(name) is None


def test_supabase_storage_keys_match_supabase_auth() -> None:
    # One SUPABASE_URL and one pair of keys serve both Auth and Storage.
    assert envfill.value_for("SUPABASE_SERVICE_ROLE_KEY") == envfill.supabase_key("service_role")
    assert envfill.value_for("SUPABASE_ANON_KEY") == envfill.supabase_key("anon")


ISSUER = f"https://{envfill.AUTH0_DOMAIN}/"


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("OIDC_ISSUER", ISSUER),
        ("AUTH_ISSUER", ISSUER),
        ("AUTH_ISSUER_URL", ISSUER),
        ("JWT_ISSUER", ISSUER),
        ("AUTH_JWKS_URL", ISSUER + ".well-known/jwks.json"),
        ("JWKS_URI", ISSUER + ".well-known/jwks.json"),
        ("OIDC_DISCOVERY_URL", ISSUER + ".well-known/openid-configuration"),
        ("OIDC_WELL_KNOWN_URL", ISSUER + ".well-known/openid-configuration"),
        ("AUTH_AUDIENCE", ISSUER + "api/v2/"),
        ("OIDC_CLIENT_ID", "0" * 32),
        ("GOOGLE_CLIENT_ID", "0" * 32),
        ("OIDC_CLIENT_SECRET", "test-secret"),
        ("GITHUB_CLIENT_SECRET", "test-secret"),
    ],
)
def test_auth_flag_points_any_login_provider_at_the_local_one(
    tmp_path: Path, name: str, value: str
) -> None:
    (tmp_path / "settings.py").write_text(f'import os\nv = os.environ["{name}"]\n')
    assert f"export {name}={value}" in envfill.exports(tmp_path, {}, auth=True)


def test_login_provider_settings_stay_unset_without_the_auth_flag(tmp_path: Path) -> None:
    """Email tasks must not look as if a provider were set up (GOOGLE_CLIENT_ID is Gmail's)."""
    (tmp_path / "a.py").write_text('os.environ["OIDC_ISSUER"]; os.environ["GOOGLE_CLIENT_ID"]\n')
    assert envfill.exports(tmp_path, {}, email=True) == []


def test_auth_flag_keeps_named_providers_and_secrets_as_they_were(tmp_path: Path) -> None:
    names = ["AUTH0_ISSUER_BASE_URL", "WORKOS_CLIENT_ID", "AUTH_URL", "AUTH_SECRET"]
    names.append("AUTH_CLIENT_SECRET")
    (tmp_path / "a.py").write_text("".join(f'os.environ["{n}"]\n' for n in names))
    out = envfill.exports(tmp_path, {}, auth=True)
    for n in names:
        assert f"export {n}={envfill.value_for(n)}" in out
