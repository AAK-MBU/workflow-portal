"""In-memory stand-in for Process_Dashboard_API /api/v2 (docs/contract-api-v2.md).

For trying the frontend and BFF without the real API. It checks the BFF key
and decodes (without verifying) the user assertion's ``sub``. Access follows
the contract's rule with made-up data: skoleledere see their own Enhed, AF
see their group, PUF only runs they are participants on.

    .venv/bin/uvicorn --app-dir scripts fake_api:app --port 8002
"""

from __future__ import annotations

import base64
import json
import random
from datetime import datetime, timedelta
from typing import Any

from fastapi import Body, FastAPI, Header, HTTPException, Query, Request

app = FastAPI(title="fake pov2-api")

PROCESSES = {
    21: ("Godkendelsesflow", ["Anmodning oprettet", "Godkendt af skoleleder", "Godkendt af forvaltningen", "Afgørelse sendt", "Journaliseret"]),
    22: ("Sprog-plus", ["Henvisning modtaget", "Sprogvurdering", "Tilbud oprettet", "Forældre informeret"]),
}
ENHEDER = {"Skole A": "az90001", "Skole B": "az90002", "Skole C": "az90003", "Skole D": "az90004"}
AF = {"Skole A": "az90011", "Skole B": "az90011", "Skole C": "az90012", "Skole D": "az90012"}
NAMES = ["Emma Lund", "Oliver Bak", "Freja Holt", "William Kjær", "Ida Vinther", "Noah Bøgh", "Alma Krog", "Lucas Dam",
         "Clara Brink", "Oscar Lind", "Karla Friis", "Malthe Skov", "Ella Bach", "Victor Ravn", "Agnes Juhl", "Elias Vang"]
ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="4"/></svg>'

rng = random.Random(7)
RUNS: list[dict] = []
CASES: dict[tuple[str, str], dict] = {}
PARTICIPANTS: dict[int, set[str]] = {}
BASE = datetime(2026, 11, 1, 8, 0)

STATUS_PLANS = [
    ["success", "action_required", "pending", "pending", "pending"],
    ["success", "success", "success", "failed", "pending"],
    ["success", "success", "success", "success", "success"],
    ["success", "running", "pending", "pending", "pending"],
]


def _run_status(steps: list[str]) -> str:
    if "failed" in steps:
        return "failed"
    if all(s == "success" for s in steps):
        return "completed"
    if any(s in ("running", "action_required", "success") for s in steps):
        return "running"
    return "pending"


def _make_run(rid: int, pid: int, enhed: str, case_id: str, plan: list[str], name: str) -> dict:
    pname, step_names = PROCESSES[pid]
    plan = (plan + ["pending"] * 9)[: len(step_names)]
    created = BASE + timedelta(hours=rid * 5)
    steps = []
    for i, (sname, status) in enumerate(zip(step_names, plan)):
        started = created + timedelta(hours=i) if status != "pending" else None
        finished = started + timedelta(minutes=30) if status in ("success", "failed") else None
        actions = []
        if status == "action_required":
            actions = [
                {"ref": f"ref:view:{rid}:{i}", "label": "Åbn ansøgning", "style": "primary", "expects": "view"},
                {"ref": f"ref:redirect:{rid}:{i}", "label": "Åbn sagen i SBSYS", "style": "secondary", "expects": "close"},
            ]
        elif status == "failed":
            actions = [{"ref": f"ref:close:{rid}:{i}", "label": "Markér som håndteret", "style": "secondary", "expects": "close"}]
        steps.append({
            "id": rid * 100 + i, "step_id": pid * 1000 + i, "step_index": i, "name": sname, "status": status,
            "started_at": started.isoformat() if started else None, "finished_at": finished.isoformat() if finished else None,
            "can_rerun": status == "failed",
            "failure": {"code": "SBSYS_TIMEOUT", "message": "SBSYS svarede ikke", "occurred_at": finished.isoformat()} if status == "failed" else None,
            "icon": ICON,
            "action_element": {
                "title": sname,
                "description": "Kræver en vurdering." if status == "action_required" else f"Status: {status}",
                "actions": actions,
                "error": {"type": "SBSYS_TIMEOUT", "description": "SBSYS svarede ikke inden for 30 sekunder."} if status == "failed" else None,
            },
        })
    cpr = f"{rng.randint(1, 28):02d}{rng.randint(1, 12):02d}{rng.randint(10, 19)}-{rng.randint(1000, 9999)}"
    return {
        "id": rid, "process_id": pid, "process_name": pname, "entity_id": cpr, "entity_name": name,
        "status": _run_status(plan), "started_at": created.isoformat(), "finished_at": None, "created_at": created.isoformat(),
        "meta": {"cpr": cpr, "name": name, "enhed": enhed}, "case_system": "sbsys", "case_id": case_id, "steps": steps,
    }


