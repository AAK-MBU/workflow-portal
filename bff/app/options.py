"""YAML options of an overview, validated with strict pydantic models.

The format is 1.0's (``metadata_columns``, ``data``, ``search``) extended with
the T1.1 keys from the requirements (``is_copyable``, ``is_sortable``,
``default_sort``, ``quick_filters``, ``presets``, ``sort``, ``filter``) and
with ``processes`` and ``dimension_filters`` for overviews across several
workflow types.

- unknown keys are rejected at every level (``extra="forbid"``)
- types are strict (``page_size: "7"`` is an error)
- query keys (``default_query``, ``quick_filters[].query``) must be RunFilters

Validation runs when an admin saves an overview and when the seed is loaded.
At request time ``load_options`` parses and validates; an invalid stored YAML
answers 500 with the validation error in the log, never silently.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal, Optional, Union

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    StrictStr,
    ValidationError,
    field_validator,
    model_validator,
)

RunStatus = Literal["pending", "running", "completed", "failed", "cancelled"]
StepField = Literal["status", "started_at", "finished_at"]
PeriodField = Literal["created", "started", "finished"]
Tone = Literal["failed", "action_required", "success", "neutral", "ongoing", "overdue", "mine"]

# RunFilters keys a configured query may set (contract section 3).
QUERY_KEYS = {
    "run_status",
    "step_status",
    "failed_at",
    "meta_filter",
    "created_after",
    "created_before",
    "started_after",
    "started_before",
    "finished_after",
    "finished_before",
    "overdue",
    "my_tasks",
}
# Keys whose value is true/false.
BOOL_QUERY_KEYS = {"overdue", "my_tasks"}


def _check_query(value: dict[str, Any]) -> dict[str, Any]:
    unknown = sorted(set(value) - QUERY_KEYS)
    if unknown:
        raise ValueError(f"unknown query key(s) {unknown}; allowed: {sorted(QUERY_KEYS)}")
    for key, v in value.items():
        if key in BOOL_QUERY_KEYS:
            if not isinstance(v, bool):
                raise ValueError(f"{key}: value must be true or false")
            continue
        if isinstance(v, list):
            if not all(isinstance(x, (str, int)) and not isinstance(x, bool) for x in v):
                raise ValueError(f"{key}: list values must be strings")
        elif not isinstance(v, (str, int)) or isinstance(v, bool):
            raise ValueError(f"{key}: value must be a string or a list of strings")
    return value


Query = Annotated[dict[str, Any], Field(default_factory=dict)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Mask(_Strict):
    search: StrictStr
    replace: StrictStr


class MetadataColumn(_Strict):
    label: StrictStr
    data: StrictStr
    mask: Optional[Mask] = None
    is_filterable: StrictBool = False
    is_copyable: StrictBool = False
    is_sortable: StrictBool = False

    @field_validator("data")
    @classmethod
    def _data_path(cls, v: str) -> str:
        if not v.strip() or " " in v:
            raise ValueError("data must be a field path such as meta.cpr or entity_name")
        return v


class SortSpec(_Strict):
    order_by: StrictStr
    sort_direction: Literal["asc", "desc"] = "desc"


class DataOptions(_Strict):
    title: Optional[StrictStr] = None
    page_size: Annotated[StrictInt, Field(ge=1, le=200)] = 10
    default_query: Query
    default_sort: Optional[SortSpec] = None

    @field_validator("default_query")
    @classmethod
    def _q(cls, v: dict) -> dict:
        return _check_query(v)


class QuickFilter(_Strict):
    label: StrictStr
    tone: Tone = "neutral"
    query: Query

    @field_validator("query")
    @classmethod
    def _q(cls, v: dict) -> dict:
        return _check_query(v)


class Preset(_Strict):
    role: StrictStr
    default_query: Query
    quick_filters: Optional[list[QuickFilter]] = None

    @field_validator("default_query")
    @classmethod
    def _q(cls, v: dict) -> dict:
        return _check_query(v)

    @field_validator("role")
    @classmethod
    def _role(cls, v: str) -> str:
        if not v.startswith("ROLE_"):
            raise ValueError("role must be a role name such as ROLE_PROCESS_STEP_RUNNER")
        return v


class SearchOptions(_Strict):
    title: StrictStr
    minimum_search_query_length: Annotated[StrictInt, Field(ge=1, le=50)] = 3


class SortOptions(_Strict):
    step_fields: list[StepField] = []


class StatusSection(_Strict):
    type: Literal["status"]
    title: Optional[StrictStr] = None
    description: Optional[StrictStr] = None
    options: list[RunStatus] = ["pending", "running", "completed", "failed", "cancelled"]


class PeriodSection(_Strict):
    type: Literal["period"]
    title: Optional[StrictStr] = None
    description: Optional[StrictStr] = None
    fields: list[PeriodField] = ["created", "started", "finished"]


Section = Annotated[Union[StatusSection, PeriodSection], Field(discriminator="type")]


class FilterOptions(_Strict):
    title: StrictStr = "Tilpas filter"
    sections: list[Section] = []
    failed_at: StrictBool = False


class ProcessRef(_Strict):
    """A workflow type: by API process id, or by name (resolved via facets)."""

    id: Optional[StrictInt] = None
    name: Optional[StrictStr] = None
    label: Optional[StrictStr] = None

    @model_validator(mode="after")
    def _one(self) -> "ProcessRef":
        if self.id is None and not self.name:
            raise ValueError("a process needs id or name")
        return self


class DimensionFilter(_Strict):
    type: Literal["process", "meta"]
    label: StrictStr
    data: Optional[StrictStr] = None
    searchable: StrictBool = False
    options_from: Literal["values"] = "values"

    @model_validator(mode="after")
    def _data(self) -> "DimensionFilter":
        if self.type == "meta":
            if not self.data or not self.data.startswith("meta.") or len(self.data) <= 5:
                raise ValueError("a meta dimension filter needs data: meta.<field>")
        elif self.data is not None:
            raise ValueError("a process dimension filter takes no data")
        return self


class ProcessOverviewOptions(_Strict):
    processes: Annotated[list[Union[StrictInt, ProcessRef]], Field(min_length=1)]
    metadata_columns: list[MetadataColumn] | dict[str, MetadataColumn]
    data: DataOptions = DataOptions()
    quick_filters: list[QuickFilter] = []
    presets: list[Preset] = []
    search: Optional[SearchOptions] = None
    sort: Optional[SortOptions] = None
    filter: Optional[FilterOptions] = None
    dimension_filters: list[DimensionFilter] = []

    @property
    def columns(self) -> list[MetadataColumn]:
        cols = self.metadata_columns
        return list(cols.values()) if isinstance(cols, dict) else list(cols)

    @property
    def process_refs(self) -> list[ProcessRef]:
        return [ProcessRef(id=p) if isinstance(p, int) else p for p in self.processes]

    @model_validator(mode="after")
    def _cross(self) -> "ProcessOverviewOptions":
        if sum(1 for d in self.dimension_filters if d.type == "process") > 1:
            raise ValueError("at most one dimension filter of type process")
        datas = [d.data for d in self.dimension_filters if d.type == "meta"]
        if len(datas) != len(set(datas)):
            raise ValueError("duplicate meta dimension filter")
        return self


class OptionsError(ValueError):
    pass


def parse_yaml(value: str | None) -> dict:
    if value is None or not value.strip():
        raise OptionsError("Invalid config: options are empty")
    try:
        parsed = yaml.safe_load(value)
    except yaml.YAMLError as exc:
        raise OptionsError(f"Invalid YAML: {exc}") from exc
    if not isinstance(parsed, dict):
        raise OptionsError("Invalid config: options must be a YAML map")
    return parsed


def format_errors(exc: ValidationError) -> str:
    lines = []
    for err in exc.errors():
        loc = ".".join(str(p) for p in err["loc"]) or "(root)"
        lines.append(f"{loc}: {err['msg']}")
    return "Invalid config:\n" + "\n".join(lines)


def load_options(value: str | None) -> ProcessOverviewOptions:
    parsed = parse_yaml(value)
    try:
        return ProcessOverviewOptions.model_validate(parsed)
    except ValidationError as exc:
        raise OptionsError(format_errors(exc)) from exc


def validate_overview_options(value: str | None) -> None:
    load_options(value)
