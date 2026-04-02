from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.asset import Asset


class AssetRepository:
    def __init__(self, session: AsyncSession, tenant_id: UUID) -> None:
        self._session = session
        self._tenant_id = tenant_id

    async def get_by_id(self, asset_id: UUID) -> Asset | None:
        result = await self._session.execute(
            select(Asset).where(Asset.id == asset_id, Asset.tenant_id == self._tenant_id)
        )
        return result.scalar_one_or_none()

    async def get_by_serial(self, serial_number: str) -> Asset | None:
        result = await self._session.execute(
            select(Asset).where(
                Asset.serial_number == serial_number,
                Asset.tenant_id == self._tenant_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_assets(
        self,
        asset_type: str | None = None,
        status: str | None = None,
        limit: int = 50,
        cursor_id: UUID | None = None,
    ) -> list[Asset]:
        q = select(Asset).where(Asset.tenant_id == self._tenant_id)
        if asset_type:
            q = q.where(Asset.asset_type == asset_type)
        if status:
            q = q.where(Asset.status == status)
        if cursor_id:
            q = q.where(Asset.id > cursor_id)
        q = q.order_by(Asset.id).limit(limit)
        result = await self._session.execute(q)
        return list(result.scalars().all())

    async def upsert(self, serial_number: str, defaults: dict) -> tuple[Asset, bool]:
        """Insert or update by serial number. Returns (asset, created)."""
        existing = await self.get_by_serial(serial_number)
        if existing:
            for k, v in defaults.items():
                setattr(existing, k, v)
            return existing, False
        asset = Asset(tenant_id=self._tenant_id, serial_number=serial_number, **defaults)
        self._session.add(asset)
        return asset, True

    async def delete(self, asset: Asset) -> None:
        asset.status = "retired"  # soft-delete
