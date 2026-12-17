"""Overview routes against a respx-mocked API (contract sections 3, 4, 6)."""

from __future__ import annotations

import httpx
import pytest

from conftest import body_of, page, params_of, run_row, step

OV1 = "/bff/group/1/overview/1"  # one workflow type (Godkendelsesflow)
OV2 = "/bff/group/1/overview/2"  # Godkendelsesflow + Sprog-plus


def _runs_with_steps():
    return page([
        run_row(1, steps=[step(501, 0, run_id=1), step(502, 1, "failed", run_id=1)]),
        run_row(2, steps=[step(501, 0, run_id=2), step(502, 1, "running", run_id=2)]),
    ], total=2)


def test_page_config_is_props_with_relative_urls(as_user):
    cfg = as_user("az90001").get(OV1).json()
    assert cfg["title"] == "Godkendelsesflow"
    assert [q["label"] for q in cfg["quick_filters"]] == ["Fejlet", "Kræver handling", "Kører", "Gennemført"]
    assert cfg["quick_filters"][0]["is_failed"] is True
    assert cfg["search"]["minimum_search_query_length"] == 3
    assert cfg["sort"]["step_fields"] == ["status", "started_at", "finished_at"]
    assert cfg["filter"]["failed_at"] is True
    assert all(u.startswith("/bff/") for u in cfg["urls"].values())
    assert cfg["locked"] is False and cfg["can_run"] is True


def test_preset_by_role(as_user):
    admin = as_user("az90000").get(OV1).json()
    assert admin["preset"] == "ROLE_ADMIN"
    assert [q["label"] for q in admin["quick_filters"]] == ["Fejlet", "Kræver handling", "Annulleret"]


def test_wrong_group_is_400_unknown_overview_404(as_user):
    c = as_user("az90001")
    assert c.get("/bff/group/2/overview/1").status_code == 400
    assert c.get("/bff/group/1/overview/99").status_code == 404


def test_single_workflow_uses_runs_with_steps(as_user, api):
    runs = api.get("/api/v2/runs/").respond(json=_runs_with_steps())
    r = as_user("az90001").post(f"{OV1}/data", json={})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["mode"] == "steps"
    assert [s["step_id"] for s in d["columns"]["steps"]] == [501, 502]
    row = d["rows"][0]
    # mask + is_copyable: masked value, relative raw_value_url (R1, R3)
    assert row["meta_cells"][0] == {"value": "120315-xxxx", "raw_value_url": "/bff/group/1/overview/1/data/1/raw-data/meta.cpr"}
    assert "raw_value_url" not in row["meta_cells"][1]
    failed = row["steps"][1]
    assert failed["rerun_url"] == "/bff/group/1/overview/1/runs/101/rerun"
    assert failed["action_element"]["actions"][0]["ref"] == "signed.ref"
    params = dict(params_of(runs.calls.last))
    assert params["process_id"] == "21"
    assert params["order_by"] == "entity_id" and params["sort_direction"] == "desc"
    assert params["page"] == "1" and params["size"] == "10"


def test_multi_workflow_uses_overview_and_dimension_filters(as_user, api):
    ov = api.get("/api/v2/runs/overview").respond(json=page([run_row(1), run_row(2, 22)]))
    state = {"meta": {"meta.enhed": ["Skole A", "Skole B"]}, "failed_at": "502", "q": "Emma", "quick": 0}
    d = as_user("az90011").post(f"{OV2}/data", json=state).json()
    assert d["mode"] == "progress"
    assert d["rows"][0]["current_step"]["total"] == 5
    params = params_of(ov.calls.last)
    p = dict(params)
    assert p["process_id"] == "21,22"
    assert [v for k, v in params if k == "meta_filter"] == ["enhed:Skole A", "enhed:Skole B"]
    assert "failed_at" not in p  # only with exactly one workflow type
    assert p["q"] == "Emma" and p["run_status"] == "failed"


def test_selecting_one_workflow_switches_to_steps(as_user, api):
    runs = api.get("/api/v2/runs/").respond(json=_runs_with_steps())
    d = as_user("az90011").post(f"{OV2}/data", json={"processes": [22, 999], "failed_at": "502"}).json()
    assert d["mode"] == "steps"
    p = dict(params_of(runs.calls.last))
    assert p["process_id"] == "22"  # 999 is not configured and is dropped
    assert p["failed_at"] == "502"


def test_search_shorter_than_minimum_is_not_sent(as_user, api):
    runs = api.get("/api/v2/runs/").respond(json=_runs_with_steps())
    as_user("az90001").post(f"{OV1}/data", json={"q": "Em"})
    assert "q" not in dict(params_of(runs.calls.last))


def test_search_is_body_only(as_user, api):
    """R9: q in the URL is ignored; the BFF reads it from the JSON body."""
    runs = api.get("/api/v2/runs/").respond(json=_runs_with_steps())
    as_user("az90001").post(f"{OV1}/data?q=120315", json={})
    assert "q" not in dict(params_of(runs.calls.last))


