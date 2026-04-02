from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import Role, TokenData, require_role
from app.db.session import get_db
from app.models.asset_type import AssetTypeDefinition
from app.schemas.asset_type import AssetTypeCreate, AssetTypeResponse, AssetTypeUpdate

router = APIRouter()


@router.get("", response_model=list[AssetTypeResponse])
async def list_asset_types(
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.viewer)),
) -> list[AssetTypeResponse]:
    result = await db.execute(
        select(AssetTypeDefinition).where(
            AssetTypeDefinition.tenant_id == current_user.tenant_id
        )
    )
    return [AssetTypeResponse.model_validate(t) for t in result.scalars().all()]


@router.post("", response_model=AssetTypeResponse, status_code=status.HTTP_201_CREATED)
async def create_asset_type(
    body: AssetTypeCreate,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.admin)),
) -> AssetTypeResponse:
    existing = await db.execute(
        select(AssetTypeDefinition).where(
            AssetTypeDefinition.tenant_id == current_user.tenant_id,
            AssetTypeDefinition.type_key == body.type_key,
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Asset type already exists")

    asset_type = AssetTypeDefinition(
        tenant_id=current_user.tenant_id,
        type_key=body.type_key,
        display_name=body.display_name,
        json_schema=body.json_schema,
    )
    db.add(asset_type)
    await db.flush()
    return AssetTypeResponse.model_validate(asset_type)


@router.get("/{type_key}", response_model=AssetTypeResponse)
async def get_asset_type(
    type_key: str,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.viewer)),
) -> AssetTypeResponse:
    result = await db.execute(
        select(AssetTypeDefinition).where(
            AssetTypeDefinition.tenant_id == current_user.tenant_id,
            AssetTypeDefinition.type_key == type_key,
        )
    )
    asset_type = result.scalar_one_or_none()
    if not asset_type:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset type not found")
    return AssetTypeResponse.model_validate(asset_type)


@router.put("/{type_key}", response_model=AssetTypeResponse)
async def update_asset_type(
    type_key: str,
    body: AssetTypeUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.admin)),
) -> AssetTypeResponse:
    result = await db.execute(
        select(AssetTypeDefinition).where(
            AssetTypeDefinition.tenant_id == current_user.tenant_id,
            AssetTypeDefinition.type_key == type_key,
        )
    )
    asset_type = result.scalar_one_or_none()
    if not asset_type:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset type not found")

    if body.display_name is not None:
        asset_type.display_name = body.display_name
    if body.json_schema is not None:
        asset_type.json_schema = body.json_schema

    return AssetTypeResponse.model_validate(asset_type)
