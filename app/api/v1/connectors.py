import json
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.connectors.registry import list_connectors
from app.core.quota import check_connector_quota
from app.core.rbac import Role, TokenData, require_role
from app.core.security import decrypt_credentials, encrypt_credentials
from app.db.session import get_db
from app.models.connector_config import ConnectorConfig
from app.models.sync_job import SyncJob
from app.models.tenant import Tenant
from app.schemas.connector import (
    ConnectorConfigCreate,
    ConnectorConfigResponse,
    ConnectorConfigUpdate,
    TriggerSyncResponse,
)

router = APIRouter()


@router.get("", response_model=list[ConnectorConfigResponse])
async def list_connectors_configured(
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.viewer)),
) -> list[ConnectorConfigResponse]:
    result = await db.execute(
        select(ConnectorConfig).where(ConnectorConfig.tenant_id == current_user.tenant_id)
    )
    return [ConnectorConfigResponse.model_validate(c) for c in result.scalars().all()]


@router.post("", response_model=ConnectorConfigResponse, status_code=status.HTTP_201_CREATED)
async def create_connector(
    body: ConnectorConfigCreate,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.admin)),
) -> ConnectorConfigResponse:
    if body.connector_type not in list_connectors():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown connector type. Available: {list_connectors()}",
        )
    tenant = await db.get(Tenant, current_user.tenant_id)
    await check_connector_quota(db, current_user.tenant_id, tenant.plan_connector_limit)
    # Encrypt credentials before storage
    credentials_enc = encrypt_credentials(json.dumps(body.credentials))
    config = ConnectorConfig(
        tenant_id=current_user.tenant_id,
        connector_type=body.connector_type,
        is_enabled=body.is_enabled,
        credentials_enc=credentials_enc,
        settings=body.settings,
    )
    db.add(config)
    await db.flush()
    return ConnectorConfigResponse.model_validate(config)


@router.put("/{connector_type}", response_model=ConnectorConfigResponse)
async def update_connector(
    connector_type: str,
    body: ConnectorConfigUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.admin)),
) -> ConnectorConfigResponse:
    result = await db.execute(
        select(ConnectorConfig).where(
            ConnectorConfig.tenant_id == current_user.tenant_id,
            ConnectorConfig.connector_type == connector_type,
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Connector not found")

    if body.is_enabled is not None:
        config.is_enabled = body.is_enabled
    if body.credentials is not None:
        config.credentials_enc = encrypt_credentials(json.dumps(body.credentials))
    if body.settings is not None:
        config.settings = body.settings

    return ConnectorConfigResponse.model_validate(config)


@router.post("/{connector_type}/sync", response_model=TriggerSyncResponse, status_code=status.HTTP_202_ACCEPTED)
async def trigger_sync(
    connector_type: str,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.editor)),
) -> TriggerSyncResponse:
    result = await db.execute(
        select(ConnectorConfig).where(
            ConnectorConfig.tenant_id == current_user.tenant_id,
            ConnectorConfig.connector_type == connector_type,
            ConnectorConfig.is_enabled == True,  # noqa: E712
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Connector not found or not enabled",
        )

    # Create a pending SyncJob record
    job = SyncJob(
        tenant_id=current_user.tenant_id,
        connector_type=connector_type,
        status="pending",
    )
    db.add(job)
    await db.flush()

    # Enqueue Celery task
    from app.workers.tasks import sync_connector_task
    sync_connector_task.delay(str(current_user.tenant_id), connector_type, str(job.id))

    return TriggerSyncResponse(sync_job_id=job.id)
