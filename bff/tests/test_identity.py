"""Identity headers: X-API-Key + per-call ES256 assertion, nothing from the browser."""

from __future__ import annotations

import time

import jwt
import pytest

from app.assertion import mint_assertion
from app.config import ConfigError, Settings
from conftest import PUBLIC_PEM, page, run_row

OV1 = "/bff/group/1/overview/1"


def test_assertion_claims():
    now = int(time.time())
    token = mint_assertion("AZ90001", now=now)
    assert jwt.get_unverified_header(token)["alg"] == "ES256"
    claims = jwt.decode(token, PUBLIC_PEM, algorithms=["ES256"], audience="pov-api-v2", issuer="pov-bff")
    assert claims["sub"] == "az90001"
    assert claims["iat"] == now
    assert 0 < claims["exp"] - claims["iat"] <= 60
    assert claims["jti"]
    assert mint_assertion("az90001") != mint_assertion("az90001")  # fresh jti per call


def test_every_call_carries_bff_key_and_fresh_assertion(as_user, api):
    route = api.get("/api/v2/runs/").respond(json=page([run_row()]))
    c = as_user("az90001")
    for _ in range(2):
        assert c.post(f"{OV1}/data", json={}).status_code == 200
    tokens = []
    for call in route.calls:
        h = call.request.headers
        assert h["x-api-key"] == "test-bff-key"
        assert h["x-action"] == "get-runs"
        claims = jwt.decode(h["x-user-assertion"], PUBLIC_PEM, algorithms=["ES256"], audience="pov-api-v2")
        assert claims["sub"] == "az90001"
        tokens.append(h["x-user-assertion"])
    assert len(set(tokens)) == 2


def test_browser_headers_are_never_forwarded(as_user, api):
    route = api.get("/api/v2/runs/").respond(json=page([run_row()]))
    c = as_user("az90011")
    spoof = {
        "X-API-Key": "stolen-admin-key",
        "X-User-Assertion": "forged",
        "X-AZ-Ident": "az90001",
        "X-User": "admin@example.com",
        "Authorization": "Bearer abc",
        "X-Forwarded-For": "1.2.3.4",
        "X-Trap": "1",
    }
    assert c.post(f"{OV1}/data", json={}, headers=spoof).status_code == 200
    sent = route.calls.last.request.headers
    assert sent["x-api-key"] == "test-bff-key"
    claims = jwt.decode(sent["x-user-assertion"], PUBLIC_PEM, algorithms=["ES256"], audience="pov-api-v2")
    assert claims["sub"] == "az90011"
    lowered = {k.lower() for k in sent.keys()}
    for name in ("x-az-ident", "x-user", "authorization", "x-forwarded-for", "x-trap", "cookie"):
        assert name not in lowered
    allowed = {"host", "accept", "accept-encoding", "connection", "user-agent", "x-api-key", "x-user-assertion",
               "x-action", "content-length", "content-type"}
    assert lowered <= allowed


def test_login_without_samaccountname_is_rejected(as_user, monkeypatch):
    from app import auth

    c = as_user("az90001")
    monkeypatch.setattr(auth, "_login_claims", lambda request: ({"name": "X", "role": ["viewer"]}, 1))
    r = c.get("/bff/me")
    assert r.status_code == 403
    r = c.get("/bff/auth/complete", follow_redirects=False)
    assert r.status_code == 403 and "samaccountname" in r.text


def test_anonymous_is_401(_app_started):
    from fastapi.testclient import TestClient

    from app.main import app

    assert TestClient(app).get("/bff/me").status_code == 401


def test_me_reports_roles(as_user):
    me = as_user("az90021").get("/bff/me").json()
    assert me["az_ident"] == "az90021"
    assert me["can_run"] is True  # VIEWER implies PROCESS_STEP_RUNNER (D6)
    assert me["can_search"] is False


@pytest.mark.parametrize("missing", ["OIDC_ISSUER", "OIDC_CLIENT_ID", "OIDC_REDIRECT_URI"])
def test_refuses_to_start_without_oidc(monkeypatch, missing):
    env = {"OIDC_ISSUER": "https://idp", "OIDC_CLIENT_ID": "pov2", "OIDC_REDIRECT_URI": "https://x/callback"}
    monkeypatch.setenv("AUTH_MODE", "oidc")
    monkeypatch.setenv("SESSION_SECRET", "s")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    Settings().validate()
    monkeypatch.delenv(missing)
    with pytest.raises(ConfigError):
        Settings().validate()


def test_docs_disabled(_app_started):
    from fastapi.testclient import TestClient

    from app.main import app

    c = TestClient(app)
    assert c.get("/docs").status_code == 404
    assert c.get("/openapi.json").status_code == 404


# --- Login notification and nightly expiry ----------------------------------------


def test_login_notifies_api_once(as_user, api):
    c = as_user("az90011")
    assert c.get("/bff/me").status_code == 200
    assert c.get("/bff/me").status_code == 200
    calls = api.routes["me_login"].calls
    assert len(calls) == 1  # once per login, not per request
    sent = calls.last.request.headers
    assert sent["x-action"] == "login" and sent["x-api-key"] == "test-bff-key"
    claims = jwt.decode(sent["x-user-assertion"], PUBLIC_PEM, algorithms=["ES256"], audience="pov-api-v2")
    assert claims["sub"] == "az90011"

    again = as_user("az90011")  # a new login notifies again
    assert again.get("/bff/me").status_code == 200
    assert len(api.routes["me_login"].calls) == 2


def test_failed_login_notification_does_not_block_login(as_user, api):
    api.routes["me_login"].respond(status_code=503)
    assert as_user("az90012").get("/bff/me").status_code == 200


def test_login_expires_at_night(as_user, api, monkeypatch):
    from app import auth

    c = as_user("az90011")
    assert c.get("/bff/me").status_code == 200
    # Only the expiry check sees the future; the cookie signature keeps real time.
    later = type("Later", (), {"time": staticmethod(lambda: time.time() + 2 * 86400)})
    monkeypatch.setattr(auth, "time", later)
    expired = c.get("/bff/me")
    assert expired.status_code == 401 and expired.json()["detail"] == "Session expired"
    monkeypatch.undo()
    assert c.get("/bff/me").status_code == 401  # the session was cleared


@pytest.mark.parametrize(
    "now_utc,expected_utc",
    [
        ("2026-12-14T12:00:00+00:00", "2026-12-14T23:00:00+00:00"),  # winter, UTC+1
        ("2026-12-14T23:00:00+00:00", "2026-12-15T23:00:00+00:00"),  # exactly at expiry
        ("2026-07-01T08:00:00+00:00", "2026-07-01T22:00:00+00:00"),  # summer, UTC+2
        ("2026-03-28T23:30:00+00:00", "2026-03-29T22:00:00+00:00"),  # night before DST starts
    ],
)
def test_next_daily_expiry(now_utc, expected_utc):
    from datetime import datetime

    from app.auth import next_daily_expiry

    now = datetime.fromisoformat(now_utc).timestamp()
    assert next_daily_expiry(now) == int(datetime.fromisoformat(expected_utc).timestamp())