rid = 1
for enhed in ENHEDER:
    for k in range(4):
        case_id = f"SBSYS-26-{enhed[-1]}{k:02d}"
        CASES[("sbsys", case_id)] = {"case_system": "sbsys", "case_id": case_id, "case_number": f"26-{enhed[-1]}{k:02d}", "enhed": enhed}
        for pid in (21, 22):
            if (k + pid) % 3 == 0:
                continue
            RUNS.append(_make_run(rid, pid, enhed, case_id, STATUS_PLANS[(rid + k) % 4], NAMES[rid % len(NAMES)]))
            rid += 1
PARTICIPANTS[3] = {"az90021"}
PARTICIPANTS[9] = {"az90021", "az90022"}
PARTICIPANTS[14] = {"az90022"}


def _access(case: tuple[str, str], az: str) -> bool:
    c = CASES.get(case)
    return bool(c) and az in (ENHEDER.get(c["enhed"]), AF.get(c["enhed"]))


def _sources(run: dict, az: str) -> list[str]:
    out = []
    if _access((run["case_system"], run["case_id"]), az):
        out.append("case")
    if az in PARTICIPANTS.get(run["id"], set()):
        out.append("participant")
    return out


def _user(x_api_key: str | None, assertion: str | None) -> str:
    if not x_api_key:
        raise HTTPException(401, "missing key")
    try:
        payload = assertion.split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except Exception:
        raise HTTPException(401, "bad assertion") from None
    if claims.get("exp", 0) - claims.get("iat", 0) > 60:
        raise HTTPException(401, "assertion too long-lived")
    return claims["sub"]


def _row(run: dict, az: str, with_steps: bool) -> dict:
    steps = run["steps"]
    chosen = next((s for s in steps if s["status"] in ("failed", "action_required", "running")), None)
    if chosen is None:
        chosen = next((s for s in steps if s["status"] == "pending"), steps[-1])
    counts: dict[str, int] = {}
    for s in steps:
        counts[s["status"]] = counts.get(s["status"], 0) + 1
    row = {k: v for k, v in run.items() if k != "steps"}
    row.update(step_counts=counts, access={"sources": _sources(run, az)},
               current_step={"index": steps.index(chosen) + 1, "total": len(steps), "name": chosen["name"], "status": chosen["status"]})
    if with_steps:
        row["steps"] = steps
    return row


def _visible(az: str) -> list[dict]:
    return [r for r in RUNS if _sources(r, az)]


