"""Seed the config DB from seed/seed.yaml when it has no groups."""

from __future__ import annotations

import logging
from pathlib import Path

import yaml
from sqlmodel import Session, select

from .config import settings
from .db import engine
from .models import ProcessOverview, ProcessOverviewGroup, utcnow
from .options import validate_overview_options

log = logging.getLogger("app.seed")


def seed_if_empty(path: str | None = None) -> bool:
    file = Path(path or settings.seed_file or "")
    if not file.is_file():
        return False
    with Session(engine) as db:
        if db.exec(select(ProcessOverviewGroup)).first() is not None:
            return False
        spec = yaml.safe_load(file.read_text("utf-8")) or {}
        now = utcnow()
        for g in spec.get("groups", []):
            group = ProcessOverviewGroup(
                label=g["label"], published_at=now if g.get("published") else None, created_by="seed"
            )
            db.add(group)
            db.flush()
            for o in g.get("overviews", []):
                validate_overview_options(o.get("options"))
                db.add(
                    ProcessOverview(
                        label=o["label"],
                        group_id=group.id,
                        options=o.get("options"),
                        published_at=now if o.get("published") else None,
                        created_by="seed",
                    )
                )
        db.commit()
        log.info("seeded config DB from %s", file)
        return True
