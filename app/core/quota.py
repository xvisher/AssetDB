"""
Quota enforcement — FastAPI-compatible async helpers.

Each check fetches the current usage count and raises HTTP 402 if the plan
limit is reached. Call these at the top of create endpoints BEFORE inserting.
"""
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.plans import is_unlimited


async def check_asset_quota(db: AsyncSession, tenant_id: UUID, limit: int) -> None:
    """Raise 402 if the tenant has reached their asset limit."""
    if is_unlimited(limit):
        return

    from app.models.asset import Asset

    count = await db.scalar(
        select(func.count()).where(
            Asset.tenant_id == tenant_id,
            Asset.status != "retired",
        )
    )
    if (count or 0) >= limit:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                f"Asset limit reached ({limit} active assets). "
                "Upgrade your plan to track more devices."
            ),
        )


async def check_seat_quota(db: AsyncSession, tenant_id: UUID, limit: int) -> None:
    """Raise 402 if the tenant has reached their seat (user) limit."""
    if is_unlimited(limit):
        return

    from app.models.user import User

    count = await db.scalar(
        select(func.count()).where(
            User.tenant_id == tenant_id,
            User.is_active == True,  # noqa: E712
        )
    )
    if (count or 0) >= limit:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                f"Seat limit reached ({limit} active users). "
                "Upgrade your plan to add more team members."
            ),
        )


async def check_connector_quota(db: AsyncSession, tenant_id: UUID, limit: int) -> None:
    """Raise 402 if the tenant has reached their enabled-connector limit."""
    if is_unlimited(limit):
        return

    if limit == 0:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                "Automated connectors are not available on the Free plan. "
                "Upgrade to Starter or above to connect Apple Business Manager, "
                "Jamf, or Intune."
            ),
        )

    from app.models.connector_config import ConnectorConfig

    count = await db.scalar(
        select(func.count()).where(
            ConnectorConfig.tenant_id == tenant_id,
            ConnectorConfig.is_enabled == True,  # noqa: E712
        )
    )
    if (count or 0) >= limit:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=(
                f"Connector limit reached ({limit} enabled connectors). "
                "Upgrade your plan to enable additional integrations."
            ),
        )


async def get_current_usage(db: AsyncSession, tenant_id: UUID) -> dict:
    """Return a dict with live usage counts for a tenant."""
    from app.models.asset import Asset
    from app.models.connector_config import ConnectorConfig
    from app.models.user import User

    asset_count = await db.scalar(
        select(func.count()).where(Asset.tenant_id == tenant_id, Asset.status != "retired")
    ) or 0

    seat_count = await db.scalar(
        select(func.count()).where(User.tenant_id == tenant_id, User.is_active == True)  # noqa: E712
    ) or 0

    connector_count = await db.scalar(
        select(func.count()).where(
            ConnectorConfig.tenant_id == tenant_id,
            ConnectorConfig.is_enabled == True,  # noqa: E712
        )
    ) or 0

    return {
        "assets": asset_count,
        "seats": seat_count,
        "connectors": connector_count,
    }