def test_k118_lock_ignores_filters_without_searcher(as_user, api):
    runs = api.get("/api/v2/runs/").respond(json=_runs_with_steps())
    state = {
        "quick": 0, "run_status": ["completed"], "q": "120315", "failed_at": "502",
        "period": {"field": "created", "from": "2026-01-01"}, "order_by": "meta.name", "sort_direction": "asc",
    }
    r = as_user("az90021").post(f"{OV1}/data", json=state)  # PUF: viewer, no searcher
    assert r.status_code == 200
    assert r.json()["locked"] is True
    p = dict(params_of(runs.calls.last))
    assert p == {"process_id": "21", "order_by": "meta.name", "sort_direction": "asc", "page": "1", "size": "10"}


def test_quick_filter_and_tilpas_filter_merge(as_user, api):
    runs = api.get("/api/v2/runs/").respond(json=_runs_with_steps())
    state = {"quick": 1, "run_status": ["failed", "running"],
             "period": {"field": "finished", "from": "2026-01-01", "to": "2026-02-01"}}
    as_user("az90001").post(f"{OV1}/data", json=state)
    p = dict(params_of(runs.calls.last))
    assert p["step_status"] == "action_required"
    assert p["run_status"] == "failed,running"
    assert p["finished_after"] == "2026-01-01" and p["finished_before"] == "2026-02-01"


def test_unknown_quick_filter_or_sort_is_400_without_api_call(as_user, api):
    runs = api.get("/api/v2/runs/").respond(json=_runs_with_steps())
    c = as_user("az90001")
    assert c.post(f"{OV1}/data", json={"quick": 9}).status_code == 400
    assert c.post(f"{OV1}/data", json={"order_by": "meta.secret"}).status_code == 400
    assert c.post(f"{OV1}/data", json={"order_by": "step:501.duration"}).status_code == 400
    assert not runs.called
    assert c.post(f"{OV1}/data", json={"order_by": "step:501.started_at", "sort_direction": "desc"}).status_code == 200
    assert dict(params_of(runs.calls.last))["order_by"] == "step:501.started_at"


def test_step_sort_not_allowed_across_workflows(as_user, api):
    api.get("/api/v2/runs/overview").respond(json=page([]))
    c = as_user("az90011")
    assert c.post(f"{OV2}/data", json={"order_by": "step:501.status"}).status_code == 400
    assert c.post(f"{OV2}/data", json={"order_by": "process_name"}).status_code == 200


def test_unknown_state_key_is_422(as_user):
    assert as_user("az90001").post(f"{OV1}/data", json={"process_id": "1,2,3"}).status_code == 422


def test_without_runner_no_rerun_url_and_no_buttons(as_user, api):
    api.get("/api/v2/runs/").respond(json=_runs_with_steps())
    d = as_user("az90032").post(f"{OV1}/data", json={}).json()  # searcher only
    failed = d["rows"][0]["steps"][1]
    assert "rerun_url" not in failed
    assert failed["action_element"]["actions"] == []
    assert failed["action_element"]["title"] == "Step 1"


def test_counts_buckets(as_user, api):
    counts = api.post("/api/v2/runs/counts").respond(
        json={"all": 10, "current": 4, "q0": 3, "q1": 2, "q2": 1, "q3": 4}
    )
    state = {"q": "Emma Lund", "run_status": ["running"], "quick": 2}
    d = as_user("az90001").post(f"{OV1}/counts", json=state).json()
    assert d["counts"] == {"all": 10, "current": 4, "q0": 3, "q1": 2, "q2": 1, "q3": 4}
    body = body_of(counts.calls.last)
    assert body["filters"]["process_id"] == "21" and body["filters"]["q"] == "Emma Lund"
    # Fejlet sets run_status, so the Tilpas filter's run_status is replaced (K1.9)
    assert body["buckets"]["q0"]["run_status"] == "failed"
    # Kræver handling keeps the Tilpas filter's run_status
    assert body["buckets"]["q1"] == {"run_status": "running", "step_status": "action_required"}
    assert "order_by" not in body["filters"] and "page" not in body["filters"]


def test_facets_exclude_their_own_dimension(as_user, api):
    facets = api.get("/api/v2/runs/facets")
    facets.side_effect = lambda request: httpx.Response(
        200,
        json=[{"value": "21", "label": "Godkendelsesflow", "count": 4}, {"value": "77", "label": "Fremmed", "count": 1}]
        if request.url.params.get("process_id")
        else [{"value": "21", "label": "Godkendelsesflow", "count": 4}, {"value": "22", "label": "Sprog-plus", "count": 2}],
    )
    c = as_user("az90011")
    state = {"processes": [21], "meta": {"meta.enhed": ["Skole A"]}}
    d = c.post(f"{OV2}/facets", json={"field": "process_id", "state": state}).json()
    values = {o["value"]: o["count"] for o in d["options"]}
    assert values == {"21": 4, "22": 0}  # 77 is not configured; 22 added with 0
    p = params_of(facets.calls.last)
    assert dict(p)["process_id"] == "21,22"  # own selection excluded
    assert ("meta_filter", "enhed:Skole A") in p

    c.post(f"{OV2}/facets", json={"field": "meta.enhed", "state": state})
    p = params_of(facets.calls.last)
    assert dict(p)["field"] == "meta.enhed" and dict(p)["process_id"] == "21"
    assert not [v for k, v in p if k == "meta_filter"]
    assert c.post(f"{OV2}/facets", json={"field": "meta.cpr", "state": {}}).status_code == 400


