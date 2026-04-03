from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKey


class Tenant(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "tenants"

    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    plan: Mapped[str] = mapped_column(String(50), nullable=False, default="free")

    # ---------------------------------------------------------------------------
    # Plan limits — denormalized from app/core/plans.py for fast quota checks.
    # Updated by the Stripe webhook handler when a subscription changes.
    # ---------------------------------------------------------------------------
    plan_asset_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=25)
    plan_seat_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    plan_connector_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    plan_audit_retention_days: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    plan_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Stripe billing identifiers (populated when tenant upgrades to a paid plan)
    stripe_customer_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    stripe_subscription_id: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Relationships
    users: Mapped[list["User"]] = relationship(back_populates="tenant", lazy="noload")
    assets: Mapped[list["Asset"]] = relationship(back_populates="tenant", lazy="noload")
