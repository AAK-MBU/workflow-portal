"""Case page, start of workflows and Mine sager."""

from __future__ import annotations

import httpx

from conftest import body_of, page, params_of, run_row, step

CASE = {"case_system": "sbsys", "case_id": "C1", "case_number": "26-001", "enhed": "Skole A",
        "run_count": 2, "latest_status": "running", "latest_run_at": "2026-11-01T10:00:00"}
WORKFLOWS = [{"key": "godkendelse", "label": "Godkendelsesflow", "process_id": 21},
             {"key": "sprog", "label": "Sprog-plus", "process_id": 22}]


def test_case_page_puts_then_loads_runs_with_steps(as_user, api):
    put = api.put("/api/v2/cases/sbsys/26-001").respond(
        json={"case": CASE, "runs": [run_row(1)], "workflows": WORKFLOWS}
    )
    runs = api.get("/api/v2/runs/").respond(json=page([
        run_row(1, steps=[step(501, 0, run_id=1), step(502, 1, "failed", run_id=1)]),
        run_row(2, steps=[step(501, 0, run_id=2)]),
        run_row(3, 30, process_name="Andet", steps=[step(900, 0, "action_required", run_id=3)]),
    ]))
    d = as_user("az90001").get("/bff/cases/sbsys/26-001").json()
    assert put.calls.last.request.headers["x-action"] == "ensure-case"
    p = dict(params_of(runs.calls.last))
    assert p == {"case_system": "sbsys", "case_id": "C1", "size": "100"}
    assert put.calls.last.request.headers["x-user-assertion"] != runs.calls.last.request.headers["x-user-assertion"]
    assert d["case"]["case_number"] == "26-001"
    assert [(g["label"], len(g["runs"])) for g in d["groups"]] == [("Godkendelsesflow", 2), ("Sprog-plus", 0), ("Andet", 1)]
    g = d["groups"][0]
    assert [c["step_id"] for c in g["steps"]] == [501, 502]
    run1 = next(r for r in g["runs"] if r["id"] == 1)
    assert run1["steps"][1]["rerun_url"] == "/bff/cases/sbsys/C1/runs/101/rerun"
    assert run1["steps"][1]["action_element"]["actions"][0]["ref"] == "signed.ref"
    assert run1["steps"][0]["icon"] == "<svg/>"
    run2 = next(r for r in g["runs"] if r["id"] == 2)
    assert run2["steps"][1] is None  # aligned to the group's step columns
    assert d["urls"]["actions"] == "/bff/cases/sbsys/C1/actions"
    assert d["urls"]["start"] == "/bff/cases/sbsys/C1/workflows"
    assert [w["key"] for w in d["workflows"]] == ["godkendelse", "sprog"]
    # "Se i oversigten" only where a single-workflow overview exists (seed: Godkendelsesflow)
    assert g["overview_url"] == "/group/1/overview/1"
    assert d["groups"][1]["overview_url"] is None
    all_urls = [v for v in d["urls"].values() if v] + [s["rerun_url"] for r in g["runs"] for s in r["steps"] if s and "rerun_url" in s]
    assert all(u.startswith("/") and not u.startswith("//") for u in all_urls)


def test_case_page_404(as_user, api):
    api.put("/api/v2/cases/sbsys/nope").respond(status_code=404, json={"detail": "Not found"})
    r = as_user("az90001").get("/bff/cases/sbsys/nope")
    assert r.status_code == 404 and r.json()["error"] == "not_found"


def test_case_page_rejects_odd_segments(as_user, api):
    c = as_user("az90001")
    assert c.get("/bff/cases/sbsys/..%2F..%2Fadmin").status_code == 404


def test_case_page_without_runner_hides_start_and_buttons(as_user, api):
    api.put("/api/v2/cases/sbsys/C1").respond(json={"case": CASE, "runs": [], "workflows": WORKFLOWS})
    api.get("/api/v2/runs/").respond(json=page([run_row(1, steps=[step(502, 1, "failed", run_id=1)])]))
    d = as_user("az90032").get("/bff/cases/sbsys/C1").json()
    assert d["can_start"] is False and d["workflows"] == [] and d["urls"]["start"] is None
    s = d["groups"][0]["runs"][0]["steps"][0]
    assert s["action_element"]["actions"] == [] and "rerun_url" not in s


