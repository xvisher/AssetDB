from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class AssetTypeCreate(BaseModel):
    type_key: str
    display_name: str
    json_schema: dict = Field(
        default_factory=lambda: {"type": "object", "additionalProperties": True}
    )


class AssetTypeUpdate(BaseModel):
    display_name: str | None = None
    json_schema: dict | None = None


class AssetTypeResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    tenant_id: UUID
    type_key: str
    display_name: str
    json_schema: dict
    created_at: datetime
    updated_at: datetime
