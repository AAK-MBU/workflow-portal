"""Runtime settings read from the environment (12-factor style).

Secrets can be given as files (``*_FILE``), so they can be mounted read-only
from a secret store instead of living in environment variables.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path


def _env(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def _secret(name: str, default: str | None = None) -> str | None:
    """Value of ``NAME``, or the stripped content of the file in ``NAME_FILE``."""
    path = _env(f"{name}_FILE")
    if path:
        try:
            return Path(path).read_text("utf-8").strip() or default
        except OSError:
            return default
    return _env(name, default)


class ConfigError(RuntimeError):
    """The app refuses to start with this configuration."""


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: _env("DATABASE_URL", "postgresql+psycopg://pov2:pov2@pov2-postgres:5432/pov2")
    )

    # Process_Dashboard_API v2 (internal network only).
    api_base_url: str = field(default_factory=lambda: (_env("API_BASE_URL", "http://pov2-api:8000") or "").rstrip("/"))
    # File with the BFF's API key (role "bff"). Read on every call, so a key
    # written after start (or rotated) is picked up without a restart.
    api_key_file: str | None = field(default_factory=lambda: _env("BFF_API_KEY_FILE"))
    api_key_env: str | None = field(default_factory=lambda: _env("BFF_API_KEY"))
    # ES256 private key (PEM) used to sign X-User-Assertion.
    assertion_private_key_file: str | None = field(default_factory=lambda: _env("BFF_ASSERTION_PRIVATE_KEY_FILE"))
    assertion_issuer: str = field(default_factory=lambda: _env("BFF_ASSERTION_ISSUER", "pov-bff"))
    assertion_audience: str = field(default_factory=lambda: _env("BFF_ASSERTION_AUDIENCE", "pov-api-v2"))
    assertion_ttl: int = field(default_factory=lambda: max(1, min(int(_env("BFF_ASSERTION_TTL", "30") or 30), 60)))
    api_timeout: float = field(default_factory=lambda: float(_env("API_TIMEOUT", "30") or 30))

    # OIDC (oidc-auth library).
    oidc_issuer: str | None = field(default_factory=lambda: _env("OIDC_ISSUER"))
    oidc_client_id: str | None = field(default_factory=lambda: _env("OIDC_CLIENT_ID"))
    oidc_client_secret: str | None = field(default_factory=lambda: _secret("OIDC_CLIENT_SECRET"))
    oidc_redirect_uri: str | None = field(default_factory=lambda: _env("OIDC_REDIRECT_URI"))
    oidc_discovery_url: str | None = field(default_factory=lambda: _env("OIDC_DISCOVERY_URL"))
    oidc_scopes: str = field(default_factory=lambda: _env("OIDC_SCOPES", "openid email profile"))
    oidc_roles_claim: str = field(default_factory=lambda: _env("OIDC_ROLES_CLAIM", "roles"))
    oidc_ident_claim: str = field(default_factory=lambda: _env("OIDC_IDENT_CLAIM", "samaccountname"))
    oidc_role_map: dict = field(
        default_factory=lambda: json.loads(
            _env(
                "OIDC_ROLE_MAP",
                '{"admin": ["ROLE_ADMIN"], "viewer": ["ROLE_OVERVIEW_VIEWER"],'
                ' "searcher": ["ROLE_OVERVIEW_SEARCHER"], "runner": ["ROLE_PROCESS_STEP_RUNNER"]}',
            )
            or "{}"
        )
    )
    oidc_environment: str = field(default_factory=lambda: _env("OIDC_ENVIRONMENT", "development"))

    session_secret: str | None = field(default_factory=lambda: _secret("SESSION_SECRET"))
    session_cookie_name: str = field(default_factory=lambda: _env("SESSION_COOKIE_NAME", "pov2_session"))
    session_https_only: bool = field(default_factory=lambda: _env("SESSION_HTTPS_ONLY", "1") == "1")
    # A login ends every night at this local time (Europe/Copenhagen), so the user
    # logs in again and the API looks up their SBSYS security groups again (SBSYS
    # syncs them at night). Same default as the API's GROUP_CACHE_DAILY_EXPIRY.
    session_daily_expiry: str = field(default_factory=lambda: _env("SESSION_DAILY_EXPIRY", "00:00") or "00:00")

    # "oidc" (default) or "dev-login" (no IdP; test users picked on /login).
    auth_mode: str = field(default_factory=lambda: (_env("AUTH_MODE", "oidc") or "oidc").lower())

    # R10: /docs and /openapi.json only when explicitly enabled (dev).
    enable_docs: bool = field(default_factory=lambda: _env("ENABLE_DOCS", "0") == "1")

    site_title: str = field(default_factory=lambda: _env("SITE_TITLE", "Procesoverblik 2.0"))
    seed_file: str | None = field(default_factory=lambda: _env("SEED_FILE", "/app/seed/seed.yaml"))

    database_password_file: str | None = field(default_factory=lambda: _env("DATABASE_PASSWORD_FILE"))

    @property
    def database_url_with_password(self) -> str:
        """DATABASE_URL, with the password from DATABASE_PASSWORD_FILE if set."""
        if not self.database_password_file:
            return self.database_url
        from sqlalchemy.engine import make_url

        password = Path(self.database_password_file).read_text("utf-8").strip()
        return make_url(self.database_url).set(password=password).render_as_string(hide_password=False)

    @property
    def api_key(self) -> str | None:
        if self.api_key_file:
            try:
                return Path(self.api_key_file).read_text("utf-8").strip() or None
            except OSError:
                return None
        return self.api_key_env

    def validate(self) -> None:
        """Refuse to start on a configuration that would fail silently (R7)."""
        if self.auth_mode == "oidc":
            missing = [
                name
                for name, value in (
                    ("OIDC_ISSUER", self.oidc_issuer),
                    ("OIDC_CLIENT_ID", self.oidc_client_id),
                    ("OIDC_REDIRECT_URI", self.oidc_redirect_uri),
                )
                if not value
            ]
            if missing:
                raise ConfigError(f"missing OIDC configuration: {', '.join(missing)}")
        elif self.auth_mode == "dev-login":
            if self.oidc_issuer or self.oidc_client_id:
                raise ConfigError("AUTH_MODE=dev-login and OIDC_* are both set; choose one")
        else:
            raise ConfigError(f"unknown AUTH_MODE {self.auth_mode!r} (use 'oidc' or 'dev-login')")
        if not self.session_secret:
            raise ConfigError("missing SESSION_SECRET (or SESSION_SECRET_FILE)")


settings = Settings()
