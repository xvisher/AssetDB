from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKey


class ConnectorConfig(UUIDPrimaryKey, TimestampMixin, Base):
    """Per-tenant connector configuration with encrypted credentials."""

    __tablename__ = "connector_configs"
    __table_args__ = (UniqueConstraint("tenant_id", "connector_type"),)

    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    connector_type: Mapped[str] = mapped_column(String(50), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # AES-256-GCM encrypted JSON blob (hex-encoded nonce+ciphertext)
    credentials_enc: Mapped[str] = mapped_column(Text, nullable=False, default="")

    # Non-sensitive connector settings (sync interval, filters, etc.)
    settings: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    last_sync_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
