"""Relational audit records for vector indexing attempts."""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database.base import Base

if TYPE_CHECKING:
    from .document import Document
    from .user import User
    from .workspace import Workspace


class DocumentIndexingJob(Base):
    """One embedding and ChromaDB indexing attempt."""

    __tablename__ = "document_indexing_jobs"
    __table_args__ = (
        Index("ix_indexing_jobs_document_id", "document_id"),
        Index("ix_indexing_jobs_workspace_id", "workspace_id"),
        Index("ix_indexing_jobs_status", "status"),
        Index("ix_indexing_jobs_created_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE", name="fk_indexing_jobs_document"),
        nullable=False,
    )
    workspace_id: Mapped[int] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE", name="fk_indexing_jobs_workspace"),
        nullable=False,
    )
    started_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT", name="fk_indexing_jobs_started_by"),
        nullable=False,
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(30), nullable=False, default="indexing")
    current_stage: Mapped[str] = mapped_column(
        String(50), nullable=False, default="queued"
    )
    total_chunks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    indexed_chunks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    embedding_model_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    embedding_dimensions: Mapped[int | None] = mapped_column(nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    document: Mapped["Document"] = relationship(back_populates="indexing_jobs")
    workspace: Mapped["Workspace"] = relationship()
    starter: Mapped["User"] = relationship(
        back_populates="indexing_jobs", foreign_keys=[started_by]
    )
