"""Case page and one run (the run view).

| Route                                         | Role in the BFF     | API call                                  |
|-----------------------------------------------|---------------------|-------------------------------------------|
| GET  /bff/cases/{system}/{case_ref}           | logged in           | PUT /api/v2/cases/{system}/{case_ref} + GET /api/v2/runs/?case_system=&case_id= |
| GET  /bff/cases/{system}/{case_id}/workflows/{workflow}/start-form | PROCESS_STEP_RUNNER | GET /api/v2/cases/{system}/{case_id}/workflows/{workflow}/start-form |
| GET  /bff/cases/{system}/{case_id}/documents  | PROCESS_STEP_RUNNER | GET /api/v2/cases/{system}/{case_id}/documents |
| POST /bff/cases/{system}/{case_id}/workflows  | PROCESS_STEP_RUNNER | POST /api/v2/cases/{system}/{case_id}/runs |
| POST /bff/cases/{system}/{case_id}/actions    | PROCESS_STEP_RUNNER | POST /api/v2/actions/execute              |
| POST /bff/cases/{system}/{case_id}/runs/{step_run}/rerun | PROCESS_STEP_RUNNER | POST /api/v2/step-runs/{id}/rerun |
| GET  /bff/runs/{run}                          | logged in           | GET /api/v2/runs/{run}                    |
| POST /bff/runs/{run}/actions                  | PROCESS_STEP_RUNNER | POST /api/v2/actions/execute              |
| POST /bff/runs/{run}/steps/{step_run}/rerun   | PROCESS_STEP_RUNNER | POST /api/v2/step-runs/{id}/rerun         |
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from sqlmodel import Session, select

from .api_client import ApiClient, UpstreamError, iter_items, to_params
from .auth import CurrentUser, UserRole, can_view, get_user, require_roles
from .db import get_session
from .models import ProcessOverviewGroup
from .options import OptionsError, load_options
from .overview import remember_workflow_types, step_cell, step_columns
from .routes import ActionRequest, execute_action

log = logging.getLogger("app.cases")

router = APIRouter(prefix="/bff")

_SEGMENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-]{0,127}$")
CASE_RUNS_LIMIT = 100


def _check_segment(value: str, what: str) -> str:
    if not _SEGMENT.match(value):
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Unknown {what}")
    return value


def case_path(case_system: str, case_id: str) -> str:
    return f"/cases/{case_system}/{case_id}"


def _case_step_rerun(case_system: str, case_id: str):
    return lambda step_run_id: f"/bff/cases/{case_system}/{case_id}/runs/{step_run_id}/rerun"


def _format_run(run: dict, user: CurrentUser, rerun) -> dict:
    out = {k: v for k, v in run.items() if k != "steps"}
    steps = sorted((s for s in run.get("steps") or [] if isinstance(s, dict)), key=lambda s: s.get("step_index") or 0)
    out["steps"] = [step_cell(s, user, rerun) for s in steps]
    return out


def _group_runs(runs: list[dict], workflows: list[dict]) -> list[dict]:
    """Runs per workflow type: every startable type, plus types that only have runs.

    Each group has ``steps``: the step columns (union of the runs' steps in
    step_index order), and each run's ``steps`` is aligned to them.
    """
    groups: dict[str, dict] = {}
    for w in workflows:
        key = str(w.get("process_id"))
        groups[key] = {"process_id": w.get("process_id"), "label": w.get("label"), "workflow": w.get("key"), "runs": []}
    for run in runs:
        key = str(run.get("process_id"))
        if key not in groups:
            groups[key] = {"process_id": run.get("process_id"), "label": run.get("process_name"), "workflow": None, "runs": []}
        groups[key]["runs"].append(run)
    for g in groups.values():
        g["runs"].sort(key=lambda r: str(r.get("created_at") or ""), reverse=True)
        g["steps"] = step_columns(g["runs"])
        for run in g["runs"]:
            by_id = {s.get("step_id"): s for s in run["steps"]}
            run["steps"] = [by_id.get(c["step_id"]) for c in g["steps"]]
    return list(groups.values())


def _overview_links(db: Session, user: CurrentUser) -> dict[str, str]:
    """Process id or name -> the first viewable overview showing only that workflow type."""
    links: dict[str, str] = {}
    for group in db.exec(select(ProcessOverviewGroup).order_by(ProcessOverviewGroup.id)).all():
        if not can_view(user, group):
            continue
        overviews = list(group.overviews) if user.is_admin else group.public_overviews()
        for ov in overviews:
            try:
                refs = load_options(ov.options).process_refs
            except OptionsError:
                continue
            if len(refs) != 1:
                continue
            for key in (refs[0].id, refs[0].name):
                if key is not None:
                    links.setdefault(str(key), f"/group/{group.id}/overview/{ov.id}")
    return links


@router.get("/cases/{case_system}/{case_ref}")
async def case_page(
    case_system: str, case_ref: str, user: CurrentUser = Depends(get_user), db: Session = Depends(get_session)
) -> dict:
    """Ensure the case page exists (idempotent PUT; created on first visit), then
    load the case's visible runs with steps, icons and action elements."""
    _check_segment(case_system, "case system")
    _check_segment(case_ref, "case")
    client = ApiClient(user.az_ident)
    result = await client.ensure_case(case_system, case_ref)
    case = result.get("case") if isinstance(result, dict) else None
    if not isinstance(case, dict):
        raise UpstreamError(200, "unexpected case response")
    workflows = [w for w in result.get("workflows") or [] if isinstance(w, dict)]
    remember_workflow_types(workflows)
    case_id = str(case.get("case_id") or case_ref)
    page = await client.runs(
        to_params({"case_system": case_system, "case_id": case_id, "size": CASE_RUNS_LIMIT})
    )
    runs = [_format_run(r, user, _case_step_rerun(case_system, case_id)) for r in iter_items(page)]
    groups = _group_runs(runs, workflows)
    links = _overview_links(db, user)
    for g in groups:
        g["overview_url"] = links.get(str(g["process_id"])) or links.get(str(g["label"]))
    return {
        "case": case,
        "groups": groups,
        "workflows": workflows if user.can_run else [],
        "can_start": user.can_run,
        "can_run": user.can_run,
        "truncated": isinstance(page, dict) and (page.get("total") or 0) > len(runs),
        "urls": {
            "self": f"/bff/cases/{case_system}/{case_id}",
            "start": f"/bff/cases/{case_system}/{case_id}/workflows" if user.can_run else None,
            "actions": f"/bff/cases/{case_system}/{case_id}/actions",
            "page": case_path(case_system, case_id),
        },
    }


