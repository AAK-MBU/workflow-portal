"""FastAPI BFF for Procesoverblik 2.0.

Edge routing: /bff/* and /login, /callback, /logout come here; everything
else goes to the SvelteKit frontend.
"""

from __future__ import annotations

import logging

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from sqlmodel import Session
from starlette.middleware.sessions import SessionMiddleware

from .admin import mount_admin
from .api_client import UpstreamError
from .assertion import AssertionKeyError
from .auth import LoginRejected, build_oidc_config, establish_user
from .cases import router as cases_router
from .config import settings
from .db import create_schema, get_session
from .log_filter import install_cpr_scrub_filter
from .routes import router
from .seed import seed_if_empty

install_cpr_scrub_filter()
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("app")

settings.validate()  # R7: refuse to start on an incomplete configuration

docs = {} if settings.enable_docs else {"docs_url": None, "redoc_url": None, "openapi_url": None}
app = FastAPI(title="Procesoverblik 2.0 BFF", **docs)

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.session_secret,
    session_cookie=settings.session_cookie_name,
    same_site="lax",
    https_only=settings.session_https_only,
    max_age=8 * 3600,
)

POST_LOGIN = "/bff/auth/complete"

if settings.auth_mode == "dev-login":
    from .devlogin import router as devlogin_router

    log.warning("AUTH_MODE=dev-login: NO IdP, anyone who reaches /login can pick any test user")
    app.include_router(devlogin_router)
else:
    from oidc_auth.integrations import create_oidc_router

    app.include_router(
        create_oidc_router(build_oidc_config(), prefix="", post_login_redirect=POST_LOGIN, post_logout_redirect="/")
    )


@app.get(POST_LOGIN, include_in_schema=False)
def login_complete(request: Request, db: Session = Depends(get_session)):
    """After the IdP round trip: require the az-ident claim, sync the user."""
    try:
        establish_user(request, db)
    except LoginRejected as exc:
        return HTMLResponse(
            "<!doctype html><meta charset=utf-8><title>Login afvist</title>"
            f"<h1>Login afvist</h1><p>{exc.detail}.</p><p><a href=/logout>Log ud</a></p>",
            status_code=403,
        )
    return RedirectResponse("/", status_code=302)


app.include_router(router)
app.include_router(cases_router)
mount_admin(app)


def upstream_error_response(exc: UpstreamError) -> JSONResponse:
    """R5: upstream errors are 502 with the upstream status.

    Four API answers carry meaning for the UI and keep their status: 404 (not
    visible / unknown, D5), 400 (bad filter or sort, K1.16), 409 (the action
    is no longer possible; the API's message is shown) and 422 with
    ``extraErrors`` (the start form is invalid; shown at the fields).
    """
    if exc.status_code == 404:
        return JSONResponse({"error": "not_found", "upstream_status": 404}, status_code=404)
    if exc.status_code == 409:
        # The step no longer allows the action (e.g. the task was already sent).
        detail = exc.body.get("detail") if isinstance(exc.body, dict) else None
        return JSONResponse(
            {"error": "conflict", "upstream_status": 409, "detail": detail if isinstance(detail, str) else None},
            status_code=409,
        )
    if exc.status_code == 400:
        detail = exc.body.get("detail") if isinstance(exc.body, dict) else None
        return JSONResponse(
            {"error": "bad_request", "upstream_status": 400, "detail": detail if isinstance(detail, str) else None},
            status_code=400,
        )
    if exc.status_code == 422 and isinstance(exc.body, dict) and isinstance(exc.body.get("extraErrors"), dict):
        detail = exc.body.get("detail")
        return JSONResponse(
            {
                "error": "invalid_form",
                "upstream_status": 422,
                "detail": detail if isinstance(detail, str) else None,
                "extraErrors": exc.body["extraErrors"],
            },
            status_code=422,
        )
    return JSONResponse({"error": "upstream", "upstream_status": exc.status_code}, status_code=502)


@app.exception_handler(UpstreamError)
async def _upstream(request: Request, exc: UpstreamError) -> JSONResponse:
    log.error("upstream error on %s %s: %s", request.method, request.url.path, exc)
    return upstream_error_response(exc)


@app.exception_handler(AssertionKeyError)
async def _assertion(request: Request, exc: AssertionKeyError) -> JSONResponse:
    log.error("cannot sign user assertion: %s", exc)
    return JSONResponse({"error": "upstream", "upstream_status": None}, status_code=502)


@app.exception_handler(RequestValidationError)
async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Do not echo the input back (it may contain a CPR number from the search field).
    errors = [{"loc": e.get("loc"), "msg": e.get("msg")} for e in exc.errors()]
    return JSONResponse({"error": "invalid_request", "detail": errors}, status_code=422)


@app.on_event("startup")
def _startup() -> None:
    create_schema()
    seed_if_empty()
    log.info("BFF started (auth_mode=%s, api=%s)", settings.auth_mode, settings.api_base_url)


@app.get("/health", include_in_schema=False)
def health() -> dict:
    # Not routed by the edge (only /bff/ and the OIDC paths are).
    return {"status": "ok"}


__all__ = ["app", "HTTPException"]
