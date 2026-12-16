"""JSON routes under /bff/ for the user, groups and overviews.

Roles per route (the API decides which runs are visible):

| Route                                        | Role in the BFF                  |
|----------------------------------------------|----------------------------------|
| GET  /bff/me, /bff/groups, /bff/group/{g}     | logged in                        |
| GET  …/overview/{o} (page config)            | logged in                        |
| POST …/data, …/counts, …/facets              | logged in (filters need SEARCHER, K1.18) |
| GET  …/data/{run}/raw-data/{field}           | logged in + field is_copyable    |
| POST …/runs/{step_run}/rerun                 | PROCESS_STEP_RUNNER              |
| POST …/actions                               | PROCESS_STEP_RUNNER              |
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Session, select

from . import overview as ovl
from .api_client import ApiClient
from .auth import CurrentUser, OverviewContext, UserRole, can_view, get_user, overview_access
from .config import settings
from .db import get_session
from .mask import get_path
from .models import ProcessOverview, ProcessOverviewGroup
from .options import OptionsError, ProcessOverviewOptions, load_options

log = logging.getLogger("app.routes")

router = APIRouter(prefix="/bff")


def client_for(user: CurrentUser) -> ApiClient:
    return ApiClient(user.az_ident)


def _options(ov: ProcessOverview) -> ProcessOverviewOptions:
    try:
        return load_options(ov.options)
    except OptionsError as exc:
        log.error("overview %s has invalid options: %s", ov.id, exc)
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Overview configuration is invalid") from exc


def _group_out(group: ProcessOverviewGroup, overviews) -> dict:
    return {
        "id": group.id,
        "label": group.label,
        "overviews": [{"id": o.id, "label": o.label, "published": o.is_published()} for o in overviews],
    }


def _tabs(group: ProcessOverviewGroup, user: CurrentUser) -> list[ProcessOverview]:
    return list(group.overviews) if user.is_admin else group.public_overviews()


@router.get("/me")
def me(user: CurrentUser = Depends(get_user)) -> dict:
    return {
        "az_ident": user.az_ident,
        "name": user.name,
        "stored_roles": user.stored_roles,
        "roles": sorted(user.roles),
        "is_admin": user.is_admin,
        "can_run": user.can_run,
        "can_search": user.can_search,
        "site_title": settings.site_title,
    }


@router.get("/groups")
def groups(user: CurrentUser = Depends(get_user), db: Session = Depends(get_session)) -> dict:
    out = []
    for group in db.exec(select(ProcessOverviewGroup).order_by(ProcessOverviewGroup.id)).all():
        if not can_view(user, group):
            continue
        tabs = _tabs(group, user)
        if tabs:
            out.append(_group_out(group, tabs))
    return {"groups": out}


@router.get("/group/{group}")
def group_show(group: int, user: CurrentUser = Depends(get_user), db: Session = Depends(get_session)) -> dict:
    entity = db.get(ProcessOverviewGroup, group)
    if entity is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")
    if not can_view(user, entity):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Access Denied.")
    return {"group": _group_out(entity, _tabs(entity, user))}


@router.get("/group/{group}/overview/{overview}")
def overview_show(ctx: OverviewContext = Depends(overview_access())) -> dict:
    """Page config, given to the Svelte components as props (R6)."""
    ov, user = ctx.overview, ctx.user
    opts = _options(ov)
    base = ovl.overview_path(ov.group_id, ov.id)
    order_by, direction = ovl.default_sort(opts)
    qfs = ovl.quick_filters(opts, user)
    return {
        "overview": {"id": ov.id, "label": ov.label, "published": ov.is_published()},
        "group": _group_out(ov.group, _tabs(ov.group, user)),
        "title": opts.data.title or ov.label,
        "page_size": opts.data.page_size,
        "columns": ovl.column_defs(opts),
        "quick_filters": [
            {"index": i, "label": q.label, "tone": q.tone, "sets_run_status": "run_status" in q.query,
             "is_failed": str(q.query.get("run_status", "")) == "failed"}
            for i, q in enumerate(qfs)
        ],
        "preset": (p.role if (p := ovl.active_preset(opts, user)) else None),
        "default_sort": {"order_by": order_by, "sort_direction": direction},
        "search": opts.search.model_dump() if opts.search else None,
        "sort": {"step_fields": list(opts.sort.step_fields) if opts.sort else []},
        "filter": opts.filter.model_dump() if opts.filter else None,
        "dimension_filters": [d.model_dump() for d in opts.dimension_filters],
        "process_count": len(opts.process_refs),
        "can_run": user.can_run,
        "can_search": user.can_search,
        "locked": ovl.is_locked(user),
        "urls": {
            "data": f"{base}/data",
            "counts": f"{base}/counts",
            "facets": f"{base}/facets",
            "actions": f"{base}/actions",
        },
    }


def _bad_state(exc: ovl.BadState) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, {"error": "bad_request", "detail": str(exc)})


@router.post("/group/{group}/overview/{overview}/data")
async def data(
    state: ovl.OverviewState | None = None,
    ctx: OverviewContext = Depends(overview_access()),
) -> Any:
    """Table data. Search (q) only ever arrives in this JSON body (R9)."""
    opts = _options(ctx.overview)
    try:
        return await ovl.get_data(client_for(ctx.user), opts, ctx.overview, ctx.user, state or ovl.OverviewState())
    except ovl.BadState as exc:
        raise _bad_state(exc) from exc


@router.post("/group/{group}/overview/{overview}/counts")
async def counts(
    state: ovl.OverviewState | None = None,
    ctx: OverviewContext = Depends(overview_access()),
) -> Any:
    opts = _options(ctx.overview)
    try:
        return await ovl.get_counts(client_for(ctx.user), opts, ctx.user, state or ovl.OverviewState())
    except ovl.BadState as exc:
        raise _bad_state(exc) from exc


@router.post("/group/{group}/overview/{overview}/facets")
async def facets(req: ovl.FacetRequest, ctx: OverviewContext = Depends(overview_access())) -> Any:
    opts = _options(ctx.overview)
    try:
        return {"field": req.field, "options": await ovl.get_facets(client_for(ctx.user), opts, ctx.user, req)}
    except ovl.BadState as exc:
        raise _bad_state(exc) from exc


@router.get("/group/{group}/overview/{overview}/data/{run}/raw-data/{field}")
async def raw_data_field(run: int, field: str, ctx: OverviewContext = Depends(overview_access())) -> dict:
    """Full value of one cell (K1.7). Only is_copyable columns (R3, 403), only
    runs of this overview's workflow types (404). Logged by the API via x-action."""
    opts = _options(ctx.overview)
    if field not in {c.data for c in opts.columns if c.is_copyable}:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Field is not copyable")
    client = client_for(ctx.user)
    run_data = await client.run(run, action=f"get-raw-value-{field.replace('.', '-').replace('_', '-').lower()}")
    processes = await ovl.resolve_processes(client, opts)
    if not isinstance(run_data, dict) or str(run_data.get("process_id")) not in {str(p.id) for p in processes}:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")
    return {"field": field, "value": get_path(run_data, field)}


@router.post("/group/{group}/overview/{overview}/runs/{step_run}/rerun")
async def rerun(step_run: int, ctx: OverviewContext = Depends(overview_access(UserRole.PROCESS_STEP_RUNNER))) -> Any:
    return await client_for(ctx.user).rerun(step_run)


class ActionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ref: str = Field(min_length=1, max_length=8192)
    formData: dict[str, Any] = {}


_RESPONSE_TYPES = {"view", "close", "redirect"}


@router.post("/group/{group}/overview/{overview}/actions")
async def actions(
    req: ActionRequest, ctx: OverviewContext = Depends(overview_access(UserRole.PROCESS_STEP_RUNNER))
) -> Any:
    """Step-popup and view buttons (K3.1). ``ref`` goes to the API unchanged."""
    return await execute_action(client_for(ctx.user), req)


async def execute_action(client: ApiClient, req: ActionRequest) -> dict:
    result = await client.execute_action(req.ref, req.formData)
    if not isinstance(result, dict) or result.get("type") not in _RESPONSE_TYPES:
        from .api_client import UpstreamError

        raise UpstreamError(200, "unexpected action response")
    return result
