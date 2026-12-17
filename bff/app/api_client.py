"""HTTP client for Process_Dashboard_API ``/api/v2`` (docs/contract-api-v2.md).

Every call carries exactly these headers, built here and nowhere else:

- ``X-API-Key``: the BFF's key (role ``bff``)
- ``X-User-Assertion``: ES256 JWT with the user's az-ident, minted per call
- ``x-action``: kebab-case audit name of the call
- ``accept: application/json``

Nothing from the browser request is ever forwarded: the client never sees the
incoming request, only the az-ident from the signed session.
"""

from __future__ import annotations

import logging
from typing import Any, Iterable

import httpx

from .assertion import mint_assertion
from .config import settings

log = logging.getLogger("app.api")

Params = list[tuple[str, str]]


class UpstreamError(Exception):
    """The API answered non-2xx, not JSON, or could not be reached."""

    def __init__(self, status_code: int | None, message: str, body: Any = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.body = body


def _detail(body: Any) -> str | None:
    if isinstance(body, dict):
        detail = body.get("detail")
        if isinstance(detail, str):
            return detail
        if detail is not None:
            return str(detail)[:500]
    return None


def notify_login(az_ident: str) -> bool:
    """Tell the API that the user has logged in (``POST /api/v2/me/login``).

    The API then looks up the user's security groups again. Called once per
    login, from a sync dependency, so this is a blocking call. A failure is
    logged and does not stop the login: the API fails closed (no group access)
    and looks the groups up on the next call.

    Returns:
        True if the API answered 2xx.
    """
    try:
        headers = ApiClient(az_ident)._headers("login")
        with httpx.Client(timeout=settings.api_timeout) as client:
            response = client.post(f"{settings.api_base_url}/api/v2/me/login", headers=headers)
    except Exception as exc:  # noqa: BLE001 - the login must not fail because of this call
        log.warning("login notification to the API failed: %s", exc.__class__.__name__)
        return False
    if response.status_code >= 300:
        log.warning("login notification to the API failed: HTTP %s", response.status_code)
        return False
    try:
        if (response.json() or {}).get("group_lookup_failed"):
            log.warning("the API could not look up the user's security groups at login")
    except ValueError:
        pass
    return True


class ApiClient:
    def __init__(self, az_ident: str, *, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.az_ident = az_ident
        self._transport = transport

    def _headers(self, action: str) -> dict[str, str]:
        key = settings.api_key
        if not key:
            raise UpstreamError(None, "BFF API key is not configured")
        return {
            "X-API-Key": key,
            "X-User-Assertion": mint_assertion(self.az_ident),
            "x-action": action,
            "accept": "application/json",
        }

    async def request(
        self,
        method: str,
        path: str,
        *,
        action: str,
        params: Params | None = None,
        json_body: Any = None,
    ) -> Any:
        url = f"{settings.api_base_url}{path}"
        headers = self._headers(action)
        try:
            async with httpx.AsyncClient(timeout=settings.api_timeout, transport=self._transport) as client:
                response = await client.request(method, url, params=params, json=json_body, headers=headers)
        except httpx.HTTPError as exc:
            raise UpstreamError(None, f"{method} {path}: {exc.__class__.__name__}") from exc
        body: Any = None
        try:
            body = response.json()
        except ValueError:
            body = None
        if response.status_code >= 300:
            raise UpstreamError(
                response.status_code,
                f"HTTP {response.status_code} for {method} {path}" + (f": {_detail(body)}" if _detail(body) else ""),
                body,
            )
        if body is None and response.status_code != 204:
            raise UpstreamError(response.status_code, f"{method} {path}: response is not JSON")
        return body

    # --- runs -------------------------------------------------------------------

    async def runs(self, params: Params) -> dict:
        return await self.request("GET", "/api/v2/runs/", action="get-runs", params=params)

    async def runs_overview(self, params: Params) -> dict:
        return await self.request("GET", "/api/v2/runs/overview", action="get-runs-overview", params=params)

    async def run(self, run_id: str | int, *, action: str = "get-run") -> dict:
        return await self.request("GET", f"/api/v2/runs/{run_id}", action=action)

    async def counts(self, filters: dict[str, Any], buckets: dict[str, dict[str, Any]]) -> dict:
        return await self.request(
            "POST", "/api/v2/runs/counts", action="get-run-counts", json_body={"filters": filters, "buckets": buckets}
        )

    async def facets(self, field: str, params: Params) -> list:
        return await self.request(
            "GET", "/api/v2/runs/facets", action="get-run-facets", params=[("field", field), *params]
        )

    async def rerun(self, step_run_id: str | int) -> Any:
        return await self.request("POST", f"/api/v2/step-runs/{step_run_id}/rerun", action="rerun")

    async def execute_action(self, ref: str, form_data: dict) -> dict:
        return await self.request(
            "POST", "/api/v2/actions/execute", action="execute-action", json_body={"ref": ref, "formData": form_data}
        )

    # --- user and cases -----------------------------------------------------------

    async def me_access(self) -> dict:
        return await self.request("GET", "/api/v2/me/access", action="get-my-access")

    async def cases(self, params: Params) -> dict:
        return await self.request("GET", "/api/v2/cases", action="get-cases", params=params)

    async def ensure_case(self, case_system: str, case_ref: str) -> dict:
        return await self.request(
            "PUT", f"/api/v2/cases/{_seg(case_system)}/{_seg(case_ref)}", action="ensure-case"
        )

    async def start_form(self, case_system: str, case_id: str, workflow: str) -> dict:
        """The workflow's start form: ``{"schema", "uiSchema"}``; ``schema`` is null without one."""
        return await self.request(
            "GET",
            f"/api/v2/cases/{_seg(case_system)}/{_seg(case_id)}/workflows/{_seg(workflow)}/start-form",
            action="get-start-form",
        )

    async def documents(self, case_system: str, case_id: str) -> dict:
        """The case's documents for the start form's document picker: ``{"documents": [...]}``."""
        return await self.request(
            "GET", f"/api/v2/cases/{_seg(case_system)}/{_seg(case_id)}/documents", action="get-case-documents"
        )

    async def start_workflow(
        self, case_system: str, case_id: str, workflow: str, form_data: dict | None = None
    ) -> dict:
        """Start a run. ``form_data`` is the start form's data; the API validates it
        and sends it to the model's message start event in Spiff."""
        body: dict[str, Any] = {"workflow": workflow}
        if form_data is not None:
            body["formData"] = form_data
        return await self.request(
            "POST",
            f"/api/v2/cases/{_seg(case_system)}/{_seg(case_id)}/runs",
            action="start-workflow",
            json_body=body,
        )


def _seg(value: str) -> str:
    """One URL path segment, percent-encoded (no path traversal into other routes)."""
    from urllib.parse import quote

    return quote(str(value), safe="")


def to_params(filters: dict[str, Any]) -> Params:
    """RunFilters dict -> query params. Lists become repeated params (meta_filter)."""
    out: Params = []
    for key, value in filters.items():
        if value is None or value == "" or value == []:
            continue
        if isinstance(value, (list, tuple)):
            out.extend((key, str(v)) for v in value)
        elif isinstance(value, bool):
            out.append((key, "true" if value else "false"))
        else:
            out.append((key, str(value)))
    return out


def iter_items(page: Any) -> Iterable[dict]:
    if isinstance(page, dict):
        return [i for i in page.get("items") or [] if isinstance(i, dict)]
    return []
