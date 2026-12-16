"""AUTH_MODE=dev-login: log in as a fixed test user without any IdP.

Replaces /login, /callback and /logout where no IdP is available. The picked
user's claims are stored in the session in the same shape as an ID token
(``samaccountname``, name, email and the role claim), so identification,
role mapping and user sync run unchanged.

There is no authentication at all: whoever reaches /login can pick "admin".
Run it only behind an IP allow-list, against test data.
"""

from __future__ import annotations

import html
import time

from fastapi import APIRouter, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse

from .config import settings

SESSION_KEY = "dev_login_claims"

# Same users and role claim values as the mock IdP.
DEV_USERS: dict[str, dict] = {
    "az90000": {"name": "Admin 2.0", "role": ["admin"]},
    "az90001": {"name": "Skoleleder 1", "role": ["viewer", "searcher"]},
    "az90002": {"name": "Skoleleder 2", "role": ["viewer", "searcher"]},
    "az90003": {"name": "Skoleleder 3", "role": ["viewer", "searcher"]},
    "az90004": {"name": "Skoleleder 4", "role": ["viewer", "searcher"]},
    "az90011": {"name": "AF-medarbejder 1", "role": ["viewer", "searcher"]},
    "az90012": {"name": "AF-medarbejder 2", "role": ["viewer", "searcher"]},
    "az90021": {"name": "PUF-medarbejder 1", "role": ["viewer"]},
    "az90022": {"name": "PUF-medarbejder 2", "role": ["viewer"]},
}

router = APIRouter()


def current_claims(request: Request) -> tuple[dict, int]:
    stored = request.session.get(SESSION_KEY)
    if not stored:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "not logged in")
    return stored["raw"], stored["iat"]


@router.get("/login", response_class=HTMLResponse)
def login_page() -> HTMLResponse:
    rows = "".join(
        f'<button name="user" value="{html.escape(key)}">{html.escape(u["name"])} <small>({html.escape(key)}, '
        f'{html.escape(", ".join(u["role"]) or "ingen roller")})</small></button>'
        for key, u in DEV_USERS.items()
    )
    page = (
        "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
        f"<title>Dev-login – {html.escape(settings.site_title)}</title>"
        "<style>body{font:16px system-ui;max-width:30rem;margin:3rem auto;padding:0 1rem}"
        "button{display:block;width:100%;margin:.4rem 0;padding:.7rem;text-align:left;font:inherit}"
        ".warn{background:#fbebeb;border:1px solid #c33;padding:.6rem;border-radius:6px}</style>"
        "<h1>Dev-login</h1><p class=warn><b>Ingen rigtig login.</b> Vælg en testbruger.</p>"
        f"<form method=post action=/login>{rows}</form>"
    )
    return HTMLResponse(page)


@router.post("/login")
def login(request: Request, user: str = Form(...)) -> RedirectResponse:
    picked = DEV_USERS.get(user)
    if picked is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "unknown test user")
    request.session.clear()
    raw = {
        "sub": user,
        settings.oidc_ident_claim: user,
        "name": picked["name"],
        "email": f"{user}@example.com",
        settings.oidc_roles_claim: list(picked["role"]),
    }
    request.session[SESSION_KEY] = {"raw": raw, "iat": int(time.time())}
    return RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/logout")
def logout(request: Request) -> RedirectResponse:
    request.session.clear()
    return RedirectResponse("/login", status_code=status.HTTP_303_SEE_OTHER)