def test_case_actions_and_rerun_require_runner(as_user, api):
    act = api.post("/api/v2/actions/execute").respond(json={"type": "close", "message": "Sendt"})
    rr = api.post("/api/v2/step-runs/101/rerun").respond(json={"rerun_result": "success"})
    searcher = as_user("az90032")
    assert searcher.post("/bff/cases/sbsys/C1/actions", json={"ref": "r"}).status_code == 403
    assert searcher.post("/bff/cases/sbsys/C1/runs/101/rerun").status_code == 403
    assert not act.called and not rr.called
    puf = as_user("az90021")  # viewer => runner
    r = puf.post("/bff/cases/sbsys/C1/actions", json={"ref": "signed.ref", "formData": {"x": 1}})
    assert r.status_code == 200 and r.json() == {"type": "close", "message": "Sendt"}
    assert body_of(act.calls.last) == {"ref": "signed.ref", "formData": {"x": 1}}
    assert act.calls.last.request.headers["x-action"] == "execute-action"
    assert puf.post("/bff/cases/sbsys/C1/runs/101/rerun").json() == {"rerun_result": "success"}


def test_case_action_view_with_extra_errors_passes_through(as_user, api):
    view = {"type": "view", "view": {"title": "Sprogvurdering", "schema": {}, "uiSchema": {}, "formData": {"a": ""},
                                     "extraErrors": {"a": {"__errors": ["Udfyld feltet"]}}, "actions": []}}
    api.post("/api/v2/actions/execute").respond(json=view)
    assert as_user("az90001").post("/bff/cases/sbsys/C1/actions", json={"ref": "x"}).json() == view


def test_case_action_conflict_keeps_api_message(as_user, api):
    api.post("/api/v2/actions/execute").respond(status_code=409, json={"detail": "Opgaven er allerede sendt"})
    r = as_user("az90001").post("/bff/cases/sbsys/C1/actions", json={"ref": "x"})
    assert r.status_code == 409
    assert r.json() == {"error": "conflict", "upstream_status": 409, "detail": "Opgaven er allerede sendt"}


def test_case_action_spiff_error_is_502(as_user, api):
    api.post("/api/v2/actions/execute").respond(status_code=502, json={"detail": "Spiff"})
    r = as_user("az90001").post("/bff/cases/sbsys/C1/actions", json={"ref": "x"})
    assert r.status_code == 502 and r.json() == {"error": "upstream", "upstream_status": 502}


def test_start_workflow_requires_runner(as_user, api):
    post = api.post("/api/v2/cases/sbsys/C1/runs").respond(status_code=201, json=run_row(9, steps=[]))
    assert as_user("az90032").post("/bff/cases/sbsys/C1/workflows", json={"workflow": "godkendelse"}).status_code == 403
    assert not post.called
    r = as_user("az90001").post("/bff/cases/sbsys/C1/workflows", json={"workflow": "godkendelse"})
    assert r.status_code == 201 and r.json()["id"] == 9
    assert body_of(post.calls.last) == {"workflow": "godkendelse"}


def test_start_unknown_workflow_is_400(as_user, api):
    api.post("/api/v2/cases/sbsys/C1/runs").respond(status_code=400, json={"detail": "unknown workflow"})
    r = as_user("az90001").post("/bff/cases/sbsys/C1/workflows", json={"workflow": "x"})
    assert r.status_code == 400


def test_my_cases_with_assigned_runs(as_user, api):
    cases = api.get("/api/v2/cases").respond(json=page([CASE]))
    api.get("/api/v2/me/access").respond(
        json={"az_ident": "az90021", "cases": [], "participant_runs": [7, 8, 9], "visible_run_count": 3}
    )
    api.get("/api/v2/runs/7").respond(json=run_row(7, access={"sources": ["participant"]}, steps=[]))
    api.get("/api/v2/runs/8").respond(json=run_row(8, access={"sources": ["case", "participant"]}))
    api.get("/api/v2/runs/9").respond(status_code=404, json={})
    facets = api.get("/api/v2/runs/facets").respond(json=[{"value": "Skole D", "label": "Skole D", "count": 1}])
    r = as_user("az90021").post("/bff/me/cases", json={"q": "26-0", "enhed": "Skole A", "page": 2})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["cases"]["items"][0]["url"] == "/cases/sbsys/C1"
    assert [run["id"] for run in d["assigned"]["runs"]] == [7]
    assert "steps" not in d["assigned"]["runs"][0]
    assert d["enheder"] == ["Skole A", "Skole D"]
    p = dict(params_of(cases.calls.last))
    assert p == {"q": "26-0", "enhed": "Skole A", "page": "2", "size": "20"}
    assert dict(params_of(facets.calls.last)) == {"field": "meta.enhed"}


