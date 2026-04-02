from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKey


class Tenant(UUIDPrimaryKey, TimestampMixin, Base):
    __tablename__ = "tenants"

    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    plan: Mapped[str] = mapped_column(String(50), nullable=False, default="free")

    # Relationships
    users: Mapped[list["User"]] = relationship(back_populates="tenant", lazy="noload")
    assets: Mapped[list["Asset"]] = relationship(back_populates="tenant", lazy="noload")
