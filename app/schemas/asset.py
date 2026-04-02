from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class AssetCreate(BaseModel):
    asset_type: str
    serial_number: str
    status: str = "active"
    owner_id: UUID | None = None
    location: str | None = None
    attributes: dict = Field(default_factory=dict)
    source: str | None = None
    external_id: str | None = None


class AssetUpdate(BaseModel):
    status: str | None = None
    owner_id: UUID | None = None
    location: str | None = None
    attributes: dict | None = None


class AssetResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    tenant_id: UUID
    asset_type: str
    serial_number: str
    status: str
    owner_id: UUID | None
    location: str | None
    attributes: dict
    source: str | None
    external_id: str | None
    created_at: datetime
    updated_at: datetime
