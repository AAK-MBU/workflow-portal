"""Role/route matrix (like the mock's parity/verify.py, but in-process).

Prints the matrix with ``pytest -s tests/test_matrix.py``.
"""

from __future__ import annotations

import pytest

from conftest import page, run_row, step

OV1 = "/bff/group/1/overview/1"

USERS = {
    "az90000": "admin",
    "az90001": "viewer+searcher (skoleleder)",
    "az90021": "viewer (PUF)",
    "az90032": "searcher only",
    "az90031": "no roles",
}

ROUTES = {
    "me": ("GET", "/bff/me", None),
    "groups": ("GET", "/bff/groups", None),
    "page": ("GET", OV1, None),
    "data": ("POST", f"{OV1}/data", {}),
    "raw cpr": ("GET", f"{OV1}/data/1/raw-data/meta.cpr", None),
    "raw name": ("GET", f"{OV1}/data/1/raw-data/meta.name", None),
    "rerun": ("POST", f"{OV1}/runs/102/rerun", None),
    "action": ("POST", f"{OV1}/actions", {"ref": "r"}),
    "start": ("POST", "/bff/cases/sbsys/C1/workflows", {"workflow": "godkendelse"}),
    "admin": ("GET", "/bff/admin/", None),
}

#                 me   groups page data raw  rawN rerun act  start admin
EXPECTED = {
    "az90000": [200, 200, 200, 200, 200, 403, 200, 200, 201, 200],
    "az90001": [200, 200, 200, 200, 200, 403, 200, 200, 201, 403],
    "az90021": [200, 200, 200, 200, 200, 403, 200, 200, 201, 403],
    "az90032": [200, 200, 200, 200, 200, 403, 403, 403, 403, 403],
    "az90031": [200, 200, 200, 200, 200, 403, 403, 403, 403, 403],
}


@pytest.fixture()
def full_api(api):
    api.get("/api/v2/runs/").respond(json=page([run_row(1, steps=[step(501, 0), step(502, 1, "failed")])]))
    api.get("/api/v2/runs/1").respond(json=run_row(1))
    api.post("/api/v2/step-runs/102/rerun").respond(json={"rerun_result": "success"})
    api.post("/api/v2/actions/execute").respond(json={"type": "close", "message": None})
    api.post("/api/v2/cases/sbsys/C1/runs").respond(status_code=201, json=run_row(9))
    return api


def test_role_route_matrix(as_user, full_api, capsys):
    rows = []
    mismatches = []
    for user, label in USERS.items():
        c = as_user(user)
        got = []
        for name, (method, path, body) in ROUTES.items():
            r = c.request(method, path, json=body, follow_redirects=False)
            got.append(r.status_code)
        rows.append(f"{user} {label:30} " + " ".join(f"{s:>5}" for s in got))
        if got != EXPECTED[user]:
            mismatches.append((user, got, EXPECTED[user]))
    with capsys.disabled():
        print("\n" + " " * 39 + " ".join(f"{n[:5]:>5}" for n in ROUTES))
        print("\n".join(rows))
    assert not mismatches, mismatches