def _filter(runs: list[dict], p: dict[str, list[str]]) -> list[dict]:
    def one(k):
        return (p.get(k) or [None])[0]

    out = runs
    if one("process_id"):
        ids = {int(x) for x in one("process_id").split(",")}
        out = [r for r in out if r["process_id"] in ids]
    if one("run_status"):
        st = set(one("run_status").split(","))
        out = [r for r in out if r["status"] in st]
    if one("step_status"):
        st = set(one("step_status").split(","))
        out = [r for r in out if any(s["status"] in st for s in r["steps"])]
    if one("failed_at"):
        sid = int(one("failed_at"))
        out = [r for r in out if any(s["step_id"] == sid and s["status"] == "failed" for s in r["steps"])]
    if one("q"):
        q = one("q").lower()
        out = [r for r in out if q in json.dumps(r["meta"], ensure_ascii=False).lower() or q in (r["entity_name"] or "").lower()]
    mf = p.get("meta_filter") or []
    if mf:
        by: dict[str, set[str]] = {}
        for item in mf:
            f, _, v = item.partition(":")
            by.setdefault(f, set()).add(v)
        out = [r for r in out if all(str(r["meta"].get(f)) in vs for f, vs in by.items())]
    for fld in ("created", "started", "finished"):
        a, b = one(f"{fld}_after"), one(f"{fld}_before")
        if a:
            out = [r for r in out if (r[f"{fld}_at"] or "")[:10] >= a]
        if b:
            out = [r for r in out if r[f"{fld}_at"] and r[f"{fld}_at"][:10] <= b]
    if one("case_system"):
        out = [r for r in out if r["case_system"] == one("case_system")]
    if one("case_id"):
        out = [r for r in out if r["case_id"] == one("case_id")]
    return out


ORDER = ["failed", "action_required", "running", "pending", "success", "skipped"]


def _sort(runs: list[dict], order_by: str | None, direction: str | None) -> list[dict]:
    order_by = order_by or "entity_id"
    rev = direction == "desc"
    if order_by.startswith("step:"):
        sid, _, fld = order_by[5:].partition(".")
        def key(r):
            s = next((s for s in r["steps"] if str(s["step_id"]) == sid), None)
            if fld == "status":
                return ORDER.index(s["status"]) if s and s["status"] in ORDER else 99
            return s.get(fld) or "" if s else ""
        with_val = [r for r in runs if fld == "status" or key(r)]
        without = [r for r in runs if r not in with_val]
        return sorted(with_val, key=key, reverse=rev) + without
    if order_by.startswith("meta."):
        return sorted(runs, key=lambda r: str(r["meta"].get(order_by[5:], "")), reverse=rev)
    if order_by in ("entity_id", "process_name", "status", "created_at", "id", "entity_name"):
        return sorted(runs, key=lambda r: str(r.get(order_by) or ""), reverse=rev)
    raise HTTPException(400, f"unknown order_by {order_by}")


