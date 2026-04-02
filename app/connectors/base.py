"""
BaseConnector — abstract interface every connector must implement.

Lifecycle:
    connector = MyConnector(tenant_id=..., config={...})
    await connector.authenticate()
    async for raw in connector.fetch_assets():
        upsert = connector.normalize(raw)
        ...
    result = await connector.sync(db_session)
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from uuid import UUID


@dataclass
class RawAsset:
    """Raw record as returned by the external system."""
    external_id: str
    raw_data: dict


@dataclass
class AssetUpsert:
    """Normalized asset ready for DB upsert."""
    serial_number: str
    asset_type: str        # must match an AssetTypeDefinition.type_key
    attributes: dict
    external_id: str
    source: str
    status: str = "active"
    location: str | None = None


@dataclass
class SyncResult:
    created: int = 0
    updated: int = 0
    failed: int = 0
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "created": self.created,
            "updated": self.updated,
            "failed": self.failed,
            "errors": self.errors,
        }


class BaseConnector(ABC):
    """
    Abstract base for all AssetDB connectors.

    Subclasses MUST set `connector_type` as a class attribute and register
    themselves via @register_connector.
    """

    connector_type: str  # set on subclass, e.g. "abm", "jira", "jamf"

    def __init__(self, tenant_id: UUID, config: dict) -> None:
        self.tenant_id = tenant_id
        self.config = config

    @abstractmethod
    async def authenticate(self) -> None:
        """Set up auth credentials / bearer tokens for this session."""

    @abstractmethod
    async def fetch_assets(self) -> AsyncIterator[RawAsset]:
        """Yield raw asset records from the external system (handles pagination)."""

    @abstractmethod
    def normalize(self, raw: RawAsset) -> AssetUpsert:
        """Transform a single raw vendor record into the canonical AssetUpsert shape."""

    async def sync(self, db_session) -> SyncResult:
        """
        Default orchestration: authenticate → paginated fetch → normalize → upsert.
        Override this method if the connector needs custom orchestration.
        """
        from app.db.repositories.asset_repo import AssetRepository

        await self.authenticate()
        result = SyncResult()
        repo = AssetRepository(session=db_session, tenant_id=self.tenant_id)

        async for raw in self.fetch_assets():
            try:
                upsert = self.normalize(raw)
                _, created = await repo.upsert(
                    serial_number=upsert.serial_number,
                    defaults={
                        "asset_type": upsert.asset_type,
                        "attributes": upsert.attributes,
                        "external_id": upsert.external_id,
                        "source": upsert.source,
                        "status": upsert.status,
                        "location": upsert.location,
                    },
                )
                if created:
                    result.created += 1
                else:
                    result.updated += 1
            except Exception as exc:
                result.failed += 1
                result.errors.append(f"{raw.external_id}: {exc}")

        return result
