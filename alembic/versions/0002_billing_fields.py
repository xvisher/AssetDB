"""add billing fields to tenants

Revision ID: 0002
Revises: 0001
Create Date: 2026-04-03 00:00:00.000000
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("tenants", sa.Column("plan_asset_limit", sa.Integer(), nullable=False, server_default="25"))
    op.add_column("tenants", sa.Column("plan_seat_limit", sa.Integer(), nullable=False, server_default="2"))
    op.add_column("tenants", sa.Column("plan_connector_limit", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("tenants", sa.Column("plan_audit_retention_days", sa.Integer(), nullable=False, server_default="30"))
    op.add_column("tenants", sa.Column("plan_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("tenants", sa.Column("stripe_customer_id", sa.String(255), nullable=True))
    op.add_column("tenants", sa.Column("stripe_subscription_id", sa.String(255), nullable=True))

    # Backfill: set correct limits for any existing tenants based on their current plan value
    op.execute("""
        UPDATE tenants SET
            plan_asset_limit         = CASE plan
                WHEN 'starter'      THEN 150
                WHEN 'professional' THEN 500
                WHEN 'enterprise'   THEN -1
                ELSE 25
            END,
            plan_seat_limit          = CASE plan
                WHEN 'starter'      THEN 5
                WHEN 'professional' THEN 20
                WHEN 'enterprise'   THEN -1
                ELSE 2
            END,
            plan_connector_limit     = CASE plan
                WHEN 'starter'      THEN 1
                WHEN 'professional' THEN 3
                WHEN 'enterprise'   THEN -1
                ELSE 0
            END,
            plan_audit_retention_days = CASE plan
                WHEN 'starter'      THEN 90
                WHEN 'professional' THEN 365
                WHEN 'enterprise'   THEN 2555
                ELSE 30
            END
    """)

    # Index Stripe IDs for fast webhook lookups
    op.create_index("ix_tenants_stripe_customer_id", "tenants", ["stripe_customer_id"])
    op.create_index("ix_tenants_stripe_subscription_id", "tenants", ["stripe_subscription_id"])


def downgrade() -> None:
    op.drop_index("ix_tenants_stripe_subscription_id", table_name="tenants")
    op.drop_index("ix_tenants_stripe_customer_id", table_name="tenants")
    op.drop_column("tenants", "stripe_subscription_id")
    op.drop_column("tenants", "stripe_customer_id")
    op.drop_column("tenants", "plan_expires_at")
    op.drop_column("tenants", "plan_audit_retention_days")
    op.drop_column("tenants", "plan_connector_limit")
    op.drop_column("tenants", "plan_seat_limit")
    op.drop_column("tenants", "plan_asset_limit")
