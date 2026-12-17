"""Overview logic: user state -> RunFilters, and API data -> table JSON.

The browser sends its state (quick filter, Tilpas filter, dropdowns, search,
sorting, page) as a JSON body. The BFF turns it into RunFilters for the API:

    default_query (or the user's preset)  <- base, K1.9 / K1.19
    + quick filter query (from config, by index; never from the browser)
    + Tilpas filter (run_status, period)
    + Workflow / Enhed dropdowns (process_id, meta_filter)
    + failed_at (only with one workflow type)
    + q (search, at least minimum_search_query_length characters)
    + order_by / sort_direction (only allowed fields), page, size

K1.18: without ROLE_OVERVIEW_SEARCHER, everything but sorting and paging is
ignored, so the user only ever sees the default_query view.
"""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from .api_client import ApiClient, iter_items, to_params
from .auth import CurrentUser
from .mask import apply_mask, get_path
from .models import ProcessOverview
from .options import ProcessOverviewOptions, QuickFilter, RunStatus

DEFAULT_ORDER_BY = "entity_id"
_STEP_ID_RE = re.compile(r"^\d+$")
_COMMA_KEYS = {"run_status", "step_status"}


# --- request models -----------------------------------------------------------


class Period(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: Literal["created", "started", "finished"]
    from_date: Optional[date] = Field(default=None, alias="from")
    to_date: Optional[date] = Field(default=None, alias="to")


class OverviewState(BaseModel):
    """What the browser may choose. Unknown keys are a 422."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    quick: Optional[int] = Field(default=None, ge=0)
    run_status: list[RunStatus] = []
    period: Optional[Period] = None
    failed_at: Optional[str] = Field(default=None, max_length=32)
    processes: list[int] = Field(default=[], max_length=100)
    meta: dict[str, list[str]] = {}
    q: Optional[str] = Field(default=None, max_length=200)
    order_by: Optional[str] = Field(default=None, max_length=100)
    sort_direction: Optional[Literal["asc", "desc"]] = None
    page: int = Field(default=1, ge=1, le=100000)


class FacetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    field: str = Field(max_length=100)
    state: OverviewState = OverviewState()


class BadState(ValueError):
    """The state cannot be applied to this overview (answered as 400)."""


# --- workflow types (processes) ------------------------------------------------


@dataclass
class ProcessInfo:
    id: int
    label: str


@dataclass
class _ProcessCache:
    by_name: dict[str, int] = field(default_factory=dict)
    labels: dict[int, str] = field(default_factory=dict)
    fetched_at: float = 0.0


_cache = _ProcessCache()
_CACHE_TTL = 600.0


def _remember(facets: Any) -> None:
    for f in facets if isinstance(facets, list) else []:
        try:
            pid = int(f.get("value"))
        except (TypeError, ValueError, AttributeError):
            continue
        label = f.get("label")
        if isinstance(label, str) and label:
            _cache.by_name[label] = pid
            _cache.labels[pid] = label
    _cache.fetched_at = time.monotonic()


def remember_workflow_types(workflows: Any) -> None:
    """WorkflowType rows from the case page also teach us process names."""
    for w in workflows if isinstance(workflows, list) else []:
        if isinstance(w, dict) and w.get("process_id") is not None and w.get("label"):
            try:
                pid = int(w["process_id"])
            except (TypeError, ValueError):
                continue
            _cache.labels.setdefault(pid, str(w["label"]))


def reset_process_cache() -> None:
    global _cache
    _cache = _ProcessCache()


async def resolve_processes(client: ApiClient, opts: ProcessOverviewOptions) -> list[ProcessInfo]:
    """Configured workflow types as ids + labels.

    Names are looked up in ``GET /api/v2/runs/facets?field=process_id`` (label =
    process name). Process ids are global, so the lookup is cached for all
    users. A name the user cannot see any run of stays unresolved: the user has
    no visible runs of it anyway.
    """
    refs = opts.process_refs
    unresolved = [r for r in refs if r.id is None and r.name not in _cache.by_name]
    stale = _cache.fetched_at == 0.0 or time.monotonic() - _cache.fetched_at > _CACHE_TTL
    missing_labels = [r for r in refs if r.id is not None and not r.label and r.id not in _cache.labels]
    if unresolved or (missing_labels and stale):
        _remember(await client.facets("process_id", []))
    out: list[ProcessInfo] = []
    for r in refs:
        pid = r.id if r.id is not None else _cache.by_name.get(r.name or "")
        if pid is None or any(p.id == pid for p in out):
            continue
        out.append(ProcessInfo(id=pid, label=r.label or r.name or _cache.labels.get(pid) or f"Workflow {pid}"))
    return out


# --- presets and filters ---------------------------------------------------------


def active_preset(opts: ProcessOverviewOptions, user: CurrentUser):
    for preset in opts.presets:
        if user.is_granted(preset.role):
            return preset
    return None


def base_query(opts: ProcessOverviewOptions, user: CurrentUser) -> dict[str, Any]:
    preset = active_preset(opts, user)
    return dict(preset.default_query if preset else opts.data.default_query)


def quick_filters(opts: ProcessOverviewOptions, user: CurrentUser) -> list[QuickFilter]:
    preset = active_preset(opts, user)
    if preset is not None and preset.quick_filters is not None:
        return list(preset.quick_filters)
    return list(opts.quick_filters)


def is_locked(user: CurrentUser) -> bool:
    """K1.18: filtering and search beyond default_query need SEARCHER."""
    return not user.can_search


def _normalize(query: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in query.items():
        if key == "meta_filter":
            out[key] = [str(v) for v in (value if isinstance(value, list) else [value])]
        elif isinstance(value, list):
            out[key] = ",".join(str(v) for v in value)
        else:
            out[key] = str(value)
    return out


def default_sort(opts: ProcessOverviewOptions) -> tuple[str, str]:
    if opts.data.default_sort:
        return opts.data.default_sort.order_by, opts.data.default_sort.sort_direction
    return DEFAULT_ORDER_BY, "desc"


def allowed_order_by(opts: ProcessOverviewOptions, single: bool) -> set[str]:
    """Fixed allowed fields; step fields are checked by pattern (see is_allowed_order)."""
    allowed = {DEFAULT_ORDER_BY, default_sort(opts)[0]}
    allowed |= {c.data for c in opts.columns if c.is_sortable}
    allowed.add("deadline")  # the run's last deadline, a fixed column in every overview
    if not single:
        allowed.add("process_name")
    return allowed


def is_allowed_order(opts: ProcessOverviewOptions, order_by: str, single: bool) -> bool:
    if order_by in allowed_order_by(opts, single):
        return True
    if single and order_by.startswith("step:") and opts.sort and opts.sort.step_fields:
        ident, _, fld = order_by[5:].partition(".")
        return bool(_STEP_ID_RE.match(ident)) and fld in opts.sort.step_fields
    return False


def meta_dimensions(opts: ProcessOverviewOptions) -> dict[str, str]:
    """data path (meta.enhed) -> meta_filter field (enhed)."""
    return {d.data: d.data[5:] for d in opts.dimension_filters if d.type == "meta" and d.data}


@dataclass
class Built:
    filters: dict[str, Any]
    single: bool
    process_ids: list[int]
    locked: bool
    order_by: str
    sort_direction: str


def build_filters(
    opts: ProcessOverviewOptions,
    user: CurrentUser,
    state: OverviewState,
    processes: list[ProcessInfo],
    *,
    exclude: str | None = None,
    paging: bool = True,
) -> Built:
    """Effective RunFilters for the API. ``exclude`` leaves out one dimension
    (``process_id`` or ``meta.<field>``) so its facet counts show the other filters."""
    locked = is_locked(user)
    if locked:
        state = OverviewState(order_by=state.order_by, sort_direction=state.sort_direction, page=state.page)

    filters = _normalize(base_query(opts, user))

    qfs = quick_filters(opts, user)
    if state.quick is not None:
        if state.quick >= len(qfs):
            raise BadState(f"unknown quick filter {state.quick}")
        filters.update(_normalize(qfs[state.quick].query))

    if state.run_status:
        filters["run_status"] = ",".join(state.run_status)

    if state.period and (state.period.from_date or state.period.to_date):
        if state.period.from_date:
            filters[f"{state.period.field}_after"] = state.period.from_date.isoformat()
        if state.period.to_date:
            filters[f"{state.period.field}_before"] = state.period.to_date.isoformat()

    allowed_ids = [p.id for p in processes]
    selected = [pid for pid in state.processes if pid in allowed_ids] if exclude != "process_id" else []
    effective = selected or allowed_ids
    filters["process_id"] = ",".join(str(p) for p in effective)
    single = len(effective) == 1

    if single and state.failed_at and opts.filter and opts.filter.failed_at:
        if not _STEP_ID_RE.match(state.failed_at):
            raise BadState("failed_at must be a step id")
        filters["failed_at"] = state.failed_at
    elif not single:
        filters.pop("failed_at", None)

    dims = meta_dimensions(opts)
    for data_path, values in state.meta.items():
        if data_path not in dims:
            raise BadState(f"unknown dimension {data_path}")
        if data_path == exclude:
            continue
        clean = [v for v in values if isinstance(v, str) and v][:50]
        if clean:
            filters.setdefault("meta_filter", [])
            filters["meta_filter"] = [*filters["meta_filter"], *(f"{dims[data_path]}:{v}" for v in clean)]

    q = (state.q or "").strip()
    if opts.search and len(q) >= opts.search.minimum_search_query_length:
        filters["q"] = q

    order_by, direction = default_sort(opts)
    if paging:
        if state.order_by:
            if not is_allowed_order(opts, state.order_by, single):
                raise BadState(f"cannot sort by {state.order_by}")
            order_by = state.order_by
            direction = state.sort_direction or "asc"
        elif state.sort_direction:
            direction = state.sort_direction
        filters["order_by"] = order_by
        filters["sort_direction"] = direction
        filters["page"] = str(state.page)
        filters["size"] = str(opts.data.page_size)

    return Built(
        filters=filters,
        single=single,
        process_ids=effective,
        locked=locked,
        order_by=order_by,
        sort_direction=direction,
    )


# --- URLs (R1: always relative) -------------------------------------------------


def overview_path(group_id: int, overview_id: int) -> str:
    return f"/bff/group/{group_id}/overview/{overview_id}"


def raw_value_url(group_id: int, overview_id: int, run_id: Any, field_path: str) -> str:
    return f"{overview_path(group_id, overview_id)}/data/{run_id}/raw-data/{field_path}"


def rerun_url(group_id: int, overview_id: int, step_run_id: Any) -> str:
    return f"{overview_path(group_id, overview_id)}/runs/{step_run_id}/rerun"


# --- formatting --------------------------------------------------------------------


def column_defs(opts: ProcessOverviewOptions) -> list[dict]:
    return [
        {
            "key": f"c{i}",
            "label": c.label,
            "data": c.data,
            "is_copyable": c.is_copyable,
            "is_sortable": c.is_sortable,
            "is_masked": c.mask is not None,
        }
        for i, c in enumerate(opts.columns)
    ]


def _meta_cells(opts: ProcessOverviewOptions, ov: ProcessOverview, item: dict) -> list[dict]:
    cells = []
    for col in opts.columns:
        value = get_path(item, col.data)
        if col.mask is not None:
            value = apply_mask(col.mask.search, col.mask.replace, value)
        cell: dict[str, Any] = {"value": value}
        if col.is_copyable and item.get("id") is not None:
            cell["raw_value_url"] = raw_value_url(ov.group_id, ov.id, item["id"], col.data)
        cells.append(cell)
    return cells


def step_cell(step: dict, user: CurrentUser, rerun_path) -> dict:
    """One step for the frontend. ``rerun_path(step_run_id)`` builds the relative rerun URL."""
    out = {
        k: step.get(k)
        for k in (
            "id",
            "step_id",
            "step_index",
            "name",
            "status",
            "started_at",
            "finished_at",
            "can_rerun",
            "failure",
            "outcome",
            "due_date",
            "overdue",
            "icon",
        )
    }
    ae = step.get("action_element")
    if isinstance(ae, dict):
        ae = dict(ae)
        # K2.9: users without PROCESS_STEP_RUNNER see no buttons.
        ae["actions"] = list(ae.get("actions") or []) if user.can_run else []
    else:
        ae = None
    out["action_element"] = ae
    if user.can_run and step.get("can_rerun") and step.get("id") is not None:
        out["rerun_url"] = rerun_path(step["id"])
    return out


_ROW_KEYS = (
    "id",
    "process_id",
    "process_name",
    "entity_id",
    "entity_name",
    "status",
    "started_at",
    "finished_at",
    "created_at",
    "case_system",
    "case_id",
    "current_step",
    "step_counts",
    "outcome",
    "deadline",
    "overdue",
)


def step_columns(items: list[dict]) -> list[dict]:
    """Union of the steps on the page, in step_index order."""
    seen: dict[Any, dict] = {}
    for item in items:
        for step in item.get("steps") or []:
            sid = step.get("step_id")
            if sid is None or sid in seen:
                continue
            seen[sid] = {"step_id": sid, "name": step.get("name"), "index": step.get("step_index") or 0}
    return sorted(seen.values(), key=lambda s: (s["index"], str(s["step_id"])))


def format_page(
    page: dict,
    opts: ProcessOverviewOptions,
    ov: ProcessOverview,
    user: CurrentUser,
    built: Built,
) -> dict:
    items = list(iter_items(page))
    steps = step_columns(items) if built.single else []
    rows = []
    for item in items:
        row = {k: item.get(k) for k in _ROW_KEYS}
        row["meta_cells"] = _meta_cells(opts, ov, item)
        sources = (item.get("access") or {}).get("sources") or []
        if "case" in sources and item.get("case_system") and item.get("case_id"):
            row["case_url"] = f"/cases/{item['case_system']}/{item['case_id']}"
        if built.single:
            by_id = {s.get("step_id"): s for s in item.get("steps") or []}
            row["steps"] = [
                step_cell(by_id[c["step_id"]], user, lambda sid: rerun_url(ov.group_id, ov.id, sid))
                if c["step_id"] in by_id
                else None
                for c in steps
            ]
        rows.append(row)
    return {
        "mode": "steps" if built.single else "progress",
        "columns": {"meta": column_defs(opts), "steps": steps},
        "rows": rows,
        "total": page.get("total", 0) if isinstance(page, dict) else 0,
        "page": page.get("page", 1) if isinstance(page, dict) else 1,
        "pages": page.get("pages", 0) if isinstance(page, dict) else 0,
        "size": page.get("size", opts.data.page_size) if isinstance(page, dict) else opts.data.page_size,
        "locked": built.locked,
        "order_by": built.order_by,
        "sort_direction": built.sort_direction,
        "process_ids": built.process_ids,
    }


def empty_page(opts: ProcessOverviewOptions, locked: bool) -> dict:
    order_by, direction = default_sort(opts)
    return {
        "mode": "progress",
        "columns": {"meta": column_defs(opts), "steps": []},
        "rows": [],
        "total": 0,
        "page": 1,
        "pages": 0,
        "size": opts.data.page_size,
        "locked": locked,
        "order_by": order_by,
        "sort_direction": direction,
        "process_ids": [],
    }


# --- route helpers -------------------------------------------------------------------


async def get_data(client: ApiClient, opts, ov, user, state: OverviewState) -> dict:
    processes = await resolve_processes(client, opts)
    if not processes:
        return empty_page(opts, is_locked(user))
    built = build_filters(opts, user, state, processes)
    params = to_params(built.filters)
    page = await (client.runs(params) if built.single else client.runs_overview(params))
    return format_page(page, opts, ov, user, built)


def _common_split(buckets: dict[str, dict[str, Any]]) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """Move keys with the same value in every bucket to the shared filters.

    Each bucket is a complete filter set, so the API's "filters AND bucket"
    gives the same result whether a key sits in one place or the other.
    """
    names = list(buckets)
    if not names:
        return {}, {}
    common = {
        k: v for k, v in buckets[names[0]].items() if all(k in buckets[n] and buckets[n][k] == v for n in names[1:])
    }
    rest = {n: {k: v for k, v in b.items() if k not in common} for n, b in buckets.items()}
    return common, rest


async def get_counts(client: ApiClient, opts, user, state: OverviewState) -> dict:
    """Counts for "Alle", each quick filter and the state itself ("current").

    A quick filter's count is what the user gets by clicking it: search, Tilpas
    filter and dropdowns applied (K1.8). A quick filter that sets run_status
    replaces the Tilpas filter's run_status (K1.9).
    """
    processes = await resolve_processes(client, opts)
    qfs = quick_filters(opts, user)
    names = ["all", "current", *(f"q{i}" for i in range(len(qfs)))]
    if not processes:
        return {"counts": {n: 0 for n in names}}
    buckets: dict[str, dict[str, Any]] = {}
    buckets["all"] = build_filters(opts, user, state.model_copy(update={"quick": None}), processes, paging=False).filters
    buckets["current"] = build_filters(opts, user, state, processes, paging=False).filters
    for i, qf in enumerate(qfs):
        update: dict[str, Any] = {"quick": i}
        if "run_status" in qf.query:
            update["run_status"] = []
        buckets[f"q{i}"] = build_filters(opts, user, state.model_copy(update=update), processes, paging=False).filters
    common, rest = _common_split(buckets)
    result = await client.counts(common, rest)
    counts = {n: int(result.get(n, 0)) if isinstance(result, dict) else 0 for n in names}
    return {"counts": counts}


async def get_facets(client: ApiClient, opts, user, req: FacetRequest) -> list[dict]:
    processes = await resolve_processes(client, opts)
    if req.field == "process_id":
        if len(opts.process_refs) < 2 and not any(d.type == "process" for d in opts.dimension_filters):
            raise BadState("this overview has no workflow dropdown")
    elif req.field not in meta_dimensions(opts):
        raise BadState(f"no dropdown for {req.field}")
    if not processes:
        return []
    built = build_filters(opts, user, req.state, processes, exclude=req.field, paging=False)
    facets = await client.facets(req.field, to_params(built.filters))
    out = []
    labels = {p.id: p.label for p in processes}
    for f in facets if isinstance(facets, list) else []:
        if not isinstance(f, dict):
            continue
        value = f.get("value")
        if req.field == "process_id":
            try:
                pid = int(value)
            except (TypeError, ValueError):
                continue
            if pid not in labels:
                continue
            out.append({"value": str(pid), "label": labels[pid], "count": int(f.get("count") or 0)})
        else:
            out.append({"value": str(value), "label": str(f.get("label") or value), "count": int(f.get("count") or 0)})
    if req.field == "process_id":
        present = {o["value"] for o in out}
        out.extend({"value": str(p.id), "label": p.label, "count": 0} for p in processes if str(p.id) not in present)
    return out


async def gather_limited(coros, limit: int = 8) -> list:
    sem = asyncio.Semaphore(limit)

    async def run(c):
        async with sem:
            return await c

    return await asyncio.gather(*(run(c) for c in coros), return_exceptions=True)
