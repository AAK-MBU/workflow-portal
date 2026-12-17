"""Test setup: SQLite config DB, dev-login, a throwaway ES256 key and a
respx-mocked API that follows docs/contract-api-v2.md."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_tmp = Path(tempfile.mkdtemp(prefix="pov2-bff-test-"))

from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ec  # noqa: E402

_key = ec.generate_private_key(ec.SECP256R1())
(_tmp / "assertion.pem").write_bytes(
    _key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
)
PUBLIC_PEM = _key.public_key().public_bytes(
    serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
)
(_tmp / "bff-api-key.txt").write_text("test-bff-key\n")

os.environ.update(
    {
        "DATABASE_URL": f"sqlite:///{_tmp / 'bff.db'}",
        "AUTH_MODE": "dev-login",
        "SESSION_SECRET": "test-session-secret",
        "SESSION_HTTPS_ONLY": "0",
        "API_BASE_URL": "http://api.test",
        "BFF_API_KEY_FILE": str(_tmp / "bff-api-key.txt"),
        "BFF_ASSERTION_PRIVATE_KEY_FILE": str(_tmp / "assertion.pem"),
        "SEED_FILE": str(Path(__file__).resolve().parent / "seed.yaml"),
        "OIDC_ROLES_CLAIM": "role",
    }
)
for name in ("OIDC_ISSUER", "OIDC_CLIENT_ID", "OIDC_REDIRECT_URI", "ENABLE_DOCS", "BFF_API_KEY"):
    os.environ.pop(name, None)

import respx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import devlogin, overview  # noqa: E402
from app.main import app  # noqa: E402

# Extra test users without the IdP's role combinations.
devlogin.DEV_USERS["az90031"] = {"name": "Ingen roller", "role": []}
devlogin.DEV_USERS["az90032"] = {"name": "Kun søger", "role": ["searcher"]}

API = "http://api.test"
PROCESS_FACETS = [
    {"value": "21", "label": "Godkendelsesflow", "count": 12},
    {"value": "22", "label": "Sprog-plus", "count": 9},
]


def step(sid, idx, status="completed", run_id=1, **extra):
    return {
        "id": run_id * 100 + idx,
        "step_id": sid,
        "step_index": idx,
        "name": f"Step {idx}",
        "status": status,
        "started_at": None,
        "finished_at": None,
        "can_rerun": status == "failed",
        "failure": None,
        "icon": "<svg/>",
        "action_element": {
            "title": f"Step {idx}",
            "description": "d",
            "actions": [{"ref": "signed.ref", "label": "Åbn", "style": "primary", "expects": "view"}],
            "error": None,
        },
        **extra,
    }


def run_row(rid=1, process_id=21, enhed="Skole A", **extra):
    return {
        "id": rid,
        "process_id": process_id,
        "process_name": "Godkendelsesflow" if process_id == 21 else "Sprog-plus",
        "entity_id": "120315-1234",
        "entity_name": "Emma Lund",
        "status": "running",
        "started_at": None,
        "finished_at": None,
        "created_at": "2026-11-01T10:00:00",
        "meta": {"cpr": "120315-1234", "name": "Emma Lund", "enhed": enhed},
        "case_system": "sbsys",
        "case_id": f"C{rid}",
        "step_counts": {"completed": 1, "running": 1},
        "current_step": {"index": 2, "total": 5, "name": "Godkendt af skoleleder", "status": "running"},
        "access": {"sources": ["case"]},
        **extra,
    }


def page(items, total=None):
    return {"items": items, "total": len(items) if total is None else total, "page": 1, "size": 10, "pages": 1}


@pytest.fixture(autouse=True)
def _reset_cache():
    overview.reset_process_cache()
    yield


@pytest.fixture()
def api():
    with respx.mock(base_url=API, assert_all_called=False) as mock:
        mock.get("/api/v2/runs/facets").respond(json=PROCESS_FACETS)
        mock.post("/api/v2/me/login", name="me_login").respond(
            json={"az_ident": "x", "groups": [], "group_lookup_failed": False}
        )
        yield mock


@pytest.fixture(scope="session")
def _app_started():
    with TestClient(app) as c:  # runs startup: schema + seed
        yield c


def login(user: str) -> TestClient:
    c = TestClient(app, base_url="http://testserver")
    r = c.post("/login", data={"user": user}, follow_redirects=False)
    assert r.status_code == 303, r.text
    return c


@pytest.fixture()
def as_user(_app_started):
    return login


def body_of(call) -> dict:
    return json.loads(call.request.content or b"{}")


def params_of(call) -> list[tuple[str, str]]:
    return list(call.request.url.params.multi_items())
