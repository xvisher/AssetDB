from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import Role, TokenData, require_role
from app.db.session import get_db
from app.models.audit_log import AuditLog
from app.schemas.common import PageResponse
from app.schemas.user import AuditLogResponse

router = APIRouter()


@router.get("", response_model=PageResponse[AuditLogResponse])
async def list_audit_log(
    entity_type: str | None = Query(None),
    entity_id: UUID | None = Query(None),
    limit: int = Query(50, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: TokenData = Depends(require_role(Role.viewer)),
) -> PageResponse[AuditLogResponse]:
    q = select(AuditLog).where(AuditLog.tenant_id == current_user.tenant_id)
    if entity_type:
        q = q.where(AuditLog.entity_type == entity_type)
    if entity_id:
        q = q.where(AuditLog.entity_id == entity_id)
    q = q.order_by(AuditLog.created_at.desc()).limit(limit)

    result = await db.execute(q)
    items = list(result.scalars().all())
    return PageResponse(
        items=[AuditLogResponse.model_validate(e) for e in items],
        total=len(items),
        limit=limit,
    )
