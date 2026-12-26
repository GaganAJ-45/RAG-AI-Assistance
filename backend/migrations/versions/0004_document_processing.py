"""Add document processing metadata, jobs and processed artifact paths."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_document_processing"
down_revision: str | Sequence[str] | None = "0003_create_documents"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    if op.get_bind().dialect.name == "mysql":
        # A batch rebuild copies MySQL's auto-generated FK names into a
        # temporary table, where they collide with the original names.
        # Remove only a leftover Alembic temporary table from a failed run.
        op.execute(sa.text("DROP TABLE IF EXISTS _alembic_tmp_documents"))
        op.add_column("documents", sa.Column("processed_storage_path", sa.String(500), nullable=True))
        op.add_column("documents", sa.Column("extracted_character_count", sa.BigInteger(), nullable=True))
        op.add_column("documents", sa.Column("total_chunks", sa.Integer(), nullable=True))
        op.add_column("documents", sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True))
        op.add_column("documents", sa.Column("processing_error", sa.String(1000), nullable=True))
        op.drop_constraint("ck_documents_status", "documents", type_="check")
        op.create_check_constraint(
            "ck_documents_status",
            "documents",
            "status IN ('uploaded', 'pending', 'processing', 'chunked', 'completed', 'failed')",
        )
    else:
        with op.batch_alter_table("documents", recreate="always") as batch_op:
            batch_op.add_column(sa.Column("processed_storage_path", sa.String(500), nullable=True))
            batch_op.add_column(sa.Column("extracted_character_count", sa.BigInteger(), nullable=True))
            batch_op.add_column(sa.Column("total_chunks", sa.Integer(), nullable=True))
            batch_op.add_column(sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True))
            batch_op.add_column(sa.Column("processing_error", sa.String(1000), nullable=True))
            batch_op.drop_constraint("ck_documents_status", type_="check")
            batch_op.create_check_constraint(
                "ck_documents_status",
                "status IN ('uploaded', 'pending', 'processing', 'chunked', 'completed', 'failed')",
            )

    op.create_table(
        "document_processing_jobs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("started_by", sa.Integer(), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("current_stage", sa.String(50), nullable=False),
        sa.Column("total_chunks", sa.Integer(), nullable=True),
        sa.Column("extracted_character_count", sa.BigInteger(), nullable=True),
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
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["started_by"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_processing_jobs_document_id", "document_processing_jobs", ["document_id"])
    op.create_index("ix_processing_jobs_status", "document_processing_jobs", ["status"])
    op.create_index("ix_processing_jobs_created_at", "document_processing_jobs", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_processing_jobs_created_at", table_name="document_processing_jobs")
    op.drop_index("ix_processing_jobs_status", table_name="document_processing_jobs")
    op.drop_index("ix_processing_jobs_document_id", table_name="document_processing_jobs")
    op.drop_table("document_processing_jobs")
    if op.get_bind().dialect.name == "mysql":
        for column_name in (
            "processing_error",
            "processed_at",
            "total_chunks",
            "extracted_character_count",
            "processed_storage_path",
        ):
            op.drop_column("documents", column_name)
        op.drop_constraint("ck_documents_status", "documents", type_="check")
        op.create_check_constraint(
            "ck_documents_status",
            "documents",
            "status IN ('uploaded', 'pending', 'processing', 'completed', 'failed')",
        )
    else:
        with op.batch_alter_table("documents", recreate="always") as batch_op:
            batch_op.drop_column("processing_error")
            batch_op.drop_column("processed_at")
            batch_op.drop_column("total_chunks")
            batch_op.drop_column("extracted_character_count")
            batch_op.drop_column("processed_storage_path")
            batch_op.drop_constraint("ck_documents_status", type_="check")
            batch_op.create_check_constraint(
                "ck_documents_status",
                "status IN ('uploaded', 'pending', 'processing', 'completed', 'failed')",
            )
