"""Session user, role mapping and role hierarchy.

The BFF only identifies the user. Which runs and cases the user may see is
decided by the API (contract section 2). Roles decide what the user may *do*:

- ROLE_PROCESS_STEP_RUNNER: rerun, step/view actions, start workflows
- ROLE_OVERVIEW_SEARCHER: filtering and search beyond ``default_query`` (K1.18)
- ROLE_ADMIN: the admin

The az-ident comes from the ID-token claim ``samaccountname`` (lowercased) and
is kept in the signed session cookie. A login without it is rejected.

Once per login the BFF tells the API (``POST /api/v2/me/login``), which looks up
the user's SBSYS security groups. A login ends every night at
``SESSION_DAILY_EXPIRY`` (Danish time): the session is cleared and the next call
is 401, so the user logs in again and gets fresh groups.
"""

from __future__ import annotations

import logging
import secrets
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Iterable
from zoneinfo import ZoneInfo

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from .api_client import notify_login
from .config import settings
from .db import get_session
from .models import AppUser, ProcessOverview, ProcessOverviewGroup, utcnow

log = logging.getLogger("app.auth")

# Part of the session's "user synced" marker: a restart re-syncs the app_user
# row for sessions that survived it.
_BOOT_ID = secrets.token_hex(4)

SESSION_USER = "pov2_user"

_LOCAL_TZ = ZoneInfo("Europe/Copenhagen")


def next_daily_expiry(now: float | None = None) -> int:
    """The next ``SESSION_DAILY_EXPIRY`` (Danish time) after ``now``, as epoch seconds."""
    local = datetime.fromtimestamp(time.time() if now is None else now, _LOCAL_TZ)
    hour, minute = (int(p) for p in settings.session_daily_expiry.split(":"))
    expiry = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if expiry <= local:
        # Same wall-clock time tomorrow; DST is handled by building it from the date.
        tomorrow = (local + timedelta(days=1)).date()
        expiry = datetime(tomorrow.year, tomorrow.month, tomorrow.day, hour, minute, tzinfo=_LOCAL_TZ)
    return int(expiry.timestamp())


class UserRole(str, Enum):
    USER = "ROLE_USER"
    ADMIN = "ROLE_ADMIN"
    SUPER_ADMIN = "ROLE_SUPER_ADMIN"
    OVERVIEW_EDITOR = "ROLE_OVERVIEW_EDITOR"
    OVERVIEW_VIEWER = "ROLE_OVERVIEW_VIEWER"
    OVERVIEW_SEARCHER = "ROLE_OVERVIEW_SEARCHER"
    PROCESS_STEP_RUNNER = "ROLE_PROCESS_STEP_RUNNER"


_VALID_ROLES = {r.value for r in UserRole}

# 1.0's role_hierarchy, kept as is (D6): VIEWER implies PROCESS_STEP_RUNNER.
ROLE_HIERARCHY: dict[str, list[str]] = {
    UserRole.SUPER_ADMIN.value: [UserRole.ADMIN.value],
    UserRole.ADMIN.value: [
        UserRole.OVERVIEW_EDITOR.value,
        UserRole.OVERVIEW_VIEWER.value,
        UserRole.OVERVIEW_SEARCHER.value,
    ],
    UserRole.OVERVIEW_EDITOR.value: [UserRole.ADMIN.value, UserRole.OVERVIEW_VIEWER.value],
    UserRole.OVERVIEW_VIEWER.value: [UserRole.PROCESS_STEP_RUNNER.value],
    UserRole.OVERVIEW_SEARCHER.value: [],
}


def reachable_roles(roles: Iterable[str]) -> set[str]:
    seen: set[str] = set()
    stack = [str(r.value if isinstance(r, UserRole) else r) for r in roles]
    while stack:
        role = stack.pop()
        if role in seen:
            continue
        seen.add(role)
        stack.extend(ROLE_HIERARCHY.get(role, []))
    return seen


def map_idp_roles(raw_claims: dict) -> list[str]:
    """IdP role claim -> BFF roles via OIDC_ROLE_MAP. A non-list claim maps to no roles."""
    value = raw_claims.get(settings.oidc_roles_claim, [])
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        return []
    out: list[str] = []
    for idp_role in value:
        mapped = settings.oidc_role_map.get(idp_role)
        if mapped is None:
            continue
        for role in mapped if isinstance(mapped, list) else [mapped]:
            if role in _VALID_ROLES and role not in out:
                out.append(role)
    return out


def ident_from_claims(raw: dict) -> str | None:
    value = raw.get(settings.oidc_ident_claim)
    if not isinstance(value, str) or not value.strip():
        return None
    return value.strip().lower()


@dataclass
class CurrentUser:
    az_ident: str
    name: str | None
    stored_roles: list[str]
    roles: set[str] = field(default_factory=set)  # reachable, incl. ROLE_USER

    def is_granted(self, role: str | UserRole) -> bool:
        return (role.value if isinstance(role, UserRole) else role) in self.roles

    @property
    def is_admin(self) -> bool:
        return self.is_granted(UserRole.ADMIN)

    @property
    def can_run(self) -> bool:
        return self.is_granted(UserRole.PROCESS_STEP_RUNNER)

    @property
    def can_search(self) -> bool:
        return self.is_granted(UserRole.OVERVIEW_SEARCHER)


