from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import Role, TokenData, require_role
from app.db.session import get_db
from app.models.sync_job import SyncJob
from app.schemas.connector import SyncJobResponse
from app.schemas.common import PageResponse

router = APIRouter()


@router.get("", response_model=PageResponse[SyncJobResponse])
async def list_sync_jobs(
    connector_type: str | None = Query(None),
    limit: int = Query(50, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.viewer)),
) -> PageResponse[SyncJobResponse]:
    q = select(SyncJob).where(SyncJob.tenant_id == current_user.tenant_id)
    if connector_type:
        q = q.where(SyncJob.connector_type == connector_type)
    q = q.order_by(SyncJob.created_at.desc()).limit(limit)

    result = await db.execute(q)
    items = list(result.scalars().all())
    return PageResponse(
        items=[SyncJobResponse.model_validate(j) for j in items],
        total=len(items),
        limit=limit,
    )


@router.get("/{job_id}", response_model=SyncJobResponse)
async def get_sync_job(
    job_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.viewer)),
) -> SyncJobResponse:
    result = await db.execute(
        select(SyncJob).where(
            SyncJob.id == job_id,
            SyncJob.tenant_id == current_user.tenant_id,
        )
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sync job not found")
    return SyncJobResponse.model_validate(job)
