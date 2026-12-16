"""Signed user identity for the API (``X-User-Assertion``, contract section 1).

A fresh ES256 JWT is minted for every API call: ``sub`` is the az-ident from
the session, ``exp`` at most 60 seconds after ``iat`` and ``jti`` random.
"""

from __future__ import annotations

import secrets
import time
from functools import lru_cache
from pathlib import Path

import jwt
from cryptography.hazmat.primitives.serialization import load_pem_private_key

from .config import settings


class AssertionKeyError(RuntimeError):
    """The private key is missing or unreadable."""


@lru_cache(maxsize=4)
def _load_key(path: str):
    try:
        return load_pem_private_key(Path(path).read_bytes(), password=None)
    except (OSError, ValueError) as exc:
        raise AssertionKeyError(f"cannot load BFF assertion key: {exc}") from exc


def mint_assertion(az_ident: str, *, now: int | None = None, key_file: str | None = None) -> str:
    path = key_file or settings.assertion_private_key_file
    if not path:
        raise AssertionKeyError("BFF_ASSERTION_PRIVATE_KEY_FILE is not set")
    if not az_ident:
        raise ValueError("az_ident is required")
    iat = int(now if now is not None else time.time())
    claims = {
        "iss": settings.assertion_issuer,
        "aud": settings.assertion_audience,
        "sub": az_ident.lower(),
        "iat": iat,
        "exp": iat + settings.assertion_ttl,
        "jti": secrets.token_urlsafe(16),
    }
    return jwt.encode(claims, _load_key(path), algorithm="ES256")
