from uuid import UUID

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKey


class AssetTypeDefinition(UUIDPrimaryKey, TimestampMixin, Base):
    """Registry of asset types and their JSON Schema for dynamic attribute validation."""

    __tablename__ = "asset_type_definitions"
    __table_args__ = (UniqueConstraint("tenant_id", "type_key"),)

    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    type_key: Mapped[str] = mapped_column(String(100), nullable=False)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    # JSON Schema document for validating `assets.attributes`
    json_schema: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