def test_raw_data_only_copyable_and_own_process(as_user, api):
    c = as_user("az90001")
    run = api.get("/api/v2/runs/1").respond(json=run_row(1))
    assert c.get(f"{OV1}/data/1/raw-data/meta.name").status_code == 403
    assert not run.called
    r = c.get(f"{OV1}/data/1/raw-data/meta.cpr")
    assert r.json() == {"field": "meta.cpr", "value": "120315-1234"}
    assert run.calls.last.request.headers["x-action"] == "get-raw-value-meta-cpr"
    api.get("/api/v2/runs/2").respond(json=run_row(2, 22))
    assert c.get(f"{OV1}/data/2/raw-data/meta.cpr").status_code == 404


def test_rerun_and_actions_require_runner(as_user, api):
    rr = api.post("/api/v2/step-runs/102/rerun").respond(json={"rerun_result": "success"})
    act = api.post("/api/v2/actions/execute").respond(json={"type": "close", "message": "Gemt"})
    searcher = as_user("az90032")
    assert searcher.post(f"{OV1}/runs/102/rerun").status_code == 403
    assert searcher.post(f"{OV1}/actions", json={"ref": "r", "formData": {}}).status_code == 403
    assert not rr.called and not act.called
    puf = as_user("az90021")  # viewer => runner (D6)
    assert puf.post(f"{OV1}/runs/102/rerun").json() == {"rerun_result": "success"}
    r = puf.post(f"{OV1}/actions", json={"ref": "signed.ref", "formData": {"a": 1}})
    assert r.json() == {"type": "close", "message": "Gemt"}
    assert body_of(act.calls.last) == {"ref": "signed.ref", "formData": {"a": 1}}


@pytest.mark.parametrize(
    "upstream,expected,body",
    [
        (500, 502, {"error": "upstream", "upstream_status": 500}),
        (401, 502, {"error": "upstream", "upstream_status": 401}),
        (422, 502, {"error": "upstream", "upstream_status": 422}),
        (404, 404, {"error": "not_found", "upstream_status": 404}),
    ],
)
def test_upstream_errors_are_mapped(as_user, api, upstream, expected, body):
    api.get("/api/v2/runs/").respond(status_code=upstream, json={"detail": "x"})
    r = as_user("az90001").post(f"{OV1}/data", json={})
    assert r.status_code == expected
    assert r.json() == body


def test_upstream_400_keeps_status_for_k116(as_user, api):
    api.get("/api/v2/runs/").respond(status_code=400, json={"detail": "unknown order_by"})
    r = as_user("az90001").post(f"{OV1}/data", json={})
    assert r.status_code == 400 and r.json()["detail"] == "unknown order_by"


def test_upstream_unreachable_is_502(as_user, api):
    api.get("/api/v2/runs/").mock(side_effect=httpx.ConnectError("down"))
    r = as_user("az90001").post(f"{OV1}/data", json={})
    assert r.status_code == 502 and r.json() == {"error": "upstream", "upstream_status": None}


def test_unresolvable_process_gives_empty_page_without_data_call(as_user, api):
    api.get("/api/v2/runs/facets").respond(json=[])
    runs = api.get("/api/v2/runs/").respond(json=page([]))
    d = as_user("az90021").post(f"{OV1}/data", json={}).json()
    assert d["total"] == 0 and d["rows"] == []
    assert not runs.called


def test_invalid_action_response_is_502(as_user, api):
    api.post("/api/v2/actions/execute").respond(json={"type": "explode"})
    r = as_user("az90001").post(f"{OV1}/actions", json={"ref": "x"})
    assert r.status_code == 502


def test_rows_have_deadline_and_a_case_link_only_with_case_access(as_user, api):
    rows = [
        run_row(1, deadline="2026-12-24", overdue=True),
        run_row(2, 22, access={"sources": ["participant"]}),
    ]
    api.get("/api/v2/runs/overview").respond(json=page(rows))
    d = as_user("az90011").post(f"{OV2}/data", json={}).json()
    first, second = d["rows"]
    assert (first["deadline"], first["overdue"]) == ("2026-12-24", True)
    assert first["case_url"] == "/cases/sbsys/C1"
    assert "case_url" not in second


def test_sort_by_deadline_is_allowed(as_user, api):
    ov = api.get("/api/v2/runs/overview").respond(json=page([]))
    r = as_user("az90011").post(f"{OV2}/data", json={"order_by": "deadline", "sort_direction": "asc"})
    assert r.status_code == 200, r.text
    assert dict(params_of(ov.calls.last))["order_by"] == "deadline"
