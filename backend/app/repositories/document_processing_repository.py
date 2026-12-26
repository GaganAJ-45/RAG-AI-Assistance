"""Queries for document processing attempts."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.document_processing_job import DocumentProcessingJob


class DocumentProcessingRepository:
    """Keep processing history queries scoped to a document."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def latest(self, document_id: int) -> DocumentProcessingJob | None:
        statement = (
            select(DocumentProcessingJob)
            .where(DocumentProcessingJob.document_id == document_id)
            .order_by(
                DocumentProcessingJob.created_at.desc(),
                DocumentProcessingJob.id.desc(),
            )
            .limit(1)
        )
        return self.session.scalar(statement)

    def active(self, document_id: int) -> DocumentProcessingJob | None:
        statement = (
            select(DocumentProcessingJob)
            .where(
                DocumentProcessingJob.document_id == document_id,
                DocumentProcessingJob.status == "processing",
            )
            .order_by(DocumentProcessingJob.id.desc())
            .limit(1)
        )
        return self.session.scalar(statement)

    def history(self, document_id: int) -> list[DocumentProcessingJob]:
        statement = (
            select(DocumentProcessingJob)
            .where(DocumentProcessingJob.document_id == document_id)
            .order_by(
                DocumentProcessingJob.created_at.desc(),
                DocumentProcessingJob.id.desc(),
            )
        )
        return list(self.session.scalars(statement).all())

    def next_attempt_number(self, document_id: int) -> int:
        latest = self.latest(document_id)
        return (latest.attempt_number + 1) if latest else 1
