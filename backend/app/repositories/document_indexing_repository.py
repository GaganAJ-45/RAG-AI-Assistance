"""Queries for document vector indexing attempts."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.document_indexing_job import DocumentIndexingJob


class DocumentIndexingRepository:
    """Keep indexing history queries scoped to a document and workspace."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def latest(self, document_id: int) -> DocumentIndexingJob | None:
        statement = (
            select(DocumentIndexingJob)
            .where(DocumentIndexingJob.document_id == document_id)
            .order_by(
                DocumentIndexingJob.created_at.desc(),
                DocumentIndexingJob.id.desc(),
            )
            .limit(1)
        )
        return self.session.scalar(statement)

    def active(self, document_id: int) -> DocumentIndexingJob | None:
        statement = (
            select(DocumentIndexingJob)
            .where(
                DocumentIndexingJob.document_id == document_id,
                DocumentIndexingJob.status == "indexing",
            )
            .order_by(DocumentIndexingJob.id.desc())
            .limit(1)
        )
        return self.session.scalar(statement)

    def history(self, document_id: int) -> list[DocumentIndexingJob]:
        statement = (
            select(DocumentIndexingJob)
            .where(DocumentIndexingJob.document_id == document_id)
            .order_by(
                DocumentIndexingJob.created_at.desc(),
                DocumentIndexingJob.id.desc(),
            )
        )
        return list(self.session.scalars(statement).all())

    def next_attempt_number(self, document_id: int) -> int:
        latest = self.latest(document_id)
        return (latest.attempt_number + 1) if latest else 1