def test_run_view_has_steps_and_buttons_for_the_run(as_user, api):
    step = {"id": 70, "step_id": 1, "step_index": 0, "name": "PUF", "status": "failed", "can_rerun": True,
            "action_element": {"title": "PUF", "actions": [{"ref": "r", "label": "Åbn opgave", "expects": "view"}]}}
    api.get("/api/v2/runs/7").respond(json={"id": 7, "process_name": "Sprog+", "status": "running", "steps": [step]})
    body = as_user("az90021").get("/bff/runs/7").json()
    assert body["urls"] == {"actions": "/bff/runs/7/actions"}
    assert body["run"]["process_name"] == "Sprog+"
    assert body["run"]["steps"][0]["rerun_url"] == "/bff/runs/7/steps/70/rerun"
    assert body["run"]["steps"][0]["action_element"]["actions"][0]["ref"] == "r"


def test_run_view_404_when_not_visible(as_user, api):
    api.get("/api/v2/runs/7").respond(404, json={"detail": "Process run not found"})
    assert as_user("az90002").get("/bff/runs/7").status_code == 404


def test_run_view_action_is_sent_to_the_api(as_user, api):
    route = api.post("/api/v2/actions/execute").respond(json={"type": "close", "message": "Opgaven er sendt."})
    response = as_user("az90021").post("/bff/runs/7/actions", json={"ref": "r", "formData": {"a": 1}})
    assert response.json() == {"type": "close", "message": "Opgaven er sendt."}
    assert route.called


def test_my_cases_get_has_no_search(as_user, api):
    cases = api.get("/api/v2/cases").respond(json=page([]))
    api.get("/api/v2/me/access").respond(json={"az_ident": "x", "cases": [], "participant_runs": [], "visible_run_count": 0})
    as_user("az90001").get("/bff/me/cases?q=secret&run_status=failed")
    p = dict(params_of(cases.calls.last))
    assert "q" not in p and p["run_status"] == "failed"


def test_my_cases_upstream_error(as_user, api):
    api.get("/api/v2/cases").mock(side_effect=httpx.ReadTimeout("slow"))
    r = as_user("az90001").post("/bff/me/cases", json={})
    assert r.status_code == 502


START_FORM = {"schema": {"type": "object", "properties": {"skoleleder": {"type": "string"}}}, "uiSchema": {}}


def test_start_form_is_passed_through(as_user, api):
    get = api.get("/api/v2/cases/sbsys/C1/workflows/sprog-plus/start-form").respond(json=START_FORM)
    url = "/bff/cases/sbsys/C1/workflows/sprog-plus/start-form"
    assert as_user("az90032").get(url).status_code == 403
    assert not get.called
    r = as_user("az90011").get(url)
    assert r.status_code == 200 and r.json() == START_FORM
    assert get.calls.last.request.headers["x-action"] == "get-start-form"


def test_start_sends_form_data(as_user, api):
    start = api.post("/api/v2/cases/sbsys/C1/runs").respond(status_code=201, json=run_row(9))
    form = {"skoleleder": "az90001", "puf_gruppe": "9001"}
    r = as_user("az90011").post("/bff/cases/sbsys/C1/workflows", json={"workflow": "sprog-plus", "formData": form})
    assert r.status_code == 201
    assert body_of(start.calls.last) == {"workflow": "sprog-plus", "formData": form}


def test_invalid_start_form_keeps_422_and_field_errors(as_user, api):
    errors = {"skoleleder": {"__errors": ["Feltet skal udfyldes."]}}
    route = api.post("/api/v2/cases/sbsys/C1/runs")
    route.respond(status_code=422, json={"detail": "Ikke udfyldt korrekt.", "extraErrors": errors})
    body = {"workflow": "sprog-plus", "formData": {}}
    r = as_user("az90011").post("/bff/cases/sbsys/C1/workflows", json=body)
    assert r.status_code == 422 and r.json()["extraErrors"] == errors
    # FastAPI's own 422 (a contract error) is still an upstream error.
    route.respond(status_code=422, json={"detail": [{"loc": ["body"], "msg": "x"}]})
    assert as_user("az90011").post("/bff/cases/sbsys/C1/workflows", json=body).status_code == 502


def test_documents_are_passed_through_for_runners(as_user, api):
    docs = {"documents": [{"id": "C1-D1", "title": "Henvisning", "date": "2026-11-28"}]}
    api.get("/api/v2/cases/sbsys/C1/documents").respond(json=docs)
    assert as_user("az90011").get("/bff/cases/sbsys/C1/documents").json() == docs
    api.get("/api/v2/cases/sbsys/C2/documents").respond(404, json={"detail": "Case not found"})
    assert as_user("az90011").get("/bff/cases/sbsys/C2/documents").status_code == 404
