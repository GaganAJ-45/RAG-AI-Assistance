"""Document metadata persistence queries."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from ..models.document import Document


class DocumentRepository:
    """Keep document queries scoped to an explicit workspace."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_in_workspace(self, workspace_id: int, document_id: int) -> Document | None:
        statement = (
            select(Document)
            .where(Document.workspace_id == workspace_id, Document.id == document_id)
            .options(joinedload(Document.uploader))
        )
        return self.session.scalar(statement)

    def get_by_checksum(self, workspace_id: int, checksum: str) -> Document | None:
        statement = select(Document).where(
            Document.workspace_id == workspace_id,
            Document.checksum == checksum,
        )
        return self.session.scalar(statement)

    def list_in_workspace(
        self,
        workspace_id: int,
        *,
        limit: int,
        offset: int,
        search: str | None,
        file_type: str | None,
        status: str | None,
        sort_order: str,
    ) -> list[Document]:
        statement = select(Document).where(Document.workspace_id == workspace_id)
        if search:
            statement = statement.where(Document.original_filename.ilike(f"%{search}%"))
        if file_type:
            statement = statement.where(Document.file_type == file_type)
        if status:
            statement = statement.where(Document.status == status)
        order_column = Document.created_at.asc()
        if sort_order == "desc":
            order_column = Document.created_at.desc()
        statement = (
            statement.options(joinedload(Document.uploader))
            .order_by(order_column, Document.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.session.scalars(statement).all())

    def count_in_workspace(
        self,
        workspace_id: int,
        *,
        search: str | None,
        file_type: str | None,
        status: str | None,
    ) -> int:
        statement = select(func.count(Document.id)).where(
            Document.workspace_id == workspace_id
        )
        if search:
            statement = statement.where(Document.original_filename.ilike(f"%{search}%"))
        if file_type:
            statement = statement.where(Document.file_type == file_type)
        if status:
            statement = statement.where(Document.status == status)
        return int(self.session.scalar(statement) or 0)

    def add(self, document: Document) -> Document:
        self.session.add(document)
        self.session.commit()
        self.session.refresh(document)
        return document

    def delete(self, document: Document) -> None:
        self.session.delete(document)
        self.session.commit()
