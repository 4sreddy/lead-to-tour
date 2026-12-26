"""Add retry tracking and the leads table"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "webhook_events",
        sa.Column("attempts", sa.Integer, server_default="0", nullable=False),
    )
    op.add_column(
        "webhook_events",
        sa.Column(
            "next_attempt_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.add_column("webhook_events", sa.Column("last_error", sa.String))

    op.create_table(
        "leads",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "webhook_event_id",
            sa.Integer,
            sa.ForeignKey("webhook_events.id"),
            unique=True,
            nullable=False,
        ),
        sa.Column("first_name", sa.String, nullable=False),
        sa.Column("last_name", sa.String, nullable=False),
        sa.Column("email", sa.String, nullable=False),
        sa.Column("phone", sa.String),
        sa.Column("community_code", sa.String, nullable=False),
        sa.Column("bedrooms", sa.Integer, nullable=False),
        sa.Column("max_rent", sa.Float),
        sa.Column("move_in_date", sa.Date, nullable=False),
        sa.Column("tour_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("metro_rent", sa.Float),
        sa.Column("metro_rent_yoy_pct", sa.Float),
        sa.Column("metro_forecast_label", sa.String),
        sa.Column("metro_data_month", sa.Date),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_leads_email", "leads", ["email"])


def downgrade():
    op.drop_table("leads")
    op.drop_column("webhook_events", "last_error")
    op.drop_column("webhook_events", "next_attempt_at")
    op.drop_column("webhook_events", "attempts")
