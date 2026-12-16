"""Admin: ROLE_ADMIN only, and YAML validation errors shown on the form."""

from __future__ import annotations

OV_EDIT = "/bff/admin/process-overview/edit/1"


def test_admin_requires_admin(as_user):
    assert as_user("az90001").get("/bff/admin/").status_code == 403
    assert as_user("az90000").get("/bff/admin/").status_code == 200


def test_invalid_yaml_is_rejected_with_message(as_user):
    c = as_user("az90000")
    page = c.get(OV_EDIT)
    assert page.status_code == 200
    r = c.post(
        OV_EDIT,
        data={"label": "Godkendelsesflow", "group": "1", "options": "processes: [1]\nmetadata_columns: []\ndata: {page_size: '7'}"},
        follow_redirects=False,
    )
    assert r.status_code == 400
    assert "data.page_size" in r.text
    from sqlmodel import Session

    from app.db import engine
    from app.models import ProcessOverview

    with Session(engine) as db:
        ov = db.get(ProcessOverview, 1)
        original = (ov.options, ov.published_at.isoformat(sep=" ", timespec="seconds"))
    r = c.post(
        OV_EDIT,
        data={"label": "Godkendelsesflow", "group": "1", "options": original[0], "published_at": original[1]},
        follow_redirects=False,
    )
    assert r.status_code in (302, 303), r.text[:500]
    with Session(engine) as db:
        ov = db.get(ProcessOverview, 1)
        assert ov.options == original[0] and ov.updated_by == "az90000" and ov.is_published()