@router.post("/cases/{case_system}/{case_id}/actions")
async def case_actions(
    case_system: str,
    case_id: str,
    req: ActionRequest,
    user: CurrentUser = Depends(require_roles(UserRole.PROCESS_STEP_RUNNER)),
) -> Any:
    """Step-popup and view buttons on the case page (K3.1). The API checks that
    the run behind ``ref`` is visible to the user."""
    _check_segment(case_system, "case system")
    _check_segment(case_id, "case")
    return await execute_action(ApiClient(user.az_ident), req)


@router.post("/cases/{case_system}/{case_id}/runs/{step_run}/rerun")
async def case_rerun(
    case_system: str,
    case_id: str,
    step_run: int,
    user: CurrentUser = Depends(require_roles(UserRole.PROCESS_STEP_RUNNER)),
) -> Any:
    _check_segment(case_system, "case system")
    _check_segment(case_id, "case")
    return await ApiClient(user.az_ident).rerun(step_run)


@router.get("/runs/{run}")
async def run_view(run: int, user: CurrentUser = Depends(get_user)) -> dict:
    """One run with its steps, for a user who opens it without the case page.
    404 from the API when the run is not visible to the user."""
    data = await ApiClient(user.az_ident).run(run, action="get-run-view")
    if not isinstance(data, dict):
        raise UpstreamError(200, "unexpected run response")
    out = _format_run(data, user, lambda step_run_id: f"/bff/runs/{run}/steps/{step_run_id}/rerun")
    return {"run": out, "urls": {"actions": f"/bff/runs/{run}/actions"}}


@router.post("/runs/{run}/actions")
async def run_actions(
    run: int,
    req: ActionRequest,
    user: CurrentUser = Depends(require_roles(UserRole.PROCESS_STEP_RUNNER)),
) -> Any:
    """Buttons in the run view. The signed ``ref`` names the run and the step, and the
    API checks that the user may act on it."""
    return await execute_action(ApiClient(user.az_ident), req)


@router.post("/runs/{run}/steps/{step_run}/rerun")
async def run_rerun(
    run: int,
    step_run: int,
    user: CurrentUser = Depends(require_roles(UserRole.PROCESS_STEP_RUNNER)),
) -> Any:
    return await ApiClient(user.az_ident).rerun(step_run)


class StartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    workflow: str = Field(min_length=1, max_length=100)
    formData: Optional[dict[str, Any]] = None


@router.get("/cases/{case_system}/{case_id}/workflows/{workflow}/start-form")
async def start_form(
    case_system: str,
    case_id: str,
    workflow: str,
    user: CurrentUser = Depends(require_roles(UserRole.PROCESS_STEP_RUNNER)),
) -> Any:
    """The start form from the model in Spiff. ``schema`` is null when there is none."""
    _check_segment(case_system, "case system")
    _check_segment(case_id, "case")
    _check_segment(workflow, "workflow")
    return await ApiClient(user.az_ident).start_form(case_system, case_id, workflow)


@router.get("/cases/{case_system}/{case_id}/documents")
async def case_documents(
    case_system: str,
    case_id: str,
    user: CurrentUser = Depends(require_roles(UserRole.PROCESS_STEP_RUNNER)),
) -> Any:
    """The case's documents for the document picker in start forms."""
    _check_segment(case_system, "case system")
    _check_segment(case_id, "case")
    return await ApiClient(user.az_ident).documents(case_system, case_id)


@router.post("/cases/{case_system}/{case_id}/workflows", status_code=status.HTTP_201_CREATED)
async def start_workflow(
    case_system: str,
    case_id: str,
    req: StartRequest,
    user: CurrentUser = Depends(require_roles(UserRole.PROCESS_STEP_RUNNER)),
) -> Any:
    _check_segment(case_system, "case system")
    _check_segment(case_id, "case")
    return await ApiClient(user.az_ident).start_workflow(case_system, case_id, req.workflow, req.formData)
