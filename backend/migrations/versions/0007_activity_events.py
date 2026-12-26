"""Add user-scoped dashboard activity events."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_activity_events"
down_revision: str | Sequence[str] | None = "0006_conversations_messages"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "activity_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("actor_user_id", sa.Integer(), nullable=False),
        sa.Column("workspace_id", sa.Integer(), nullable=True),
        sa.Column("event_type", sa.String(length=50), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=True),
        sa.Column("description", sa.String(length=500), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"], ["users.id"],
            name="fk_activity_events_actor", ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id"], ["workspaces.id"],
            name="fk_activity_events_workspace", ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_activity_events_actor_created", "activity_events",
        ["actor_user_id", "created_at"],
    )
    op.create_index(
        "ix_activity_events_workspace_created", "activity_events",
        ["workspace_id", "created_at"],
    )
    op.create_index("ix_activity_events_event_type", "activity_events", ["event_type"])


def downgrade() -> None:
    op.drop_index("ix_activity_events_event_type", table_name="activity_events")
    op.drop_index("ix_activity_events_workspace_created", table_name="activity_events")
    op.drop_index("ix_activity_events_actor_created", table_name="activity_events")
    op.drop_table("activity_events")
