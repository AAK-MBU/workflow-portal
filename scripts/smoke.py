#!/usr/bin/env python3
"""Role/route check against the running stack via pov-edge (stdlib only).

    python3 scripts/smoke.py            # all test users
    python3 scripts/smoke.py az90001    # one user

Logs in through the mock IdP and prints the status of the main BFF routes per
user. Needs pov2-api for the data routes (502 without it).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from povclient import Browser  # noqa: E402

BASE = "https://pov2.pov.localhost:8443"
USERS = ["az90000", "az90001", "az90011", "az90021"]
OV1 = "/bff/group/1/overview/1"
OV2 = "/bff/group/1/overview/2"


def check(user: str) -> None:
    b = Browser(BASE)
    b.login(user)
    s_me, me = b.get_json("/bff/me")
    s_page, _, _ = b.request("GET", "/group/1/overview/1")
    s_d1, d1 = b.post_json(f"{OV1}/data", {})
    s_d2, d2 = b.post_json(f"{OV2}/data", {})
    s_c, c = b.post_json(f"{OV1}/counts", {})
    s_mc, mc = b.get_json("/bff/me/cases")
    s_adm, _, _ = b.request("GET", "/bff/admin/")
    total = lambda d: d.get("total") if isinstance(d, dict) else d  # noqa: E731
    print(
        f"{user}: me={s_me} roles={me.get('stored_roles') if isinstance(me, dict) else me} page={s_page} "
        f"data1={s_d1}/{total(d1)} data2={s_d2}/{total(d2)} counts={s_c} "
        f"my_cases={s_mc}/{mc['cases']['total'] if isinstance(mc, dict) and 'cases' in mc else mc} "
        f"assigned={len(mc['assigned']['runs']) if isinstance(mc, dict) and 'assigned' in mc else '-'} admin={s_adm}"
    )


if __name__ == "__main__":
    for u in sys.argv[1:] or USERS:
        check(u)