def _page(items: list, p: dict[str, list[str]]) -> dict:
    page = int((p.get("page") or ["1"])[0])
    size = int((p.get("size") or ["50"])[0])
    total = len(items)
    return {"items": items[(page - 1) * size: page * size], "total": total, "page": page, "size": size,
            "pages": (total + size - 1) // size}


def _params(request: Request) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for k, v in request.query_params.multi_items():
        out.setdefault(k, []).append(v)
    return out


@app.get("/api/v2/runs/")
def runs(request: Request, x_api_key: str = Header(None), x_user_assertion: str = Header(None)):
    az = _user(x_api_key, x_user_assertion)
    p = _params(request)
    items = _sort(_filter(_visible(az), p), (p.get("order_by") or [None])[0], (p.get("sort_direction") or [None])[0])
    page = _page(items, p)
    page["items"] = [_row(r, az, True) for r in page["items"]]
    return page


@app.get("/api/v2/runs/overview")
def runs_overview(request: Request, x_api_key: str = Header(None), x_user_assertion: str = Header(None)):
    az = _user(x_api_key, x_user_assertion)
    p = _params(request)
    items = _sort(_filter(_visible(az), p), (p.get("order_by") or [None])[0], (p.get("sort_direction") or [None])[0])
    page = _page(items, p)
    page["items"] = [_row(r, az, False) for r in page["items"]]
    return page


@app.post("/api/v2/runs/counts")
def counts(body: dict = Body(...), x_api_key: str = Header(None), x_user_assertion: str = Header(None)):
    az = _user(x_api_key, x_user_assertion)
    common = body.get("filters") or {}
    out = {}
    for name, bucket in (body.get("buckets") or {}).items():
        merged = {**common, **bucket}
        p = {k: (v if isinstance(v, list) else [str(v)]) for k, v in merged.items()}
        out[name] = len(_filter(_visible(az), p))
    return out


@app.get("/api/v2/runs/facets")
def facets(request: Request, field: str = Query(...), x_api_key: str = Header(None), x_user_assertion: str = Header(None)):
    az = _user(x_api_key, x_user_assertion)
    p = _params(request)
    p.pop("field", None)
    items = _filter(_visible(az), p)
    agg: dict[str, int] = {}
    labels: dict[str, str] = {}
    for r in items:
        if field == "process_id":
            v = str(r["process_id"])
            labels[v] = r["process_name"]
        else:
            v = str(r["meta"].get(field[5:], ""))
            labels[v] = v
        agg[v] = agg.get(v, 0) + 1
    return [{"value": v, "label": labels[v], "count": n} for v, n in sorted(agg.items())]


@app.get("/api/v2/runs/{run_id}")
def run(run_id: int, x_api_key: str = Header(None), x_user_assertion: str = Header(None)):
    az = _user(x_api_key, x_user_assertion)
    r = next((r for r in RUNS if r["id"] == run_id), None)
    if not r or not _sources(r, az):
        raise HTTPException(404, "Not found")
    return _row(r, az, True)


@app.post("/api/v2/step-runs/{step_run_id}/rerun")
def rerun(step_run_id: int, x_api_key: str = Header(None), x_user_assertion: str = Header(None)):
    az = _user(x_api_key, x_user_assertion)
    r = next((r for r in RUNS if any(s["id"] == step_run_id for s in r["steps"])), None)
    if not r or not _sources(r, az):
        raise HTTPException(404, "Not found")
    for s in r["steps"]:
        if s["id"] == step_run_id:
            s["status"] = "running"
            s["can_rerun"] = False
    r["status"] = _run_status([s["status"] for s in r["steps"]])
    return {"rerun_result": "success", "step_run_id": step_run_id}


@app.post("/api/v2/actions/execute")
def execute(body: dict = Body(...), x_api_key: str = Header(None), x_user_assertion: str = Header(None)):
    _user(x_api_key, x_user_assertion)
    ref = str(body.get("ref", ""))
    parts = ref.split(":")
    if len(parts) != 4 or parts[0] != "ref":
        raise HTTPException(400, "invalid ref")
    kind, run_id, idx = parts[1], int(parts[2]), int(parts[3])
    if kind == "redirect":
        return {"type": "redirect", "url": "https://example.com/sbsys/sag"}
    if kind == "close":
        return {"type": "close", "message": "Steppet er markeret som håndteret"}
    if kind == "submit":
        fd = body.get("formData") or {}
        if not str(fd.get("begrundelse", "")).strip():
            return {"type": "view", "view": {**_view(run_id, idx), "formData": fd,
                                             "extraErrors": {"begrundelse": {"__errors": ["Skriv en begrundelse"]}}}}
        r = next(r for r in RUNS if r["id"] == run_id)
        r["steps"][idx]["status"] = "success"
        r["steps"][idx]["action_element"]["actions"] = []
        if idx + 1 < len(r["steps"]):
            r["steps"][idx + 1]["status"] = "running"
        r["status"] = _run_status([s["status"] for s in r["steps"]])
        return {"type": "close", "message": "Afgørelsen er sendt"}
    return {"type": "view", "view": _view(run_id, idx)}


def _view(run_id: int, idx: int) -> dict:
    return {
        "title": "Vurdér ansøgning", "subtitle": f"Run {run_id}",
        "schema": {"type": "object", "required": ["afgoerelse", "begrundelse"], "properties": {
            "afgoerelse": {"type": "string", "title": "Afgørelse", "oneOf": [{"const": "ja", "title": "Bevilget"}, {"const": "nej", "title": "Afslået"}]},
            "begrundelse": {"type": "string", "title": "Begrundelse"}}},
        "uiSchema": {"ui:order": ["afgoerelse", "begrundelse"], "afgoerelse": {"ui:widget": "radio"}, "begrundelse": {"ui:widget": "textarea"}},
        "formData": {"afgoerelse": "ja"},
        "actions": [{"ref": f"ref:submit:{run_id}:{idx}", "label": "Send afgørelse", "style": "primary", "expects": "close"},
                    {"ref": f"ref:view:{run_id}:{idx}", "label": "Genindlæs", "style": "secondary", "expects": "view"}],
    }


@app.get("/api/v2/me/access")
def me_access(x_api_key: str = Header(None), x_user_assertion: str = Header(None)):
    az = _user(x_api_key, x_user_assertion)
    cases = [{"case_system": s, "case_id": c} for (s, c) in CASES if _access((s, c), az)]
    parts = [rid for rid, who in PARTICIPANTS.items() if az in who]
    return {"az_ident": az, "cases": cases, "participant_runs": parts, "visible_run_count": len(_visible(az))}


def _case_out(c: dict, az: str) -> dict:
    runs = [r for r in RUNS if (r["case_system"], r["case_id"]) == (c["case_system"], c["case_id"]) and _sources(r, az)]
    latest = max(runs, key=lambda r: r["created_at"], default=None)
    return {**c, "run_count": len(runs), "latest_status": latest["status"] if latest else None,
            "latest_run_at": latest["created_at"] if latest else None}


@app.get("/api/v2/cases")
def cases(request: Request, x_api_key: str = Header(None), x_user_assertion: str = Header(None)):
    az = _user(x_api_key, x_user_assertion)
    p = _params(request)
    items = [_case_out(c, az) for k, c in CASES.items() if _access(k, az)]
    q = (p.get("q") or [""])[0].lower()
    if q:
        items = [c for c in items if q in c["case_number"].lower() or q in c["enhed"].lower()]
    if p.get("enhed"):
        items = [c for c in items if c["enhed"] == p["enhed"][0]]
    if p.get("run_status"):
        items = [c for c in items if c["latest_status"] == p["run_status"][0]]
    return _page(items, p)


WORKFLOWS = [{"key": "godkendelse", "label": "Godkendelsesflow", "process_id": 21},
             {"key": "sprog-plus", "label": "Sprog-plus", "process_id": 22}]


@app.put("/api/v2/cases/{case_system}/{case_ref}")
def ensure_case(case_system: str, case_ref: str, x_api_key: str = Header(None), x_user_assertion: str = Header(None)):
    az = _user(x_api_key, x_user_assertion)
    c = CASES.get((case_system, case_ref)) or next((c for c in CASES.values() if c["case_number"] == case_ref), None)
    if not c or not _access((c["case_system"], c["case_id"]), az):
        raise HTTPException(404, "Not found")
    runs = [_row(r, az, False) for r in RUNS if (r["case_system"], r["case_id"]) == (c["case_system"], c["case_id"])]
    return {"case": _case_out(c, az), "runs": runs, "workflows": WORKFLOWS}


@app.post("/api/v2/cases/{case_system}/{case_id}/runs", status_code=201)
def start(case_system: str, case_id: str, body: dict = Body(...), x_api_key: str = Header(None), x_user_assertion: str = Header(None)):
    global rid
    az = _user(x_api_key, x_user_assertion)
    c = CASES.get((case_system, case_id))
    if not c or not _access((case_system, case_id), az):
        raise HTTPException(404, "Not found")
    wf = next((w for w in WORKFLOWS if w["key"] == body.get("workflow")), None)
    if not wf:
        raise HTTPException(400, "unknown workflow")
    run = _make_run(rid, wf["process_id"], c["enhed"], case_id, ["running"], "Ny elev")
    rid += 1
    RUNS.append(run)
    return _row(run, az, True)
