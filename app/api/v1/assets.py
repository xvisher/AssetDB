import json
from uuid import UUID

import jsonschema
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError
from app.core.pagination import Page, decode_cursor, encode_cursor
from app.core.quota import check_asset_quota
from app.core.rbac import Role, TokenData, require_role
from app.db.repositories.asset_repo import AssetRepository
from app.db.session import get_db
from app.models.asset import Asset
from app.models.asset_type import AssetTypeDefinition
from app.models.audit_log import AuditLog
from app.models.tenant import Tenant
from app.schemas.asset import AssetCreate, AssetResponse, AssetUpdate
from app.schemas.common import PageResponse

router = APIRouter()


async def _get_asset_or_404(asset_id: UUID, repo: AssetRepository) -> Asset:
    asset = await repo.get_by_id(asset_id)
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")
    return asset


async def _validate_attributes(
    db: AsyncSession, tenant_id: UUID, asset_type: str, attributes: dict
) -> None:
    result = await db.execute(
        select(AssetTypeDefinition).where(
            AssetTypeDefinition.tenant_id == tenant_id,
            AssetTypeDefinition.type_key == asset_type,
        )
    )
    type_def = result.scalar_one_or_none()
    if type_def and type_def.json_schema:
        try:
            jsonschema.validate(instance=attributes, schema=type_def.json_schema)
        except jsonschema.ValidationError as e:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Attribute validation failed: {e.message}",
            )


@router.get("", response_model=PageResponse[AssetResponse])
async def list_assets(
    asset_type: str | None = Query(None),
    status: str | None = Query(None),
    limit: int = Query(50, le=200),
    cursor: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.viewer)),
) -> PageResponse[AssetResponse]:
    repo = AssetRepository(db, current_user.tenant_id)
    cursor_id = UUID(decode_cursor(cursor)) if cursor else None
    items = await repo.list_assets(
        asset_type=asset_type, status=status, limit=limit + 1, cursor_id=cursor_id
    )
    next_cursor = None
    if len(items) > limit:
        items = items[:limit]
        next_cursor = encode_cursor(items[-1].id)

    return PageResponse(
        items=[AssetResponse.model_validate(a) for a in items],
        total=len(items),
        limit=limit,
        next_cursor=next_cursor,
    )


@router.post("", response_model=AssetResponse, status_code=status.HTTP_201_CREATED)
async def create_asset(
    body: AssetCreate,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.editor)),
) -> AssetResponse:
    tenant = await db.get(Tenant, current_user.tenant_id)
    await check_asset_quota(db, current_user.tenant_id, tenant.plan_asset_limit)
    await _validate_attributes(db, current_user.tenant_id, body.asset_type, body.attributes)
    repo = AssetRepository(db, current_user.tenant_id)
    asset, _ = await repo.upsert(
        serial_number=body.serial_number,
        defaults={
            "asset_type": body.asset_type,
            "status": body.status,
            "owner_id": body.owner_id,
            "location": body.location,
            "attributes": body.attributes,
            "source": body.source,
            "external_id": body.external_id,
        },
    )
    # Audit
    db.add(AuditLog(
        tenant_id=current_user.tenant_id,
        actor_id=current_user.user_id,
        entity_type="asset",
        entity_id=asset.id,
        action="create",
        after=body.model_dump(),
    ))
    return AssetResponse.model_validate(asset)


@router.get("/{asset_id}", response_model=AssetResponse)
async def get_asset(
    asset_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.viewer)),
) -> AssetResponse:
    repo = AssetRepository(db, current_user.tenant_id)
    asset = await _get_asset_or_404(asset_id, repo)
    return AssetResponse.model_validate(asset)


@router.put("/{asset_id}", response_model=AssetResponse)
async def update_asset(
    asset_id: UUID,
    body: AssetUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.editor)),
) -> AssetResponse:
    repo = AssetRepository(db, current_user.tenant_id)
    asset = await _get_asset_or_404(asset_id, repo)
    before = AssetResponse.model_validate(asset).model_dump()

    if body.attributes is not None:
        await _validate_attributes(db, current_user.tenant_id, asset.asset_type, body.attributes)

    update_data = body.model_dump(exclude_none=True)
    for k, v in update_data.items():
        setattr(asset, k, v)

    db.add(AuditLog(
        tenant_id=current_user.tenant_id,
        actor_id=current_user.user_id,
        entity_type="asset",
        entity_id=asset.id,
        action="update",
        before=before,
        after=update_data,
    ))
    return AssetResponse.model_validate(asset)


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_asset(
    asset_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.editor)),
) -> None:
    repo = AssetRepository(db, current_user.tenant_id)
    asset = await _get_asset_or_404(asset_id, repo)
    before = AssetResponse.model_validate(asset).model_dump()
    await repo.delete(asset)
    db.add(AuditLog(
        tenant_id=current_user.tenant_id,
        actor_id=current_user.user_id,
        entity_type="asset",
        entity_id=asset_id,
        action="delete",
        before=before,
    ))
