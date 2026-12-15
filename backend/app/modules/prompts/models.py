import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

PROMPT_KEY_PATTERN = r"^[a-z0-9][a-z0-9-]*[a-z0-9]$"


class PromptVersionStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    ARCHIVED = "archived"


class Prompt(Base):
    __tablename__ = "prompts"
    __table_args__ = (CheckConstraint(f"key ~ '{PROMPT_KEY_PATTERN}'", name="key_format"),)

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    key: Mapped[str] = mapped_column(String(100), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    versions: Mapped[list["PromptVersion"]] = relationship(back_populates="prompt")


class PromptVersion(Base):
    """An immutable revision of a prompt. At most one version per prompt is `active`."""

    __tablename__ = "prompt_versions"
    __table_args__ = (
        UniqueConstraint("prompt_id", "version"),
        CheckConstraint("version >= 1", name="version_positive"),
        CheckConstraint("status IN ('draft', 'active', 'archived')", name="status_valid"),
        CheckConstraint("length(btrim(system_prompt)) > 0", name="system_prompt_not_blank"),
        CheckConstraint(
            "knowledge_strategy IN ('full_context', 'retrieval')", name="knowledge_strategy_valid"
        ),
        CheckConstraint(
            "(knowledge_base_id IS NULL) = (knowledge_strategy IS NULL)",
            name="knowledge_binding_complete",
        ),
        Index(
            "uq_prompt_versions_one_active_per_prompt",
            "prompt_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, server_default=text("gen_random_uuid()")
    )
    prompt_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("prompts.id", ondelete="RESTRICT"))
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), server_default=PromptVersionStatus.DRAFT.value)
    system_prompt: Mapped[str] = mapped_column(Text)
    change_note: Mapped[str] = mapped_column(Text, server_default="")
    created_by: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Optional binding to a knowledge base (ADR-032). Existing versions are unbound.
    knowledge_base_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("knowledge_bases.id", ondelete="RESTRICT")
    )
    knowledge_strategy: Mapped[str | None] = mapped_column(String(20))

    prompt: Mapped[Prompt] = relationship(back_populates="versions")
