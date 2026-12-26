"""Add vector indexing status and indexing job history."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_vector_indexing"
down_revision: str | Sequence[str] | None = "0004_document_processing"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INDEXING_STATUS_CHECK = "indexing_status IN ('pending', 'indexing', 'indexed', 'failed')"


def _add_document_columns() -> None:
    op.add_column(
        "documents",
        sa.Column(
            "indexing_status", sa.String(30), nullable=False, server_default="pending"
        ),
    )
    op.add_column("documents", sa.Column("indexed_chunk_count", sa.Integer(), nullable=True))
    op.add_column("documents", sa.Column("embedding_model_name", sa.String(150), nullable=True))
    op.add_column("documents", sa.Column("embedding_dimensions", sa.Integer(), nullable=True))
    op.add_column("documents", sa.Column("indexed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("documents", sa.Column("indexing_error", sa.String(1000), nullable=True))


def upgrade() -> None:
    if op.get_bind().dialect.name == "mysql":
        _add_document_columns()
        op.create_check_constraint(
            "ck_documents_indexing_status", "documents", INDEXING_STATUS_CHECK
        )
    else:
        with op.batch_alter_table("documents", recreate="always") as batch_op:
            batch_op.add_column(
                sa.Column(
                    "indexing_status",
                    sa.String(30),
                    nullable=False,
                    server_default="pending",
                )
            )
            batch_op.add_column(sa.Column("indexed_chunk_count", sa.Integer(), nullable=True))
            batch_op.add_column(sa.Column("embedding_model_name", sa.String(150), nullable=True))
            batch_op.add_column(sa.Column("embedding_dimensions", sa.Integer(), nullable=True))
            batch_op.add_column(sa.Column("indexed_at", sa.DateTime(timezone=True), nullable=True))
            batch_op.add_column(sa.Column("indexing_error", sa.String(1000), nullable=True))
            batch_op.create_check_constraint(
                "ck_documents_indexing_status", INDEXING_STATUS_CHECK
            )

    op.create_table(
        "document_indexing_jobs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=False),
        sa.Column("started_by", sa.Integer(), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("current_stage", sa.String(50), nullable=False),
        sa.Column("total_chunks", sa.Integer(), nullable=True),
        sa.Column("indexed_chunks", sa.Integer(), nullable=True),
        sa.Column("embedding_model_name", sa.String(150), nullable=True),
        sa.Column("embedding_dimensions", sa.Integer(), nullable=True),
        sa.Column("error_code", sa.String(50), nullable=True),
        sa.Column("error_message", sa.String(1000), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.CheckConstraint(
            "status IN ('indexing', 'indexed', 'failed')",
            name="ck_indexing_jobs_status",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"], ["documents.id"],
            name="fk_indexing_jobs_document", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"],
            name="fk_indexing_jobs_workspace", ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["started_by"], ["users.id"],
            name="fk_indexing_jobs_started_by", ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_indexing_jobs_document_id", "document_indexing_jobs", ["document_id"])
    op.create_index("ix_indexing_jobs_workspace_id", "document_indexing_jobs", ["workspace_id"])
    op.create_index("ix_indexing_jobs_status", "document_indexing_jobs", ["status"])
    op.create_index("ix_indexing_jobs_created_at", "document_indexing_jobs", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_indexing_jobs_created_at", table_name="document_indexing_jobs")
    op.drop_index("ix_indexing_jobs_status", table_name="document_indexing_jobs")
    op.drop_index("ix_indexing_jobs_workspace_id", table_name="document_indexing_jobs")
    op.drop_index("ix_indexing_jobs_document_id", table_name="document_indexing_jobs")
    op.drop_table("document_indexing_jobs")
    if op.get_bind().dialect.name == "mysql":
        op.drop_constraint("ck_documents_indexing_status", "documents", type_="check")
        for column_name in (
            "indexing_error",
            "indexed_at",
            "embedding_dimensions",
            "embedding_model_name",
            "indexed_chunk_count",
            "indexing_status",
        ):
            op.drop_column("documents", column_name)
    else:
        with op.batch_alter_table("documents", recreate="always") as batch_op:
            batch_op.drop_constraint("ck_documents_indexing_status", type_="check")
            batch_op.drop_column("indexing_error")
            batch_op.drop_column("indexed_at")
            batch_op.drop_column("embedding_dimensions")
            batch_op.drop_column("embedding_model_name")
            batch_op.drop_column("indexed_chunk_count")
            batch_op.drop_column("indexing_status")