def build_oidc_config():
    from oidc_auth import OIDCConfig

    return OIDCConfig(
        issuer=settings.oidc_issuer,
        client_id=settings.oidc_client_id,
        client_secret=settings.oidc_client_secret,
        redirect_uri=settings.oidc_redirect_uri,
        discovery_url_override=settings.oidc_discovery_url,
        scopes=tuple(settings.oidc_scopes.split()),
        environment=settings.oidc_environment,
    )


def _sync_user(db: Session, az_ident: str, name: str | None, email: str | None, roles: list[str]) -> AppUser:
    """Upsert the app_user row once per login.

    The frontend loads several BFF routes in parallel right after login, so two
    requests can both find no row and both INSERT. The loser gets an
    IntegrityError on the unique az_ident and retries as an UPDATE.
    """
    for attempt in (1, 2):
        user = db.exec(select(AppUser).where(AppUser.az_ident == az_ident)).first() or AppUser(
            az_ident=az_ident, roles=[]
        )
        user.roles = roles
        user.name = name
        user.email = email
        user.updated_at = utcnow()
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if attempt == 2:
                raise
            continue
        db.refresh(user)
        return user
    raise RuntimeError("unreachable")


class LoginRejected(HTTPException):
    def __init__(self, detail: str) -> None:
        super().__init__(status.HTTP_403_FORBIDDEN, detail)


def _login_claims(request: Request) -> tuple[dict, int]:
    """Raw claims and iat of the current login, or 401."""
    if settings.auth_mode == "dev-login":
        from .devlogin import current_claims

        return current_claims(request)
    from oidc_auth.integrations import get_current_user as oidc_current_claims

    claims = oidc_current_claims(request)  # raises 401
    return dict(claims.raw or {}), int(claims.iat or 0)


def establish_user(request: Request, db: Session) -> CurrentUser:
    """Identify the logged-in user; once per login sync app_user and notify the API.

    A login past its nightly expiry is cleared, which makes the next step 401.
    """
    stored = request.session.get(SESSION_USER)
    if isinstance(stored, dict) and stored.get("expires_at") and time.time() >= stored["expires_at"]:
        request.session.clear()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired")
    raw, iat = _login_claims(request)
    az_ident = ident_from_claims(raw)
    if not az_ident:
        # No az-ident, no access: clear the session so nothing half-logged-in remains.
        request.session.clear()
        log.warning("login rejected: claim %r missing", settings.oidc_ident_claim)
        raise LoginRejected(f"Login afvist: claimet {settings.oidc_ident_claim} mangler")
    marker = f"{az_ident}:{iat}:{_BOOT_ID}"
    stored = request.session.get(SESSION_USER)
    if not isinstance(stored, dict) or stored.get("marker") != marker:
        name = raw.get("name") if isinstance(raw.get("name"), str) else None
        email = raw.get("email") if isinstance(raw.get("email"), str) else None
        user = _sync_user(db, az_ident, name, email, map_idp_roles(raw))
        previous = stored if isinstance(stored, dict) else {}
        same_login = previous.get("az_ident") == az_ident and previous.get("iat") == iat
        stored = {
            "marker": marker,
            "az_ident": az_ident,
            "iat": iat,
            "name": name,
            "roles": list(user.roles),
            # A BFF restart re-syncs the user but keeps the login's expiry.
            "expires_at": previous.get("expires_at") if same_login else next_daily_expiry(),
        }
        request.session[SESSION_USER] = stored
        if not same_login:
            notify_login(az_ident)
    roles = list(stored.get("roles") or [])
    return CurrentUser(
        az_ident=stored["az_ident"],
        name=stored.get("name"),
        stored_roles=roles,
        roles=reachable_roles([*roles, UserRole.USER.value]),
    )


def get_user(request: Request, db: Session = Depends(get_session)) -> CurrentUser:
    """401 without a session, 403 when the login lacks the az-ident claim."""
    return establish_user(request, db)


def require_roles(*roles: UserRole):
    """Dependency factory: 403 unless the user has (via hierarchy) one of ``roles``."""

    def dependency(user: CurrentUser = Depends(get_user)) -> CurrentUser:
        if not any(user.is_granted(r) for r in roles):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Access Denied.")
        return user

    return dependency


# --- PublishableEntityVoter ---------------------------------------------------


def can_view(user: CurrentUser, entity: ProcessOverview | ProcessOverviewGroup) -> bool:
    return user.is_admin or entity.is_published()


@dataclass
class OverviewContext:
    user: CurrentUser
    overview: ProcessOverview
    db: Session


def overview_access(*required: UserRole):
    """The overview exists (404), belongs to ``{group}`` (400), is viewable
    (published or admin, else 403) and the user has one of ``required``."""

    def dependency(
        group: int,
        overview: int,
        user: CurrentUser = Depends(get_user),
        db: Session = Depends(get_session),
    ) -> OverviewContext:
        entity = db.get(ProcessOverview, overview)
        if entity is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")
        if entity.group_id != group:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Overview does not belong to this group")
        if not can_view(user, entity) or (entity.group and not can_view(user, entity.group)):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Access Denied.")
        if required and not any(user.is_granted(r) for r in required):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Access Denied.")
        return OverviewContext(user=user, overview=entity, db=db)

    return dependency
