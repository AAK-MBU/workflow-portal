"""Database engine and session dependency."""

from __future__ import annotations

import logging
import time
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlmodel import Session, SQLModel

from .config import settings

log = logging.getLogger("app.db")

_kwargs = {"pool_pre_ping": True}
if settings.database_url.startswith("sqlite"):
    _kwargs = {"connect_args": {"check_same_thread": False}}
else:
    _kwargs.update(pool_size=3, max_overflow=5, pool_recycle=1800)
engine = create_engine(settings.database_url_with_password, **_kwargs)


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session


def create_schema(retries: int = 30) -> None:
    """Create missing tables. Schema changes beyond that need migrations."""
    from . import models  # noqa: F401  - register tables

    for attempt in range(1, retries + 1):
        try:
            SQLModel.metadata.create_all(engine)
            return
        except Exception as exc:  # database not up yet
            log.warning("database not ready (%s/%s): %s", attempt, retries, exc)
            time.sleep(2)
    raise RuntimeError("database never became ready")
