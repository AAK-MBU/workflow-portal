"""Config entities of the BFF (PostgreSQL, D13).

``ProcessOverviewGroup`` and ``ProcessOverview`` come from 1.0's Symfony
entities. The API base URL and key are runtime settings (R4), so there is no
``DataSource`` table, and an overview's workflow types are the ``processes``
key in its YAML options. ``app_user`` is 1.0's ``user`` table renamed, with
``roles`` as JSONB.
"""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import JSON, Column, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, Relationship, SQLModel

JSONType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class TimestampBlameable(SQLModel):
    created_at: Optional[datetime] = Field(default_factory=utcnow)
    updated_at: Optional[datetime] = Field(default_factory=utcnow)
    created_by: Optional[str] = Field(default=None, max_length=255)
    updated_by: Optional[str] = Field(default=None, max_length=255)


class ProcessOverviewGroup(TimestampBlameable, table=True):
    __tablename__ = "process_overview_group"

    id: Optional[int] = Field(default=None, primary_key=True)
    label: str = Field(max_length=255)
    published_at: Optional[datetime] = Field(default=None)

    overviews: List["ProcessOverview"] = Relationship(
        back_populates="group",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "order_by": "ProcessOverview.id"},
    )

    def __str__(self) -> str:
        return self.label

    def is_published(self) -> bool:
        return self.published_at is not None and self.published_at <= utcnow()

    def public_overviews(self) -> list:
        return [o for o in self.overviews if o.is_ready() and o.is_published()]


class ProcessOverview(TimestampBlameable, table=True):
    __tablename__ = "process_overview"

    id: Optional[int] = Field(default=None, primary_key=True)
    label: str = Field(max_length=255)
    group_id: int = Field(foreign_key="process_overview_group.id")
    # YAML, validated by ProcessOverviewOptions (options.py) when saved in admin.
    options: Optional[str] = Field(default=None, sa_column=Column(Text, nullable=True))
    published_at: Optional[datetime] = Field(default=None)

    group: Optional[ProcessOverviewGroup] = Relationship(back_populates="overviews")

    def __str__(self) -> str:
        return self.label

    def is_published(self) -> bool:
        return self.published_at is not None and self.published_at <= utcnow()

    def is_ready(self) -> bool:
        return bool((self.options or "").strip())


class AppUser(TimestampBlameable, table=True):
    __tablename__ = "app_user"
    __table_args__ = (UniqueConstraint("az_ident", name="uq_app_user_az_ident"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    az_ident: str = Field(max_length=64)
    name: Optional[str] = Field(default=None, max_length=255)
    email: Optional[str] = Field(default=None, max_length=255)
    roles: list = Field(default_factory=list, sa_column=Column(JSONType, nullable=False))

    def __str__(self) -> str:
        return self.az_ident
