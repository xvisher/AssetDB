"""
Jamf Pro Connector

Fetches device inventory, compliance status, and installed apps.

Auth: OAuth2 client credentials (Jamf Pro 10.35+)
API: Jamf Pro REST API v1 — https://{instance}.jamfcloud.com/api/v1/
"""
from __future__ import annotations

from collections.abc import AsyncIterator
from uuid import UUID

import httpx

from app.connectors.base import AssetUpsert, BaseConnector, RawAsset
from app.connectors.registry import register_connector


@register_connector
class JamfConnector(BaseConnector):
    connector_type = "jamf"

    def __init__(self, tenant_id: UUID, config: dict) -> None:
        """
        config keys:
          - base_url: e.g. "https://yourorg.jamfcloud.com"
          - client_id: Jamf OAuth2 client ID
          - client_secret: Jamf OAuth2 client secret
        """
        super().__init__(tenant_id, config)
        self._token: str | None = None

    async def authenticate(self) -> None:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.config['base_url']}/api/oauth/token",
                data={
                    "grant_type": "client_credentials",
                    "client_id": self.config["client_id"],
                    "client_secret": self.config["client_secret"],
                },
            )
            resp.raise_for_status()
            self._token = resp.json()["access_token"]

    async def fetch_assets(self) -> AsyncIterator[RawAsset]:
        if not self._token:
            raise RuntimeError("Must call authenticate() first")

        headers = {"Authorization": f"Bearer {self._token}"}
        page = 0
        page_size = 100

        async with httpx.AsyncClient(timeout=30.0) as client:
            while True:
                resp = await client.get(
                    f"{self.config['base_url']}/api/v1/computers-preview",
                    headers=headers,
                    params={"page": page, "page-size": page_size},
                )
                resp.raise_for_status()
                data = resp.json()
                results = data.get("results", [])

                for device in results:
                    yield RawAsset(
                        external_id=str(device.get("id", "")),
                        raw_data=device,
                    )

                if len(results) < page_size:
                    break
                page += 1

    def normalize(self, raw: RawAsset) -> AssetUpsert:
        d = raw.raw_data
        hardware = d.get("hardware", {})
        os_info = d.get("operatingSystem", {})

        attributes = {
            "model": hardware.get("model"),
            "model_identifier": hardware.get("modelIdentifier"),
            "os_version": os_info.get("version"),
            "os_build": os_info.get("build"),
            "processor": hardware.get("processorType"),
            "ram_mb": hardware.get("totalRamMegabytes"),
            "storage_gb": hardware.get("diskCapacityMegabytes", 0) // 1024,
            "last_check_in": d.get("lastContactTime"),
            "managed": d.get("managed"),
            "supervised": d.get("supervised"),
            "jamf_id": raw.external_id,
        }
        attributes = {k: v for k, v in attributes.items() if v is not None}

        model_id = hardware.get("modelIdentifier", "").lower()
        if "macbookpro" in model_id:
            asset_type = "macbook_pro"
        elif "macbookair" in model_id:
            asset_type = "macbook_air"
        elif "macmini" in model_id:
            asset_type = "mac_mini"
        elif "imac" in model_id:
            asset_type = "imac"
        else:
            asset_type = "mac"

        return AssetUpsert(
            serial_number=d["serialNumber"],
            asset_type=asset_type,
            attributes=attributes,
            external_id=raw.external_id,
            source="jamf",
        )
