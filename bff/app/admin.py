"""Admin UI (sqladmin) on /bff/admin/, restricted to ROLE_ADMIN.

Uses the app's own session (the OIDC login); sqladmin's username/password
form is never used. Overview options are validated with the strict pydantic
models in options.py, and validation errors are shown on the form.
"""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from markupsafe import Markup
from sqladmin import Admin, ModelView
from sqladmin.authentication import AuthenticationBackend
from sqlmodel import Session
from starlette.requests import Request
from starlette.responses import PlainTextResponse, RedirectResponse, Response
from wtforms import ValidationError

from .auth import establish_user
from .db import engine
from .models import AppUser, ProcessOverview, ProcessOverviewGroup, utcnow
from .options import OptionsError, validate_overview_options


def _current(request: Request):
    with Session(engine) as db:
        return establish_user(request, db)


class SessionAdminAuth(AuthenticationBackend):
    def __init__(self) -> None:
        super().__init__(secret_key="unused")
        self.middlewares = []  # reuse the app-level SessionMiddleware

    async def login(self, request: Request) -> bool:
        return False

    async def logout(self, request: Request) -> bool:
        return True

    async def authenticate(self, request: Request) -> Response | bool:
        try:
            user = _current(request)
        except HTTPException as exc:
            if exc.status_code == 401:
                return RedirectResponse("/login", status_code=302)
            return PlainTextResponse("Access Denied.", status_code=403)
        if not user.is_admin:
            return PlainTextResponse("Access Denied.", status_code=403)
        return True


def _yaml_validator(form: Any, field: Any) -> None:
    try:
        validate_overview_options(field.data)
    except OptionsError as exc:
        raise ValidationError(str(exc)) from exc


class _Blameable(ModelView):
    async def on_model_change(self, data: dict, model: Any, is_created: bool, request: Request) -> None:
        who = _current(request).az_ident
        data["updated_by"] = who
        data["updated_at"] = utcnow()
        if is_created:
            data["created_by"] = who
            data["created_at"] = utcnow()


class GroupAdmin(_Blameable, model=ProcessOverviewGroup):
    name_plural = "Grupper"
    column_list = [ProcessOverviewGroup.id, ProcessOverviewGroup.label, ProcessOverviewGroup.published_at]
    form_columns = [ProcessOverviewGroup.label, ProcessOverviewGroup.published_at]


_OPTIONS_HELP = Markup(
    "YAML. Nøgler: <code>processes</code>, <code>metadata_columns</code> (label, data, mask, is_copyable, "
    "is_sortable, is_filterable), <code>data</code> (title, page_size, default_query, default_sort), "
    "<code>quick_filters</code>, <code>presets</code>, <code>search</code>, <code>sort.step_fields</code>, "
    "<code>filter</code> (title, sections, failed_at) og <code>dimension_filters</code>. "
    "Ukendte nøgler og forkerte typer afvises."
)


class OverviewAdmin(_Blameable, model=ProcessOverview):
    name_plural = "Oversigter"
    column_list = [ProcessOverview.id, ProcessOverview.label, ProcessOverview.group, ProcessOverview.published_at]
    form_columns = [ProcessOverview.label, ProcessOverview.group, ProcessOverview.options, ProcessOverview.published_at]
    form_args = {"options": {"validators": [_yaml_validator], "description": _OPTIONS_HELP}}
    form_widget_args = {"options": {"rows": 30, "style": "font-family: monospace"}}


class UserAdmin(ModelView, model=AppUser):
    name_plural = "Brugere"
    can_create = False
    can_edit = False
    column_list = [AppUser.id, AppUser.az_ident, AppUser.name, AppUser.roles, AppUser.updated_at]


def mount_admin(app) -> Admin:
    admin = Admin(
        app,
        engine,
        base_url="/bff/admin",
        title="Procesoverblik 2.0 admin",
        authentication_backend=SessionAdminAuth(),
    )
    for view in (GroupAdmin, OverviewAdmin, UserAdmin):
        admin.add_view(view)
    return admin
