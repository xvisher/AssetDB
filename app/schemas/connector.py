from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class ConnectorConfigCreate(BaseModel):
    connector_type: str
    is_enabled: bool = False
    credentials: dict  # plain — will be encrypted before storage
    settings: dict = {}


class ConnectorConfigUpdate(BaseModel):
    is_enabled: bool | None = None
    credentials: dict | None = None
    settings: dict | None = None


class ConnectorConfigResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    tenant_id: UUID
    connector_type: str
    is_enabled: bool
    settings: dict
    last_sync_at: datetime | None
    created_at: datetime
    # credentials intentionally omitted from response


class SyncJobResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: UUID
    tenant_id: UUID
    connector_type: str
    status: str
    started_at: datetime | None
    finished_at: datetime | None
    assets_created: int
    assets_updated: int
    assets_failed: int
    error_detail: str | None
    created_at: datetime


class TriggerSyncResponse(BaseModel):
    sync_job_id: UUID
    message: str = "Sync job enqueued"
