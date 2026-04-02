from uuid import UUID

from sqlalchemy import ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKey


class Asset(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "assets"
    __table_args__ = (
        UniqueConstraint("tenant_id", "serial_number"),
        # GIN index on JSONB for containment queries (@>)
        Index("idx_assets_attributes_gin", "attributes", postgresql_using="gin"),
        Index("idx_assets_tenant_type", "tenant_id", "asset_type"),
    )

    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asset_type: Mapped[str] = mapped_column(String(100), nullable=False)
    serial_number: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False, default="active")

    owner_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    location: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Dynamic vendor-specific fields (EAV via JSONB)
    attributes: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    # Connector provenance
    source: Mapped[str | None] = mapped_column(String(50), nullable=True)
    external_id: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Relationships
    tenant: Mapped["Tenant"] = relationship(back_populates="assets", lazy="noload")
    owner: Mapped["User | None"] = relationship(lazy="noload")
